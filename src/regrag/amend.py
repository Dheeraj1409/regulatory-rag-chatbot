"""Amendments: what each amendment notification changes, where, and from when; and, for any
passage, the amendments that changed its text.

An amendment is a list of instructions in fixed drafting language:

    3. In the said regulations, in regulation 2.1,- (c) for sub-regulation 2.1.7, the following
    shall be substituted, namely:- "2.1.7 Validity of Registration and License.- (1) ..."

Each instruction becomes a Change: the clauses it changes, in the notation the structure step
cites ("2.1.7", "Schedule II, 2.2", "5(3)(c)(i)"); what it does (substitute, insert, omit,
renumber); where it says it, as printed; and the new text it quotes.

Read as text, not from the structure step's clause tree. Labels inside quoted text number the
regulation being amended, and the structure step sometimes misses a quote's end (labelling-amd-5
files instructions (d) and (e) under "2(c)(iv)"). So the instructions are read as a stream: a
label starts an instruction when it's outside quotes and followed by an instruction's words ("(b)
for", "(ii) in", "(A) after"); a stack of open labels gives each one its parents, whose words
("in regulation 2.1,-") say where it applies. An instruction's own words go on from there ("for
sub-regulation 2.1.7"), and the two together name the clause.

A Link joins a change to the clause it touched in the regulation as first published, and in its
compendium (the consolidated text). In the original, the clause is now `amended`. A compendium
has `included` the change when the date it's consolidated to is on or after the amendment's,
and `not_included` it when that date is before. The FPSFA chapters and the licensing compendium
have no date: there, the text decides, against the original as a baseline (a new definition
can keep half the old one's words). A compendium that prints half the new text's 4-word runs,
a quarter more than the original did, has included it; one that prints barely more than the
original hasn't; anything else is `unknown` (so is an omission, which has no new text). Where
both are known, the report counts how often text and dates agree.

A passage (a chunk of a regulation or compendium) is affected by a link on the same document
when their clauses nest (one is the other or holds it) and their pages overlap. A change to one
row of a table ("against serial number 4 relating to Ochratoxin A") affects only the passages
that name the row. The answer step shows each cited passage's amendments, with dates (the
spec's "Amendment: ... changed ..., effective ..."); Amending puts the amendment's own passage
next to a passage whose text it replaced, so the answer model sees the newer text.

Not done: amendments of amendments (a later notification changing what an earlier one
inserted); compendiums' "4[" markers (they number the closing note's list of notifications,
which would name amendments missing from the corpus); clauses the structure step numbered wrong.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote

import psycopg
import yaml

from regrag.chunk import load_elements
from regrag.evals import Conversational, Passage, Retriever
from regrag.structure import Element
from regrag.testset import normalize

Action = Literal["substitute", "insert", "omit", "renumber"]
Status = Literal["amended", "included", "not_included", "unknown"]

GOLD = Path("evals/amendments.yaml")
# Without a date, a compendium has a change if it prints half its new text's 4-word runs, a
# quarter more than the original did; it hasn't if it prints barely more than the original
# (under 0.1). A new text under 8 words says nothing.
INCLUDED = 0.5
INCLUDED_GAIN = 0.25
NOT_INCLUDED_GAIN = 0.1
SHINGLE = 4
MIN_SHINGLES = 5
COARSE = 40  # a link to an ancestor clause with more elements than this is too vague to keep
SPAN = 5  # ... or one whose elements are spread over more pages than this
ANCHOR = 8  # words of the changed clause a passage under a broader clause must print
FOLLOWING = 1500  # characters after an insertion's anchor where its new text should be
EXCERPT = 300  # characters of new text shown with an answer
PER_PASSAGE = 2  # newer passages Amending adds after one passage
# A change worth a passage of its own: new text of at least this many words, or a clause
# omitted. A word swapped ("for the word „Schedule II‟, „Schedule I‟") only gets a note.
SUBSTANTIVE_WORDS = 15

# Quotes open with “ ‘ „ ― and close with ” ’ ‟ ‖ (the Gazette uses all of them). A ’ between
# letters is an apostrophe.
OPEN = "“‘„―"
CLOSE = "”’‟‖"
# The end of a quoted insertion: a closing quote and ; or . — every quote is closed there, so
# one quote the PDF lost can't hide the rest of the document.
QUOTE_END = re.compile(r"[”’‟‖]+\s*[;.]")
# Where the instructions start ("2. In the ...") and end (the Gazette's advert number, or the
# closing note on the principal regulations).
FIRST = re.compile(r"(?:^|\s)2\.\s*In\s+the\b")
END = re.compile(r"\[ADVT|\bNote\s*:\s*The\s+principal\s+regulations?|\bNote\s*:\s*The\s+Food")
# A label that starts an instruction: outside quotes, followed by the words one starts with.
START = re.compile(
    r"(?:(?<=\s)|^)(?P<label>\d{1,2}\.|\((?:[ivxl]{1,6}|[a-z]{1,2}|[A-Z]|\d{1,2}[A-Z]?)\))\s*"
    r"(?=(?:In|in|For|for|After|after|Before|before|Under|under|Against|against"
    r"|the\s+(?:words?|entry|entries|serial|proviso|Table|table|note|heading|existing|figures?)"
    r"|clauses?|sub-\s?(?:regulations?|clauses?|paragraphs?|items?)|serial|S\.\s?No|Sl\.\s?No"
    r"|SI\.\s?No|items?|Schedules?|regulations?|paragraphs?)\b)"
)
AFTER = set(",;:.-–—|)]" + CLOSE + '"')  # what a label follows
NAMELY = re.compile(r"\bnamel?y\b\s*[,:;]?\s*[-–—]*\s*")
ACTION = re.compile(
    r"\b(?:shall|will)\s+(?:respectively\s+)?be\s+"
    r"(substituted|inserted|added|omitted|deleted|renumbered)",
    re.IGNORECASE,
)
ACTIONS: dict[str, Action] = {
    "substituted": "substitute",
    "inserted": "insert",
    "added": "insert",
    "omitted": "omit",
    "deleted": "omit",
    "renumbered": "renumber",
}
QUOTED = re.compile(r"[“‘„―\"][^”’‟‖\"]{0,400}?[”’‟‖\"]")
# A label in quotes ("in clause „1‟", "serial no. „3‟") is still a label.
QUOTED_LABEL = re.compile(r"[“‘„―\"]\s*(\(?\w{1,4}\)?)\s*[”’‟‖\"]")
# "for the “Schedule IV”, the following Schedule shall be substituted": a location in quotes.
# ("for the word and figures „Schedule II‟" isn't: those are the words replaced.)
QUOTED_REF = re.compile(
    r"\bfor\s+(the\s+)?[“‘„―\"]\s*((?:Schedule|Appendix|Annexure|Form)\b[^”’‟‖\"]{0,12}?)\s*[”’‟‖\"]"
)
# The structure step has no clauses inside a table: what an instruction names after "in the
# Table" (rows, items, columns) is cited by the clause that holds the table.
IN_TABLE = re.compile(r"\b(?:in|under)\s+(?:the\s+)?(?:second\s+|first\s+)?table\b", re.I)
# Words after these say what's put in, not where: "after clause 21 the following clauses".
WHAT_FOLLOWS = re.compile(r"\b(?:the\s+)?following\b|\bshall\s+(?:respectively\s+)?be\b")
# "In sub-regulation (4) of regulation 4" reads "in regulation 4, in sub-regulation (4)".
OF_REGULATION = re.compile(
    r"(?P<inner>(?:sub-regulation|clause|sub-clause)\s*\(\w{1,5}\))\s+of\s+"
    r"(?P<outer>(?:regulation|sub-regulation)\s*[\d.]+)"
)
LABEL = (
    r"(?:\d+(?:\.\d+)+"  # 2.1.7
    r"|\(\s*\w{1,5}\s*\)(?:\s*\(\s*\w{1,5}\s*\))*"  # (b)(ii)(C)
    r"|\d+[A-Z]?\b|[ivxl]{1,6}\b|[a-z]\b)"  # 4, ii, a
)
LABELS = rf"{LABEL}(?:\s*(?:,|and|to|&)\s*{LABEL})*"
OWN_LABEL = r"(?:[IVXL]+(?:\s?[A-Z](?![a-z]))?|\d+[A-Z]?|[A-Z])\b"
OWN_LABELS = rf"{OWN_LABEL}(?:\s*(?:,|and|to|&)\s*{OWN_LABEL})*"
MENTION = re.compile(
    r"\b(?P<kind>sub-regulations?|regulations?|sub-clauses?|clauses?|sub-paragraphs?|paragraphs?"
    rf"|sub-items?|items?|sub-sections?|sections?)(?![a-z])\s*[-–,]?\s*(?P<labels>{LABELS})"
    r"|\b(?P<own>(?i:schedules?|appendix|appendices|annexures?|annex|forms?|chapter|part))(?![a-z])"
    rf"\s*[-–—]*\s*(?P<own_labels>{OWN_LABELS})"
)
OWN_KINDS = {"schedule": "Schedule", "appendix": "Appendix", "annexure": "Annexure", "form": "Form"}
# Words for something inside a clause: a change to a whole schedule names none of them.
DETAIL = re.compile(
    r"\b(?:tables?|serial|S\.\s?No|Sl\.\s?No|SI\.\s?No|entry|entries|heading|columns?|notes?"
    r"|words?|items?|proviso|category|explanation)\b",
    re.IGNORECASE,
)
SERIAL = re.compile(
    r"(?:serial\.?\s+(?:number|no)\.?|S\.\s?No\.?|Sl\.\s?No\.?|SI\.\s?No\.?)\s*\(?(\w{1,5})\)?",
    re.IGNORECASE,
)
ABOUT = re.compile(
    r"(?:relating\s+to|under\s+the\s+heading|against\s+the\s+(?:Parameter|entry))\s+(?:the\s+)?"
    r"(?:entry\s+)?(?:[‘“„―\"](?P<quoted>[^’”‟‖\"]{2,80})[’”‟‖\"]"
    r"|(?P<plain>[A-Z][\w-]*(?:\s+[A-Z0-9][\w-]*){0,4}))"
)
PREAMBLE = re.compile(
    r"^\s*In\s+the\s+(?:said\s+regulations?|Food\s+Safety.*?Regulations?,?\s*\d{4})\s*,?\s*"
    r"(?:\((?:here\s?in\s?after|hereafter)[^)]*\))?\s*,?\s*[-–—]*\s*",
    re.IGNORECASE,
)
TAIL = re.compile(r",?\s*(?:the\s+)?following\b.*$|[\s,;:\-–—]+$", re.IGNORECASE | re.DOTALL)
SIGNATURE = re.compile(r"[”’‟‖]?\s*[.;]?\s*[A-Z][A-Z. ]{3,},\s*Chief\s+Executive\s+Officer.*$")


@dataclass
class Change:
    amendment: str  # its doc_id
    clause: str  # the instruction's own label path in the amendment: "3(c)"
    page: int
    action: Action
    targets: list[str]  # clauses it changes, in the structure step's notation; [] if none found
    where: str  # its location as printed: "in regulation 2.1, for sub-regulation 2.1.7"
    text: str = ""  # the new text it quotes ("" for an omission)
    serial: str | None = None  # a table row it names: "serial number 4"
    about: list[str] = field(default_factory=list)  # names it gives: "relating to ‘Lead’"
    whole: bool = False  # it acts on a whole schedule ("for Schedule II A ... substituted")


@dataclass
class Link:
    change: Change
    doc_id: str  # the regulation as first published, or a compendium
    clause: str  # the clause found: the target, a row of it, or (exact=False) an ancestor
    exact: bool
    page_start: int
    page_end: int
    status: Status
    overlap: float | None  # share of the new text's 4-word runs the document prints
    anchor: str = ""  # the changed clause's first words, normalized: a broader passage holds them
    by_text: Status | None = None  # a compendium's status from its text alone, for the report


@dataclass(frozen=True)
class Doc:
    doc_type: str
    regulation: str
    title: str = ""
    url: str = ""
    notified_on: date | None = None
    in_force_on: date | None = None
    consolidated_to: date | None = None


# Reading the instructions.


@dataclass
class _Node:
    kind: str  # num ("2."), digit ("(1)"), lower ("(a)"), roman ("(i)"), upper ("(A)")
    label: str
    span: str = ""
    page: int = 0


def parse(amendment: str, elements: Sequence[Element]) -> list[Change]:
    """Every instruction in an amendment's elements (its English text in reading order)."""
    stream, pages = _stream(elements)
    start = FIRST.search(stream)
    if not start:
        return []
    end = END.search(stream, start.end())
    body_end = end.start() if end else len(stream)
    stack: list[_Node] = []
    starts = []
    for pos, label, inside in _starts(stream, start.start(), body_end):
        # Inside quotes, a label numbers the text being inserted, unless the quote never
        # closed (the PDF lost it: claims-amd-1's "(2A) ... Schedule – IIA."): a label that
        # continues an open level and goes on in lower case ("(2) in Schedule-I") is the
        # next instruction.
        lower = stream[pos + len(label) :].lstrip()[:1].islower()
        if inside and not (lower and _continues(label, stack)):
            continue
        starts.append((pos, label))
        _push(stack, _Node(_kind(label, stack), label.strip("().").strip()))
    stack = []
    changes: list[Change] = []
    for i, (pos, label) in enumerate(starts):
        span_end = starts[i + 1][0] if i + 1 < len(starts) else body_end
        node = _Node(_kind(label, stack), label.strip("().").strip())
        node.span = stream[pos + len(label) : span_end].strip()
        node.page = _page(pages, pos)
        _push(stack, node)
        change = _change(amendment, stack)
        if change:
            changes.append(change)
    return changes


def _push(stack: list[_Node], node: _Node) -> None:
    """A label of a kind already open closes that level and everything under it ((b) after
    (a)'s sub-clauses); a new kind opens a level under the last; "3." closes them all."""
    while stack and (node.kind == "num" or any(n.kind == node.kind for n in stack)):
        if stack.pop().kind == node.kind:
            break
    stack.append(node)


def _continues(label: str, stack: list[_Node]) -> bool:
    """Whether LABEL is the next of an open level: "(2)" after "(1)", "(c)" after "(b)"."""
    kind = _kind(label, stack)
    last = next((n for n in reversed(stack) if n.kind == kind), None)
    if last is None:
        return False
    value = _value(label.strip("().").strip(), kind)
    return value is not None and value == _value(last.label, kind) + 1


def _value(label: str, kind: str) -> int:
    if kind in ("num", "digit"):
        return int(re.match(r"\d+", label).group())  # pyright: ignore[reportOptionalMemberAccess]
    if kind == "roman":
        total, prev = 0, 0
        for ch in reversed(label):
            v = {"i": 1, "v": 5, "x": 10, "l": 50}[ch]
            total, prev = (total - v, prev) if v < prev else (total + v, v)
        return total
    return ord(label[-1].lower()) - ord("a") + 1


def _stream(elements: Sequence[Element]) -> tuple[str, list[tuple[int, int]]]:
    """The elements' text as one line, and (offset, page) where each element starts."""
    parts, pages, offset = [], [], 0
    for el in elements:
        text = re.sub(r"\s+", " ", el.text).strip()
        pages.append((offset, el.page))
        parts.append(text)
        offset += len(text) + 1
    return " ".join(parts), pages


def _page(pages: list[tuple[int, int]], pos: int) -> int:
    page = pages[0][1] if pages else 0
    for offset, p in pages:
        if offset > pos:
            break
        page = p
    return page


def _starts(text: str, begin: int, end: int) -> list[tuple[int, str, bool]]:
    """(position, label, inside quotes) of each label that may start an instruction."""
    depth, inside = 0, [False] * (end - begin)
    closes = {m.end() - 1 for m in QUOTE_END.finditer(text, begin, end)}
    for i in range(begin, end):
        ch = text[i]
        prev = text[i - 1] if i > 0 else " "
        nxt = text[i + 1] if i + 1 < len(text) else " "
        if ch in OPEN and not (ch == "‘" and prev.isalpha()):
            depth += 1
        elif ch in CLOSE and depth and not (ch == "’" and prev.isalpha() and nxt.isalpha()):
            depth -= 1
        if i in closes:
            depth = 0
        inside[i - begin] = depth > 0
    out = []
    for m in START.finditer(text, begin, end):
        label = m.group("label")
        before = text[begin : m.start()].rstrip()[-1:]
        if before and before not in AFTER:
            continue
        # a top-level instruction is "N. In the ..."; a bare "11." in a table is a row number
        if label.endswith(".") and text[m.end() : m.end() + 3].lower() != "in ":
            continue
        out.append((m.start(), label, inside[m.start() - begin]))
    return out


def _kind(label: str, stack: list[_Node]) -> str:
    if label.endswith("."):
        return "num"
    inner = label.strip("()")
    if inner[0].isdigit():
        return "digit"
    if inner.isupper():
        return "upper"
    if set(inner) <= set("ivxl"):
        # (i) after (h) is a letter; anywhere else a Roman numeral
        lower = next((n for n in reversed(stack) if n.kind == "lower"), None)
        if lower and len(inner) == 1 and ord(inner) == ord(lower.label[-1]) + 1:
            return "lower"
        return "roman"
    return "lower"


def _change(amendment: str, stack: list[_Node]) -> Change | None:
    """The change the innermost open label makes, if it's an instruction (it says "shall be
    substituted", ...); its parents say where."""
    node = stack[-1]
    head, text = _split(node.span)
    bare = _unquoted(head)
    actions = ACTION.findall(bare)
    if not actions:
        return None
    action = ACTIONS[actions[-1].lower()]
    context = [_split(n.span)[0] for n in stack[:-1]]
    # "sub-regulation (1) (a) shall be renumbered as (1A) and after sub-regulation (1A) ...
    # inserted": the clause is the one renumbered, as the original numbers it
    renumbered = re.search(r"\bshall\s+be\s+renumbered\b", head)
    own = head[: renumbered.start()] if renumbered else head
    mentions: list[tuple[str, list[str]]] = []
    in_table = False
    for h in [*context, own]:
        table = IN_TABLE.search(h)
        found = _mentions(h[: table.start()] if table else h)
        # after "in the Table", only a fresh start ("in Schedule 2", "in regulation 8") counts
        if in_table and not (found and found[0][0] in (*OWN_KINDS, "regulation")):
            continue
        mentions += found
        in_table = bool(table)
    if not text and action != "omit":
        quoted = QUOTED.findall(head)  # "for the words “X”, the words “Y” shall be substituted"
        text = quoted[-1].strip(OPEN + CLOSE + '"') if quoted else ""
    serial = SERIAL.search(head)
    return Change(
        amendment=amendment,
        clause=_own_clause(stack),
        page=node.page,
        action=action,
        targets=_targets(mentions),
        where=_where([*context, head]),
        text=_clean_text(text) if action != "omit" else "",
        serial=serial.group(1) if serial else None,
        about=[(m.group("quoted") or m.group("plain")).strip() for m in ABOUT.finditer(head)],
        whole=bool(mentions) and mentions[-1][0] in OWN_KINDS and not DETAIL.search(_where([own])),
    )


def _split(span: str) -> tuple[str, str]:
    """An instruction's words, and the new text after its "namely"."""
    m = NAMELY.search(span)
    return (span[: m.start()], span[m.end() :]) if m else (span, "")


def _unquoted(head: str) -> str:
    head = QUOTED_REF.sub(r"for \1\2", head)
    head = QUOTED_LABEL.sub(r" \1 ", head)
    return QUOTED.sub(" ", head)


def _mentions(head: str) -> list[tuple[str, list[str]]]:
    """(kind, labels) of each clause the words name, in order: "in regulation 5, in
    sub-regulation (3)" -> [("regulation", ["5"]), ("sub-regulation", ["(3)"])]."""
    text = re.sub(r"sub-\s+", "sub-", _unquoted(head))
    text = text[: m.start()] if (m := WHAT_FOLLOWS.search(text)) else text
    text = OF_REGULATION.sub(r"\g<outer>, \g<inner>", text)
    out = []
    for m in MENTION.finditer(text):
        if m.group("own"):
            kind = m.group("own").lower()
            kind = {"appendices": "appendix", "annex": "annexure"}.get(kind, kind.rstrip("s"))
            labels = re.split(r"\s*(?:,|and|to|&)\s*", m.group("own_labels"))
            out.append((kind, [label.replace(" ", "") for label in labels if label]))
        else:
            kind = m.group("kind").removesuffix("s")
            out.append((kind, _labels(m.group("labels"))))
    return out


def _labels(text: str) -> list[str]:
    """ "(2) to (4)" -> (2), (3), (4); "6,7 and 8" -> 6, 7, 8; "(b)(ii)(C)" stays one label."""
    parts = re.split(r"\s*(,|and|&|to)\s*", text)
    labels, ranges = [], set()
    for i, part in enumerate(parts):
        if i % 2:
            if part == "to":
                ranges.add(len(labels))
            continue
        if part:
            labels.append(re.sub(r"\s+", "", part))
    out: list[str] = []
    for i, label in enumerate(labels):
        if i in ranges and out:
            a, b = out[-1].strip("()"), label.strip("()")
            if a.isdigit() and b.isdigit() and int(a) < int(b) <= int(a) + 30:
                wrap = label.startswith("(")
                out += [f"({n})" if wrap else str(n) for n in range(int(a) + 1, int(b))]
        out.append(label)
    return out


def _targets(mentions: list[tuple[str, list[str]]]) -> list[str]:
    """The clauses, in the structure step's notation. Each mention goes one level down from the
    ones before: "regulation 5" "sub-regulation (3)" "clause (c)" -> "5(3)(c)"; a section
    number replaces the number ("regulation 2.1", "sub-regulation 2.1.7" -> "2.1.7"); a
    schedule starts again ("Schedule II", "paragraph 1", "sub-paragraph (3)" ->
    "Schedule II, 1(3)"). The last mention may name several: "clauses (2) to (4)"."""
    if not mentions:
        return []
    state = _State()
    for kind, labels in mentions[:-1]:
        state.apply(kind, labels[0])
    kind, labels = mentions[-1]
    out = []
    for label in labels:
        s = state.copy()
        s.apply(kind, label)
        if (t := s.clause()) and t not in out:
            out.append(t)
    return out


@dataclass
class _State:
    prefix: str = ""
    number: str | None = None
    subs: list[tuple[str, str]] = field(default_factory=list)

    def copy(self) -> "_State":
        return _State(self.prefix, self.number, list(self.subs))

    def apply(self, kind: str, label: str) -> None:
        if kind in OWN_KINDS:
            self.prefix, self.number, self.subs = f"{OWN_KINDS[kind]} {label}", None, []
        elif kind in ("chapter", "part"):
            pass
        elif re.fullmatch(r"\d+(?:\.\d+)+", label):
            self.number, self.subs = label, []
        elif kind in ("regulation", "section"):
            self.number, self.subs = label.strip("()"), []
        elif self.number is None and self.prefix and label.isdigit():
            self.number = label  # "Schedule II, in paragraph 2": its numbered paragraphs
        else:
            parts = re.findall(r"\(\s*(\w+)\s*\)", label) or [label]
            # "sub-regulation (1)(a) shall be renumbered as (1A) and after sub-regulation (1A)":
            # a kind already open is replaced, not nested
            for i, (k, _) in enumerate(self.subs):
                if k == kind:
                    self.subs = self.subs[:i]
                    break
            self.subs += [(kind, f"({p})") for p in parts]

    def clause(self) -> str:
        body = (self.number or "") + "".join(p for _, p in self.subs)
        if self.prefix:
            return f"{self.prefix}, {body}" if body else self.prefix
        return body


def _own_clause(stack: list[_Node]) -> str:
    out = ""
    for n in stack:
        out += n.label if n.kind == "num" else f"({n.label})"
    return out


def _where(heads: list[str]) -> str:
    parts = []
    for head in heads:
        head = PREAMBLE.sub("", head.strip())
        head = re.sub(r"^\s*(?:\d{1,2}\.|\(\w{1,5}\))\s*", "", head)
        head = TAIL.sub("", head).strip(" ,;:-–—")
        if head:
            parts.append(head)
    return ", ".join(parts)[:400]


def _clean_text(text: str) -> str:
    text = SIGNATURE.sub("", text.strip())
    return text.strip(" ,;:-–—" + OPEN + CLOSE + '"').strip()


# Linking changes to the clauses they changed.


_OWN = re.compile(r"(?:Schedule|Appendix|Annexure|Form)\b")


def _path(clause: str) -> tuple[str, ...]:
    """ "Schedule II, 2.2(1)" -> ("Schedule II", "2.2", "(1)"): nesting is a prefix."""
    prefix, _, rest = clause.rpartition(", ") if ", " in clause else ("", "", clause)
    if not prefix and _OWN.match(rest):
        return (rest,)
    parts = re.findall(r"\([^)]*\)|[^()]+", rest)
    return ((prefix,) if prefix else ()) + tuple(p.strip() for p in parts if p.strip())


def nests(a: str | None, b: str | None) -> bool:
    """Whether one clause is the other or holds it."""
    if not a or not b:
        return False
    pa, pb = _path(a), _path(b)
    n = min(len(pa), len(pb))
    return pa[:n] == pb[:n]


def _shingles(text: str) -> set[tuple[str, ...]]:
    words = normalize(text).split()
    return {tuple(words[i : i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}


def link(
    changes: Sequence[Change], docs: dict[str, Doc], elements: dict[str, list[Element]]
) -> list[Link]:
    """Each change's links to the clauses it changed in its regulation's original and
    compendiums. A target that isn't found falls back to its nearest ancestor (exact=False),
    unless that holds more than COARSE elements; a row's serial number is tried as a clause
    first ("Annexure 3, 8": licensing numbers its conditions as clauses)."""
    out = []
    for change in changes:
        amendment = docs[change.amendment]
        family = sorted(
            (
                d
                for d, doc in docs.items()
                if doc.regulation == amendment.regulation
                and doc.doc_type in ("act", "regulation", "compendium")
                and d in elements
            ),
            key=lambda d: docs[d].doc_type == "compendium",  # originals first: the baseline
        )
        new = _shingles(change.text) if change.text else set()
        for target in change.targets:
            base = 0.0  # how much of the new text the original already prints
            for doc_id in family:
                found = _find(change, target, elements[doc_id])
                if not found:
                    continue
                clause, exact, matched, window = found
                overlap = None
                if len(new) >= MIN_SHINGLES:
                    printed = _shingles(" ".join(e.text for e in matched) + " " + window)
                    overlap = len(new & printed) / len(new)
                doc = docs[doc_id]
                if doc.doc_type != "compendium":
                    base = max(base, overlap or 0.0)
                    status: Status = "amended"
                    by_text = None
                else:
                    by_text = _by_text(overlap, base)
                    status = _by_date(doc, amendment) or by_text
                pages = [e.page for e in matched]
                anchor = " ".join(normalize(matched[0].text).split()[:ANCHOR])
                out.append(
                    Link(change, doc_id, clause, exact, min(pages), max(pages), status, overlap,
                         anchor=anchor, by_text=by_text)
                )  # fmt: skip
    _infer_dates(out, docs)
    return out


def _infer_dates(links: list[Link], docs: dict[str, Doc]) -> None:
    """A compendium with no date is consolidated at least to the newest amendment whose new
    text it prints: its `unknown` links from amendments up to then are `included` (the FPSFA
    chapters print a 2024 amendment's rice standards, so a 2018 omission is in them too)."""
    upto: dict[str, date] = {}
    for lk in links:
        when = docs[lk.change.amendment].notified_on
        if lk.by_text == "included" and when and not docs[lk.doc_id].consolidated_to:
            upto[lk.doc_id] = max(upto.get(lk.doc_id, when), when)
    for lk in links:
        when = docs[lk.change.amendment].notified_on
        if lk.status == "unknown" and when and lk.doc_id in upto and when <= upto[lk.doc_id]:
            lk.status = "included"


def _by_date(compendium: Doc, amendment: Doc) -> Status | None:
    """The dates decide when there are both. Text can look printed when it isn't: a
    substitution that keeps most of the old words (labelling-amd-5's logo paragraph has 0.66
    of its runs in a compendium consolidated before it)."""
    if compendium.consolidated_to and amendment.notified_on:
        return "included" if compendium.consolidated_to >= amendment.notified_on else "not_included"
    return None


def _by_text(overlap: float | None, base: float) -> Status:
    """Whether a compendium prints a change's new text, against how much of it the original
    (the text before the change) already printed: licensing-amd-4's new definition of a petty
    food business keeps half the old one's words."""
    if overlap is None:
        return "unknown"
    gain = overlap - base
    if overlap >= INCLUDED and gain >= INCLUDED_GAIN:
        return "included"
    if gain < NOT_INCLUDED_GAIN:
        return "not_included"
    return "unknown"


def _find(
    change: Change, target: str, els: list[Element]
) -> tuple[str, bool, list[Element], str] | None:
    path = _path(target)
    candidates = _refined(change, target)
    ancestors = [_join(path[:n]) for n in range(len(path) - 1, 0, -1)]
    # "1.2: Definitions- 1.2.1 : In these regulations ..." on one line: the structure step
    # numbered the definitions "1.2(4)", not "1.2.1(4)"
    if re.fullmatch(r"\d+(?:\.\d+){2,}", path[0]):
        ancestors.append(_join((path[0].rsplit(".", 1)[0], *path[1:])))
    for i, cand in enumerate(candidates + ancestors):
        exact = i < len(candidates)
        matched = [e for e in els if e.clause and _within(e.clause, cand)]
        if not matched:
            continue
        if change.about:
            named = [e for e in matched if _names(e.text, change.about)]
            # a row tried as a clause must be that row: "Schedule IV, 4" may be another list
            if not named and i < len(candidates) - 1:
                continue
            matched = named or matched
        # an ancestor, or a whole schedule when the change is to something inside it ("in
        # Appendix A, under the heading ..., in Table 14"): too vague when it's big
        whole = len(_path(cand)) == 1 and _OWN.match(cand) and not change.whole
        span = max(e.page for e in matched) - min(e.page for e in matched)
        if (not exact or whole) and (len(matched) > COARSE or span > SPAN):
            return None
        last = max(i for i, e in enumerate(els) if e is matched[-1])
        window = " ".join(e.text for e in els[last + 1 : last + 8])[:FOLLOWING]
        return cand, exact, matched, window
    return None


def _refined(change: Change, target: str) -> list[str]:
    """The target, after the row it names as a clause, if any: "Annexure 3" with serial
    number 8 -> "Annexure 3, 8" (licensing numbers its conditions as clauses)."""
    if not (change.serial and change.serial.isdigit()):
        return [target]
    whole = len(_path(target)) == 1 and _OWN.match(target)
    row = f"{target}, {change.serial}" if whole else f"{target}({change.serial})"
    return [row, target]


def _join(path: tuple[str, ...]) -> str:
    if path and _OWN.match(path[0]):
        return path[0] + (", " + "".join(path[1:]) if len(path) > 1 else "")
    return "".join(path)


def _within(clause: str, target: str) -> bool:
    """CLAUSE is TARGET or inside it."""
    pc, pt = _path(clause), _path(target)
    return pc[: len(pt)] == pt


def _names(text: str, names: list[str]) -> bool:
    content = normalize(text)
    return any((n := normalize(name)) and n in content for name in names)


# Storing and loading.


async def load_docs(conn: psycopg.AsyncConnection) -> dict[str, Doc]:
    cur = await conn.execute(
        "SELECT doc_id, doc_type, regulation, title, url, notified_on, in_force_on,"
        " consolidated_to FROM documents"
    )
    return {row[0]: Doc(*row[1:]) for row in await cur.fetchall()}


async def build(conn: psycopg.AsyncConnection) -> tuple[list[Change], list[Link]]:
    """Reads every amendment, links its changes, and replaces the stored ones (a few seconds,
    so always the whole corpus, like the structure step)."""
    docs = await load_docs(conn)
    elements = await load_elements(conn)
    changes = [
        c
        for d, doc in sorted(docs.items())
        if doc.doc_type == "amendment" and d in elements
        for c in parse(d, elements[d])
    ]
    links = link(changes, docs, elements)
    async with conn.transaction():
        await conn.execute("DELETE FROM changes")
        ids = {}
        for c in changes:
            cur = await conn.execute(
                "INSERT INTO changes (amendment, clause, page, action, targets, location,"
                " new_text, serial, about) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
                " RETURNING change_id",
                (
                    c.amendment,
                    c.clause,
                    c.page,
                    c.action,
                    c.targets,
                    c.where,
                    c.text,
                    c.serial,
                    c.about,
                ),
            )
            row = await cur.fetchone()
            assert row
            ids[id(c)] = row[0]
        for lk in links:
            await conn.execute(
                "INSERT INTO change_links (change_id, doc_id, clause, exact, page_start,"
                " page_end, status, overlap, anchor) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
                " ON CONFLICT DO NOTHING",
                (
                    ids[id(lk.change)],
                    lk.doc_id,
                    lk.clause,
                    lk.exact,
                    lk.page_start,
                    lk.page_end,
                    lk.status,
                    lk.overlap,
                    lk.anchor,
                ),
            )
    return changes, links


@dataclass(frozen=True)
class Note:
    """One amendment of a cited passage, as an answer shows it."""

    n: int  # the passage's number in the answer
    status: Status
    amendment: str
    title: str
    action: Action
    clause: str  # the clause it changed, in the passage's document
    where: str  # as the amendment prints it
    notified_on: str | None
    in_force_on: str | None
    in_force: bool  # on the answer's date
    link: str  # the amendment's PDF, at the instruction's page
    text: str  # the start of the new text

    def line(self) -> str:
        verb = {
            "substitute": "substituted",
            "insert": "inserted",
            "omit": "omitted",
            "renumber": "renumbered",
        }[self.action]
        dates = ", ".join(
            filter(
                None,
                [
                    self.notified_on and f"notified {self.notified_on}",
                    self.in_force_on and f"in force {self.in_force_on}",
                ],
            )
        )
        lead = {
            "amended": "changed by",
            "not_included": "changed after this compendium by",
            "unknown": "may have been changed by",
            "included": "includes",
        }[self.status]
        out = f"[{self.n}] {lead} {self.title}" + (f" ({dates})" if dates else "")
        where = self.where if len(self.where) <= 160 else self.where[:157] + "..."
        out += f": {verb} {self.clause}" + (f" ({where})" if where else "")
        if not self.in_force:
            out += (
                f". Not in force until {self.in_force_on}: until then the earlier text applies"
                if self.in_force_on
                else ". Its date of force isn't stated"
            )
        return out


class Links:
    """Every stored link, in memory (a few hundred rows), with the documents' dates."""

    def __init__(self, links: list[Link], docs: dict[str, Doc]):
        self.docs = docs
        self.by_doc: dict[str, list[Link]] = {}
        self.by_change: dict[int, list[Link]] = {}
        for lk in links:
            self.by_doc.setdefault(lk.doc_id, []).append(lk)
            self.by_change.setdefault(id(lk.change), []).append(lk)

    def __len__(self) -> int:
        return sum(len(v) for v in self.by_doc.values())

    def affecting(self, p: Passage) -> list[Link]:
        """The links whose clause nests with the passage's and whose pages overlap it, oldest
        amendment first. A passage under a broader clause (a chunk cited "5" holds 5(1) to
        5(14)) only when it prints the changed clause's first words; a change to a named row
        only where the passage names it."""
        out = []
        content = None
        for lk in self.by_doc.get(p.doc_id, []):
            if lk.page_end < p.page_start or lk.page_start > p.page_end:
                continue
            if not nests(lk.clause, p.clause):
                continue
            change = lk.change
            deeper = len(_path(lk.clause)) > len(_path(p.clause or ""))
            if change.serial:  # a row: where the passage names it, when the change names it
                if change.about and not _names(p.content, change.about):
                    continue
            # a clause inside the passage's, or a part of one that holds the passage (its
            # heading, a proviso, some words): where the passage prints the clause's start
            elif lk.anchor and (deeper or DETAIL.search(change.where)):
                content = content if content is not None else normalize(p.content)
                if lk.anchor not in content:
                    continue
            if any(o.change is lk.change for o in out):
                continue
            out.append(lk)
        return sorted(out, key=lambda lk: (self._date(lk) or date.min, lk.change.clause))

    def in_force(self, lk: Link, as_of: date) -> bool:
        doc = self.docs.get(lk.change.amendment)
        when = doc and (doc.in_force_on or doc.notified_on)
        return bool(when and when <= as_of)

    def superseding(self, p: Passage, as_of: date) -> list[Link]:
        """The affecting links whose change the passage doesn't print yet and that are in force:
        the passage's text is out of date."""
        return [
            lk
            for lk in self.affecting(p)
            if lk.status != "included"
            and lk.change.action != "renumber"
            and self.in_force(lk, as_of)
        ]

    def notes(self, n: int, p: Passage, as_of: date) -> list[Note]:
        out = []
        for lk in self.affecting(p):
            doc = self.docs.get(lk.change.amendment, Doc("amendment", ""))
            link = quote(doc.url, safe=":/?=&%#") + f"#page={lk.change.page}" if doc.url else ""
            text = lk.change.text
            out.append(
                Note(
                    n,
                    lk.status,
                    lk.change.amendment,
                    doc.title or lk.change.amendment,
                    lk.change.action,
                    lk.clause,
                    lk.change.where,
                    doc.notified_on.isoformat() if doc.notified_on else None,
                    doc.in_force_on.isoformat() if doc.in_force_on else None,
                    self.in_force(lk, as_of),
                    link,
                    text[:EXCERPT] + ("..." if len(text) > EXCERPT else ""),
                )
            )
        return out

    def _date(self, lk: Link) -> date | None:
        doc = self.docs.get(lk.change.amendment)
        return doc.notified_on if doc else None


async def load(conn: psycopg.AsyncConnection) -> Links:
    docs = await load_docs(conn)
    cur = await conn.execute(
        "SELECT c.change_id, c.amendment, c.clause, c.page, c.action, c.targets, c.location,"
        " c.new_text, c.serial, c.about, l.doc_id, l.clause, l.exact, l.page_start, l.page_end,"
        " l.status, l.overlap, l.anchor FROM change_links l JOIN changes c USING (change_id)"
        " ORDER BY c.change_id"
    )
    changes: dict[int, Change] = {}
    links = []
    for (
        cid,
        amd,
        clause,
        page,
        action,
        targets,
        where,
        text,
        serial,
        about,
        *lk,
    ) in await cur.fetchall():
        change = changes.setdefault(
            cid, Change(amd, clause, page, action, targets, where, text, serial, about)
        )
        links.append(Link(change, *lk))
    return Links(links, docs)


# Putting the newer text next to the old.


class Amending:
    """A retriever that puts an amendment's passage right after a passage whose text it
    replaced (a regulation as first published, or a compendium older than the amendment), when
    the amendment is in force on AS_OF. The added passage takes the old one's score, so the
    answer's confidence reads it as the same match, and is marked `newer_of` it.

    DISPLACE: the list is cut back to K, so the lowest-ranked passages make room (retrieval
    evals: recall@k stays a count of K passages). Off (the answer step): the added passages come
    on top of the K, because each is the newer text of a passage already chosen; the answer
    step counts only the others against its passage count (answer.take)."""

    def __init__(
        self,
        inner: Retriever,
        links: Links,
        chunks: dict[int | None, Passage],
        as_of: date,
        per_passage: int = PER_PASSAGE,
        displace: bool = True,
    ):
        self.inner, self.links, self.as_of, self.per_passage = inner, links, as_of, per_passage
        self.displace = displace
        self.by_doc: dict[str, list[Passage]] = {}
        for p in chunks.values():
            self.by_doc.setdefault(p.doc_id, []).append(p)
        self.name = f"{inner.name}-am"
        self.config: dict[str, Any] = {
            **inner.config,
            "amendments": "after superseded passages",
            "as_of": as_of.isoformat(),
            "per_passage": per_passage,
            "displace": displace,
        }
        self.timings: dict[str, list[float]] = getattr(inner, "timings", {})
        self.errors: list[str] = getattr(inner, "errors", [])
        self.added: list[int] = []  # passages added per search, for the report

    async def search(self, question: str, k: int) -> list[Passage]:
        passages, _ = await self.search_turn(question, (), k)
        return passages

    async def search_turn(
        self, question: str, history: Sequence[str], k: int
    ) -> tuple[list[Passage], list[str]]:
        if isinstance(self.inner, Conversational):
            passages, queries = await self.inner.search_turn(question, history, k)
        else:
            passages, queries = await self.inner.search(question, k), [question]
        expanded = self.expand(passages)
        return (expanded[:k] if self.displace else expanded), queries

    def expand(self, passages: list[Passage]) -> list[Passage]:
        out: list[Passage] = []
        used: set[int | None] = set()
        added = 0
        for p in passages:
            if p.chunk_id in used:
                continue
            out.append(p)
            used.add(p.chunk_id)
            n = 0
            for lk in self.links.superseding(p, self.as_of):
                if n >= self.per_passage:
                    break
                if not substantive(lk.change):
                    continue
                newer = self.newer(lk)
                if newer is None or newer.chunk_id in used:
                    continue
                out.append(replace(newer, score=p.score, newer_of=p.chunk_id))
                used.add(newer.chunk_id)
                n += 1
                added += 1
        self.added.append(added)
        return out

    def newer(self, lk: Link) -> Passage | None:
        """The text that replaced the link's: the same clause in a compendium that includes
        the change (the consolidated text reads as a regulation, and it's where the current
        rule is cited from), else the amendment's own passage."""
        for other in self.links.by_change.get(id(lk.change), []):
            if other.status == "included" and other.doc_id != lk.doc_id:
                chunks = [
                    c
                    for c in self.by_doc.get(other.doc_id, [])
                    if c.page_start <= other.page_end
                    and c.page_end >= other.page_start
                    and nests(c.clause, other.clause)
                ]
                if chunks:
                    return max(
                        chunks,
                        key=lambda c: (
                            bool(other.anchor) and other.anchor in normalize(c.content),
                            -(c.page_end - c.page_start),
                        ),
                    )
        return self.passage(lk.change)

    def passage(self, change: Change) -> Passage | None:
        """The amendment's chunk that holds the change: on its page (or the next, where a
        quoted text starts), holding the start of its new text (an omission: its own words),
        under a clause (not the notification's preamble), and the shortest of those."""
        chunks = self.by_doc.get(change.amendment, [])
        near = [c for c in chunks if c.page_start <= change.page <= c.page_end]
        near += [c for c in chunks if c.page_start == change.page + 1]
        # the new text's start, or for an omission the instruction's own last words
        words = normalize(change.text).split()[:8] or normalize(change.where).split()[-8:]
        start = " ".join(words)

        def fit(c: Passage) -> tuple[bool, bool, int]:
            holds = bool(start) and start in normalize(c.content)
            return holds, c.clause is not None, -(c.page_end - c.page_start)

        return max(near, key=fit) if near else None


def substantive(change: Change) -> bool:
    """Whether a change is worth a passage of its own, not only a note."""
    if change.action == "omit":
        return not change.serial and "word" not in change.where.lower()
    return change.action != "renumber" and len(change.text.split()) >= SUBSTANTIVE_WORDS


# The hand-written links.


def load_gold(path: Path = GOLD) -> dict[str, list[dict[str, Any]]]:
    data = yaml.safe_load(path.read_text())
    return {a["amendment"]: a["changes"] for a in data["amendments"]}


def check(changes: Sequence[Change], gold: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Changes read vs the hand-written ones, over the amendments the gold file covers. A
    written change is found when a change read from the same amendment does the same thing to
    the same clause or one inside it (deeper is still the right place: "clause (iv)" of a
    table's row is cited by the table's clause); each read target matches one written one."""
    found, missed, extra = 0, [], []
    read_total = 0
    for amendment, written in gold.items():
        read = [c for c in changes if c.amendment == amendment]
        read_total += len(read)
        pool = [(c.action, t, _refined(c, t)) for c in read for t in c.targets]
        pool += [(c.action, None, []) for c in read if not c.targets]
        used = [False] * len(pool)
        for w in written:
            targets = w["target"] if isinstance(w["target"], list) else [w["target"]]
            for t in targets:
                hit = next(
                    (
                        i
                        for i, (a, _, alts) in enumerate(pool)
                        if not used[i] and a == w["action"] and any(_within(x, t) for x in alts)
                    ),
                    None,
                )
                if hit is None:
                    missed.append(f"{amendment} {w['at']}: {w['action']} {t}")
                else:
                    used[hit] = True
                    found += 1
        extra += [f"{amendment}: {a} {t}" for (a, t, _), u in zip(pool, used, strict=True) if not u]
    total = sum(
        len(w["target"]) if isinstance(w["target"], list) else 1 for ws in gold.values() for w in ws
    )
    pool_total = found + len(extra)
    return {
        "amendments": len(gold),
        "written": total,
        "read": read_total,
        "recall": found / total if total else 0.0,
        "precision": found / pool_total if pool_total else 0.0,
        "missed": missed,
        "extra": extra,
    }


def outdated_linked(links: Sequence[Link], items: Sequence[Any]) -> tuple[list[str], list[str]]:
    """The test set's outdated places (text an amendment replaced, testset.Evidence.outdated)
    that a link marks as out of date: (linked, not linked), as "item: doc pPAGE"."""
    linked, missed = [], []
    for item in items:
        for e in item.evidence:
            for o in e.outdated:
                where = f"{item.id}: {o.doc} p{o.page}"
                hit = any(
                    lk.doc_id == o.doc
                    and lk.page_start <= o.page <= lk.page_end
                    and lk.status != "included"
                    for lk in links
                )
                (linked if hit else missed).append(where)
    return linked, missed


def report(changes: Sequence[Change], links: Sequence[Link], docs: dict[str, Doc]) -> list[str]:
    """What `regrag amendments` prints after a build."""
    from collections import Counter

    amendments = {c.amendment for c in changes}
    actions = Counter(c.action for c in changes)
    lines = [
        f"amendments: {len(amendments)}; changes: {len(changes)} ("
        + ", ".join(f"{a} {n}" for a, n in actions.most_common())
        + f"); with a clause: {sum(bool(c.targets) for c in changes)}"
    ]
    in_original = {id(lk.change) for lk in links if lk.status == "amended"}
    lines.append(
        f"linked in the regulation as first published: {len(in_original)} of {len(changes)}"
        f" ({sum(lk.exact for lk in links if lk.status == 'amended')} exact clauses,"
        f" {sum(not lk.exact for lk in links if lk.status == 'amended')} an ancestor)"
    )
    comp = [lk for lk in links if lk.status != "amended"]
    statuses = Counter(lk.status for lk in comp)
    lines.append(
        f"links in compendiums: {len(comp)}: "
        + ", ".join(f"{s.replace('_', ' ')} {n}" for s, n in statuses.most_common())
    )
    dated = [lk for lk in comp if _by_date(docs[lk.doc_id], docs[lk.change.amendment])]
    judged = [lk for lk in dated if lk.by_text and lk.by_text != "unknown"]
    agree = sum(lk.by_text == lk.status for lk in judged)
    lines.append(
        f"compendiums with a date: the text alone gives the same answer for {agree} of"
        f" {len(judged)} links (unknown for {len(dated) - len(judged)})"
    )
    pending = sorted(
        {
            c.amendment
            for c in changes
            if (d := docs[c.amendment]).in_force_on and d.in_force_on > date.today()
        }
    )
    if pending:
        lines.append(f"notified, not yet in force: {', '.join(pending)}")
    return lines
