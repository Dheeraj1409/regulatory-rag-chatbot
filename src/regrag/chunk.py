"""Chunking: a document's elements (Topic 4) to the passages that search returns and answers cite.

Two chunkers, for the spec's experiment (small, ~300 words; medium, ~600; by heading/clause),
each at both sizes, so the table separates the size from the boundaries:

- fixed: windows of N words over the document's text, each overlapping the one before by N/6,
  cut wherever the count lands: mid-sentence, mid-row. What a generic text splitter does.
- clause: chunks follow the clause tree. A clause that fits in N words, with everything under
  it, is one chunk; one that doesn't is split into its sub-clauses, and so on down. Whole
  sibling clauses that are small are packed together, up to N words. A chunk never holds parts
  of two regulations (sections, schedules), and never part of one clause with part of another.
  What's still too long (a clause with no sub-clauses) is cut between sentences, a table between
  rows; every piece of a table starts with its header row, and a table that runs over pages
  is one table. A heading goes with the text below it.

Every chunk keeps its document, pages, clause and heading; its document's dates are on the
`documents` row. A chunk's clause is the deepest one that holds all of it: "5(1)" for 5(1)(a)
and 5(1)(b) together. Sizes are counted in words, as the spec states them: a word is a run of
characters with a letter or digit in it ("10.8" is one; a table's "|" is none).

Chunking is a pure function of the elements, and all 56 documents take under half a second, so
chunks aren't stored on their own: an index (Topic 7) stores them with their embeddings.
"""

import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, replace
from itertools import groupby
from typing import Literal

import psycopg

from regrag.structure import Element

VERSION = 1  # bump when the same settings would give different chunks

WORD = re.compile(r"\S*\w\S*")
# Clause paths: "Schedule I, 19(4)" is ("Schedule I, ", "19", "(4)"); "5(3)(b)" is ("5", "(3)",
# "(b)"); "2.4.33(1)" is ("2.4.33", "(1)"). A schedule's own numbering sits under the schedule.
PREFIX = re.compile(r"(?:Schedule|Appendix|Annexure|Annex|Form)\s+[^,]+(?:, |$)")
PART = re.compile(r"\([^)]*\)|[^()]+")
# A sentence ends at ". ", "; " or ": " before a capital, a bracket or a quote: "(a) ...; (b)".
# Not after a short form: "S. No. 5", "Reg. 2", "viz. Wheat".
SENTENCE_END = re.compile(r"(?<=[.;:])\s+(?=[A-Z(\[“\"‘'])")
SHORT_FORMS = re.compile(
    r"\b(?:No|Nos|Sl|S|Reg|Regn|Sec|Cl|viz|i\.e|e\.g|etc|Dr|Mr|Ms|Smt|Shri|vs)\.$"
)


def count_words(text: str) -> int:
    return len(WORD.findall(text))


@dataclass(frozen=True, slots=True)
class Chunk:
    doc_id: str
    seq: int  # its place in the document
    page_start: int
    page_end: int
    clause: str | None
    heading: str | None
    content: str  # the passage as a citation shows it: tables in Markdown
    words: int


@dataclass(frozen=True)
class Chunker:
    kind: Literal["fixed", "clause"]
    size: int  # words: fixed's window; the most a clause chunk holds (a table row may be more)
    overlap: int = 0  # fixed: words each window shares with the one before

    @property
    def name(self) -> str:
        return f"{self.kind}-{self.size}"

    def config(self) -> dict:
        return {**asdict(self), "version": VERSION}

    def chunk(self, doc_id: str, elements: Sequence[Element]) -> list[Chunk]:
        if not elements:
            return []
        if self.kind == "fixed":
            return _fixed(doc_id, elements, self.size, self.overlap)
        return _clause(doc_id, elements, self.size)


CHUNKERS = {
    c.name: c
    for c in (
        Chunker("fixed", 300, 50),
        Chunker("fixed", 600, 100),
        Chunker("clause", 300),
        Chunker("clause", 600),
    )
}


async def load_elements(
    conn: psycopg.AsyncConnection, docs: Sequence[str] = ()
) -> dict[str, list[Element]]:
    """Every document's elements in reading order (only DOCS, if given)."""
    cur = await conn.execute(
        "SELECT doc_id, page, kind, clause, heading, text, continued FROM elements"
        " WHERE cardinality(%s::text[]) = 0 OR doc_id = ANY(%s) ORDER BY doc_id, seq",
        (list(docs), list(docs)),
    )
    out: dict[str, list[Element]] = {}
    for doc_id, *fields in await cur.fetchall():
        out.setdefault(doc_id, []).append(Element(*fields))
    return out


def chunk_all(chunker: Chunker, elements: dict[str, list[Element]]) -> list[Chunk]:
    return [c for doc_id, els in elements.items() for c in chunker.chunk(doc_id, els)]


# Fixed windows.


def _fixed(doc_id: str, elements: Sequence[Element], size: int, overlap: int) -> list[Chunk]:
    """Windows over the text as the pages print it, elements one per line."""
    text, starts = "", []
    for e in elements:
        starts.append(len(text))
        text += e.text + "\n"
    words = [m.span() for m in WORD.finditer(text)]
    owner = []  # the element each word is in
    i = 0
    for start, _ in words:
        while i + 1 < len(starts) and starts[i + 1] <= start:
            i += 1
        owner.append(i)
    chunks = []
    step = max(1, size - overlap)
    for first in range(0, len(words), step):
        last = min(first + size, len(words)) - 1
        els = elements[owner[first] : owner[last] + 1]
        chunks.append(
            Chunk(
                doc_id,
                len(chunks),
                min(e.page for e in els),
                max(e.page for e in els),
                els[0].clause,
                els[0].heading,
                text[words[first][0] : words[last][1]],
                last - first + 1,
            )
        )
        if last == len(words) - 1:
            break
    return chunks


# The clause tree.


@dataclass(slots=True)
class _Unit:
    """The smallest thing a chunk is made of: a whole paragraph or heading, a sentence of a long
    paragraph, or a table row."""

    el: int  # the element's index in the document
    page: int
    text: str
    words: int
    table: int | None = None  # the table it's a row of (the element that starts the table)
    header: str | None = None  # that table's header row


@dataclass(slots=True)
class _El:
    index: int
    path: tuple[str, ...]
    heading: str | None
    kind: str
    units: list[_Unit]
    words: int  # as a chunk of its own, with its table's header
    flows: bool = False  # a table that runs over pages: its rows flow over the page break

    def parts(self, size: int) -> list[_Unit]:
        """Units small enough to pack: a long paragraph's sentences, cut into windows of SIZE
        words if one sentence is longer (a table row is never cut)."""
        if self.kind == "table":
            return self.units
        (unit,) = self.units
        out = []
        for sentence in _sentences(unit.text):
            spans = [m.span() for m in WORD.finditer(sentence)]
            if len(spans) <= size:
                out.append(_Unit(unit.el, unit.page, sentence, len(spans)))
                continue
            for i in range(0, len(spans), size):
                window = spans[i : i + size]
                text = sentence[window[0][0] : window[-1][1]]
                out.append(_Unit(unit.el, unit.page, text, len(window)))
        return out


@dataclass(slots=True)
class _Piece:
    units: list[_Unit]
    heading: str | None
    whole: bool  # whole clauses only: may be packed with whole siblings
    paths: list[tuple[str, ...]] = field(default_factory=list)


def _clause(doc_id: str, elements: Sequence[Element], size: int) -> list[Chunk]:
    els = _prepare(elements)
    pieces: list[_Piece] = []
    for _, run in groupby(els, key=lambda e: _key(e, 0)):
        pieces += _pack(list(run), 1, size)  # regulations are never packed together
    chunks = []
    for piece in pieces:
        content = _render(piece.units)
        chunks.append(
            Chunk(
                doc_id,
                len(chunks),
                min(u.page for u in piece.units),
                max(u.page for u in piece.units),
                _common(piece.paths),
                piece.heading,
                content,
                count_words(content),
            )
        )
    return chunks


def _prepare(elements: Sequence[Element]) -> list[_El]:
    """Elements with their clause paths, split into units; tables' rows tied to the table they
    belong to, over page breaks; headings given the clause and heading of the text below."""
    out = []
    table: tuple[int, str] | None = None  # the last table started: (its element, header row)
    for i, e in enumerate(elements):
        if e.kind == "table":
            head, _separator, *rows = e.text.split("\n")
            if e.continued and table is not None:
                rows = [head, *rows]  # a continued table's first line is a row
            else:
                table = (i, head)
            units = [_Unit(i, e.page, r, count_words(r), *table) for r in rows if r.strip()]
            if not units:  # a table that's only a header
                units = [_Unit(i, e.page, "", 0, *table)]
        else:
            text = " ".join(line.strip() for line in e.text.split("\n") if line.strip())
            units = [_Unit(i, e.page, text, count_words(text))]
        out.append(_El(i, _path(e.clause), e.heading, e.kind, units, _size(units)))
    for el, after in zip(out, out[1:], strict=False):
        if el.kind == "table" and after.kind == "table" and elements[after.index].continued:
            el.flows = after.flows = True
    following: _El | None = None
    for el in reversed(out):
        if el.kind == "heading" and following is not None:
            el.path, el.heading = following.path, following.heading
        elif el.kind != "heading":
            following = el
    return out


def _pack(els: list[_El], depth: int, size: int) -> list[_Piece]:
    """ELS share their clause path down to DEPTH; pack them into pieces of at most SIZE words."""
    units = [u for e in els for u in e.units]
    if _size(units) <= size:
        return [_piece(els, units, whole=True)]
    runs = [(key, list(run)) for key, run in groupby(els, key=lambda e: _key(e, depth))]
    if all(key is None for key, _ in runs):
        return _split(els, size)  # no sub-clauses to split into
    pieces: list[_Piece] = []
    for key, run in runs:
        if key is None:  # the clause's own text, before (or between) its sub-clauses
            run_units = [u for e in run for u in e.units]
            fits = _size(run_units) <= size
            pieces += [_piece(run, run_units, whole=True)] if fits else _split(run, size)
            continue
        inner = _pack(run, depth + 1, size)
        if len(inner) > 1:  # parts of one sub-clause: not to be packed with another's
            inner = [replace(p, whole=False) for p in inner]
        pieces += inner
    return _merge(pieces, size)


def _split(els: list[_El], size: int) -> list[_Piece]:
    """Text with no sub-clauses that's too long: elements packed whole where they fit, else
    their sentences or rows; a table that runs over pages always by rows, as one table. A
    heading left at the end of a piece moves to the next."""
    atoms: list[tuple[_El, list[_Unit]]] = []
    for e in els:
        if e.words <= size and not e.flows:
            atoms.append((e, e.units))
        else:
            atoms += [(e, [u]) for u in e.parts(size)]
    pieces: list[_Piece] = []
    current: list[tuple[_El, list[_Unit]]] = []
    for atom in atoms:
        units = [u for _, us in current for u in us] + atom[1]
        if current and _size(units) > size:
            carry = []
            while len(current) > 1 and current[-1][0].kind == "heading":
                carry.insert(0, current.pop())
            pieces.append(_atoms_piece(current))
            current = carry
        current.append(atom)
    if current:
        pieces.append(_atoms_piece(current))
    return pieces


def _atoms_piece(atoms: list[tuple[_El, list[_Unit]]]) -> _Piece:
    els = list({id(e): e for e, _ in atoms}.values())
    return _piece(els, [u for _, us in atoms for u in us], whole=False)


def _merge(pieces: list[_Piece], size: int) -> list[_Piece]:
    """Neighbouring whole clauses under the same heading, packed together up to SIZE words."""
    out: list[_Piece] = []
    for p in pieces:
        last = out[-1] if out else None
        if (
            last is not None
            and last.whole
            and p.whole
            and last.heading == p.heading
            and _size(last.units + p.units) <= size
        ):
            out[-1] = _Piece(last.units + p.units, last.heading, True, last.paths + p.paths)
        else:
            out.append(p)
    return out


def _piece(els: list[_El], units: list[_Unit], whole: bool) -> _Piece:
    return _Piece(units, els[0].heading, whole, [e.path for e in els])


def _key(el: _El, depth: int) -> str | None:
    return el.path[depth] if len(el.path) > depth else None


def _path(clause: str | None) -> tuple[str, ...]:
    if not clause:
        return ()
    m = PREFIX.match(clause)
    prefix = m.group(0) if m else ""
    head = (prefix if prefix.endswith(", ") else prefix + ", ",) if prefix else ()
    return head + tuple(PART.findall(clause[len(prefix) :]))


def _common(paths: list[tuple[str, ...]]) -> str | None:
    """The deepest clause holding them all: "5(1)" for 5(1)(a) and 5(1)(b)."""
    if not paths:
        return None
    common = paths[0]
    for path in paths[1:]:
        n = 0
        while n < min(len(common), len(path)) and common[n] == path[n]:
            n += 1
        common = common[:n]
    return "".join(common).removesuffix(", ") or None


def _size(units: list[_Unit]) -> int:
    """Words in the rendered units: each run of one table's rows brings its header row."""
    words, table = 0, None
    for u in units:
        if u.table is not None and u.table != table and u.header:
            words += count_words(u.header)
        words += u.words
        table = u.table
    return words


def _render(units: list[_Unit]) -> str:
    lines: list[str] = []
    table = None
    for u in units:
        if u.table is not None and u.table != table and u.header:
            columns = len(re.split(r"(?<!\\)\|", u.header)) - 2
            lines += [u.header, "|" + "---|" * max(columns, 1)]
        if u.text:
            lines.append(u.text)
        table = u.table
    return "\n".join(lines)


def _sentences(text: str) -> list[str]:
    out: list[str] = []
    start = 0
    for m in SENTENCE_END.finditer(text):
        if SHORT_FORMS.search(text[start : m.start()]):
            continue
        out.append(text[start : m.start()])
        start = m.end()
    out.append(text[start:])
    return [s for s in out if s.strip()]
