"""The test set (evals/testset.yaml): questions with their reference answer and the places in the
documents that hold it.

A place is a document, a page, a clause and a quote: a few words copied from that page. Labels
never name a chunk, so they survive re-chunking: a retrieved passage holds the evidence when it
is from the same document, covers the page, and contains the quote. Clause numbers aren't used
for that match (chunks don't all start at a clause); they're for citation accuracy (Topic 11).

Three kinds of item:
- answerable: a question, the reference answer, and one or more pieces of evidence. Each piece
  is one fact the answer needs; all of them must be retrieved. A piece may be printed in more
  than one document (the original regulation and its compendium): `also` lists the other
  places, and any one of them counts. `outdated` lists places whose text an amendment has
  replaced: never evidence, and evals count how often they're retrieved.
- hinglish: a Hinglish version of an answerable item (`of`), with its answer, evidence and
  tags.
- followup: an answerable item (`of`) asked as the next turn of a conversation: `after` names
  the items asked before it, oldest first, and the question leans on them ("and the minimum
  protein?"). It takes the answer, evidence and tags of `of`. Searched alone it often fails;
  that's what query rewriting (Topic 8) is measured on.
- unanswerable: a question the documents don't answer, and why (the reference refusal).

`check` holds the labels to the parsed documents: every quote must be on its page, and the
report shows a clause that disagrees with the structure step's, a quote printed on pages the
item doesn't list, and items waiting for a page to be parsed (scans before OCR).
"""

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import psycopg
import yaml
from bm25s.stopwords import STOPWORDS_EN_PLUS
from pydantic import BaseModel, ConfigDict, Field, model_validator

TESTSET = Path("evals/testset.yaml")

Kind = Literal["answerable", "hinglish", "followup", "unanswerable"]

# Left out when counting a question's words: they say nothing about where the answer is.
STOPWORDS = set(STOPWORDS_EN_PLUS) | {
    "what",
    "which",
    "how",
    "can",
    "do",
    "does",
    "i",
    "my",
    "much",
}

# What a question exercises, to break results down by. A typo in a tag is an error.
TAGS = {
    "table": "the answer is in a table",
    "number": "the answer is a number, a limit or a date",
    "definition": "what a term means",
    "clause-ref": "the question names a clause or section number",
    "amendment": "the answer is in an amendment, or in text an amendment changed",
    "multi": "two or more pieces of evidence",
    "scanned": "the evidence is on a scanned page (needs OCR)",
    "notice": "the evidence is in a notice, order or advisory",
    "faq": "the evidence is in an FAQ",
    "short-form": "the question uses a short form (FBO, NRV, FSMS)",
    # unanswerable items
    "off-topic": "not about food regulation at all",
    "not-in-corpus": "about food regulation, but in documents we don't have",
    "near-miss": "close to something the documents say, but they don't say this",
}

TARGETS = {"answerable": 80, "hinglish": 20, "followup": 20, "unanswerable": 20}  # spec: 120 + 20

MAX_QUOTE = 200  # characters: short enough that a chunker splitting sentences keeps it whole


class Place(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    doc: str
    page: int = Field(ge=1)
    # As the document numbers it: "5(3)(b)", "Schedule I, 11". In `also`, None means the main
    # place's (a regulation and its compendium number alike); quote likewise.
    clause: str | None = None
    quote: str | None = None


class Evidence(Place):
    quote: str = Field(min_length=8, max_length=MAX_QUOTE)  # pyright: ignore[reportIncompatibleVariableOverride]
    also: tuple[Place, ...] = ()
    # Places that print the quote in text an amendment has since replaced (an original
    # regulation's old standard). Not evidence; evals count how often they're retrieved.
    outdated: tuple[Place, ...] = ()

    def places(self) -> list[Place]:
        """Every place that holds this piece of evidence, each with its clause and quote."""
        main = Place(doc=self.doc, page=self.page, clause=self.clause, quote=self.quote)
        same = [
            p.model_copy(update={"clause": p.clause or self.clause, "quote": p.quote or self.quote})
            for p in self.also
        ]
        return [main, *same]


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    kind: Kind
    question: str = Field(min_length=8)
    answer: str | None = None  # hinglish and followup items take their `of` item's
    of: str | None = None  # hinglish: the English item's id; followup: the item it asks again
    after: tuple[str, ...] = ()  # followup: the items asked before it, oldest first
    evidence: tuple[Evidence, ...] = ()  # hinglish and followup items take their `of` item's
    tags: tuple[str, ...] = ()
    reviewed: bool = False  # a person has read the question, answer and evidence

    @model_validator(mode="after")
    def _fields_for_kind(self) -> "Item":
        if unknown := set(self.tags) - TAGS.keys():
            raise ValueError(f"unknown tags {sorted(unknown)}; known: {sorted(TAGS)}")
        if self.kind in ("hinglish", "followup"):
            if self.of is None or self.answer is not None or self.evidence:
                raise ValueError(f"a {self.kind} item has `of` and takes its answer and evidence")
        elif self.of is not None:
            raise ValueError("only hinglish and followup items have `of`")
        elif self.answer is None:
            raise ValueError(f"an {self.kind} item needs an answer")
        if (self.kind == "followup") != bool(self.after):
            raise ValueError("a followup item, and only one, has `after`")
        if self.kind == "answerable" and not self.evidence:
            raise ValueError("an answerable item needs evidence")
        if self.kind == "unanswerable" and self.evidence:
            raise ValueError("an unanswerable item has no evidence")
        return self


def load(path: Path = TESTSET) -> list[Item]:
    """The items, with each hinglish and followup item's answer and evidence filled in from its
    `of` item. Raises ValueError on a broken file: duplicate ids, `of` naming a missing or
    non-answerable item, `after` naming a missing item, an unknown tag."""
    raw = yaml.safe_load(path.read_text())
    items = [Item.model_validate(entry) for entry in raw["items"]]
    by_id: dict[str, Item] = {}
    for item in items:
        if item.id in by_id:
            raise ValueError(f"duplicate id {item.id}")
        by_id[item.id] = item
    for i, item in enumerate(items):
        if item.kind not in ("hinglish", "followup"):
            continue
        english = by_id.get(item.of or "")
        if english is None or english.kind != "answerable":
            raise ValueError(f"{item.id}: `of` must name an answerable item, not {item.of!r}")
        if missing := [a for a in item.after if a not in by_id]:
            raise ValueError(f"{item.id}: `after` names missing items {missing}")
        items[i] = item.model_copy(
            update={
                "answer": english.answer,
                "evidence": english.evidence,
                "tags": tuple(dict.fromkeys(english.tags + item.tags)),
            }
        )
    return items


def history(item: Item, items: list[Item]) -> list[str]:
    """A followup item's earlier questions, oldest first; [] for any other item."""
    by_id = {i.id: i for i in items}
    return [by_id[a].question for a in item.after]


def normalize(text: str) -> str:
    """Lowercase words and numbers, one space apart: what a quote and a passage are compared as.
    Table pipes, line breaks, punctuation and decimal points don't count ("10.8 g" is "10 8 g"
    on both sides)."""
    text = unicodedata.normalize("NFKC", text).lower()
    return " ".join(re.findall(r"[^\W_]+", text))


def holds(place: Place, doc_id: str, page_start: int, page_end: int, content: str) -> bool:
    """Whether a passage holds the evidence at this place. `content` must be normalized."""
    return (
        place.doc == doc_id
        and page_start <= place.page <= page_end
        and normalize(place.quote or "") in content
    )


@dataclass
class Problem:
    level: Literal["error", "warning", "pending"]
    item: str
    message: str


async def check(conn: psycopg.AsyncConnection, items: list[Item]) -> list[Problem]:
    """Holds every label to the parsed documents. error: a document or page that doesn't
    exist, or a quote that isn't on its page. pending: the page isn't parsed (a scan before OCR):
    the item is left out of evals until it is. warning: the clause disagrees with the structure
    step's, the quote crosses elements, or the quote is printed on a page the item doesn't list.
    """
    cur = await conn.execute("SELECT doc_id, page, status, text FROM pages")
    pages = {(d, p): (status, normalize(text)) for d, p, status, text in await cur.fetchall()}
    cur = await conn.execute("SELECT doc_id, page, clause, text FROM elements")
    elements: dict[tuple[str, int], list[tuple[str | None, str]]] = {}
    for doc_id, page, clause, text in await cur.fetchall():
        elements.setdefault((doc_id, page), []).append((clause, normalize(text)))
    docs = {d for d, _ in pages}

    problems: list[Problem] = []
    for item in items:
        if item.of is not None:
            continue  # hinglish or followup: its evidence is its `of` item's, checked there
        for evidence in item.evidence:
            places = evidence.places()
            listed = {(p.doc, p.page) for p in [*places, *evidence.outdated]}
            outdated = [
                p.model_copy(update={"quote": p.quote or evidence.quote}) for p in evidence.outdated
            ]
            for place in [*places, *outdated]:
                problems += _check_place(item.id, place, docs, pages, elements)
            quote = normalize(evidence.quote)
            elsewhere = sorted(
                key for key, (_, text) in pages.items() if quote in text and key not in listed
            )
            if elsewhere:
                shown = ", ".join(f"{d} p{p}" for d, p in elsewhere[:6])
                more = f" and {len(elsewhere) - 6} more" if len(elsewhere) > 6 else ""
                problems.append(
                    Problem("warning", item.id, f"{evidence.quote!r} is also on {shown}{more}")
                )
    return problems


def _check_place(
    item_id: str,
    place: Place,
    docs: set[str],
    pages: dict[tuple[str, int], tuple[str, str]],
    elements: dict[tuple[str, int], list[tuple[str | None, str]]],
) -> list[Problem]:
    where = f"{place.doc} p{place.page}"
    if place.doc not in docs:
        return [Problem("error", item_id, f"no document {place.doc}")]
    if (place.doc, place.page) not in pages:
        return [Problem("error", item_id, f"no page {where}")]
    status, text = pages[(place.doc, place.page)]
    quote = normalize(place.quote or "")
    if status in ("failed", "empty") or (status != "ok" and quote not in text):
        return [Problem("pending", item_id, f"{where} is {status}: parse it (OCR) first")]
    if quote not in text:
        return [Problem("error", item_id, f"{place.quote!r} isn't on {where}")]
    clauses = [c for c, t in elements.get((place.doc, place.page), []) if quote in t]
    if not clauses:
        return [Problem("warning", item_id, f"{place.quote!r} crosses elements on {where}")]
    if place.clause is not None and place.clause not in clauses:
        found = " or ".join(repr(c) for c in dict.fromkeys(clauses))
        return [Problem("warning", item_id, f"{where}: clause {place.clause!r}, structure {found}")]
    return []


def pending_items(items: list[Item], problems: list[Problem]) -> set[str]:
    """Items with a page that isn't parsed yet, their hinglish and followup versions included."""
    waiting = {p.item for p in problems if p.level == "pending"}
    return {i.id for i in items if i.id in waiting or i.of in waiting}


async def stats(conn: psycopg.AsyncConnection, items: list[Item]) -> list[str]:
    """The test set's make-up, as report lines: what the answerable items cover, and how many of
    a question's words are on its evidence page. A test set copied from the text flatters keyword
    search; real users don't know the regulations' words."""
    cur = await conn.execute("SELECT doc_id, regulation, doc_type FROM documents")
    docs = {d: (regulation, doc_type) for d, regulation, doc_type in await cur.fetchall()}
    cur = await conn.execute("SELECT doc_id, page, text FROM pages")
    words = {(d, p): set(normalize(t).split()) for d, p, t in await cur.fetchall()}
    answerable = [i for i in items if i.kind == "answerable"]
    regulations = Counter(docs.get(i.evidence[0].doc, ("?",))[0] for i in answerable)
    types = Counter(docs.get(e.doc, ("", "?"))[1] for i in answerable for e in i.evidence)
    tags = Counter(t for i in items for t in i.tags)
    lines = [
        "answerable, by regulation: " + _counts(regulations),
        "evidence, by document type: " + _counts(types),
        "tags: " + _counts(tags),
    ]
    shares: dict[str, list[float]] = {}
    for item in items:
        asked = [w for w in normalize(item.question).split() if w not in STOPWORDS]
        on_page = set().union(*(words.get((e.doc, e.page), set()) for e in item.evidence))
        if asked and item.evidence:
            shares.setdefault(item.kind, []).append(sum(w in on_page for w in asked) / len(asked))
    if shares:
        lines.append(
            "question words on the evidence page: "
            + ", ".join(f"{k} {sum(v) / len(v):.0%}" for k, v in shares.items())
        )
    return lines


def _counts(counter: Counter[str]) -> str:
    return ", ".join(f"{key} {n}" for key, n in counter.most_common())
