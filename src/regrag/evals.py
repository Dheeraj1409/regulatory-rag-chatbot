"""Retrieval evals: every test question goes through a retriever, and the labels say where its
evidence landed. No judge model: a passage holds a piece of evidence when it's from the right
document, covers the page and contains the quote (testset.holds).

Metrics, over the answerable and Hinglish items (unanswerable ones have no evidence to find):
- recall@k: the share of questions with every piece of evidence in the top k passages. The
  spec's target is recall@8 >= 90%.
- evidence recall@8: the share of pieces found, so a two-piece question that finds one counts.
- recall@2400 words: recall@k with k set by length, not count: the top passages that fit in
  2,400 words (8 small chunks, ~3,000 tokens of an answer prompt). recall@k favours long
  passages: 8 pages hold 2,700 words, 8 small chunks 1,500. Chunk sizes compare on this one.
- words in top 8: what 8 passages would cost an answer prompt.
- MRR: 1 / the rank at which a question's last piece is found (0 if not in the top 20).
- precision@3, labels only: the share of the top 3 that hold evidence. A lower bound: a
  passage that's relevant but isn't a labelled place counts as wrong, and a question with one
  labelled place can't score above 1/3. The spec's precision target needs relevance judgements
  of unlabelled passages (Topic 9, with reranking).
- outdated in top 8: questions whose top 8 hold text an amendment replaced (Topic 12's input).
- milliseconds per search, p50 and p95.

A run is saved as evals/runs/NAME.json (settings, test set hash, git commit, every question's
ranks and top passages), and `regrag compare` prints runs side by side: the README's experiment
tables.
"""

import hashlib
import json
import math
import statistics
import subprocess
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import bm25s
import psycopg
from bm25s.stopwords import STOPWORDS_EN

from regrag import chunk, testset
from regrag.chunk import Chunker, count_words
from regrag.testset import Item, normalize

RUNS = Path("evals/runs")
KS = (1, 3, 5, 8, 12, 20)
MRR_DEPTH = 20
BUDGET = 2400  # words of passages: 8 small chunks
DEPTH = 60  # passages fetched per question: enough small chunks to fill the budget
SHOWN = 8  # passages kept per question in a saved run


@dataclass(frozen=True, slots=True)
class Passage:
    doc_id: str
    page_start: int
    page_end: int
    content: str
    score: float
    clause: str | None = None
    chunk_id: int | None = None  # a stored chunk's id: hybrid search fuses on it
    heading: str | None = None  # a stored chunk's section heading, for citations
    # Put in by amend.Amending: the chunk id of the passage whose text this amendment replaced.
    newer_of: int | None = None


class Retriever(Protocol):
    name: str
    config: dict[str, Any]  # what it was built with, saved in the run

    async def search(self, question: str, k: int) -> list[Passage]: ...


@runtime_checkable
class Conversational(Retriever, Protocol):
    """A retriever that also takes the conversation so far (rewrite.Rewriting). `run` gives it
    each item's earlier questions, and records the queries it searched."""

    async def search_turn(
        self, question: str, history: Sequence[str], k: int
    ) -> tuple[list[Passage], list[str]]: ...


class BM25:
    """BM25 over passages, on lowercase words (the quote normaliser's), with bm25s's English
    stopwords and no stemming. A yardstick: a tokenizer that keeps clause numbers whole, vectors
    and hybrid search are Topic 7. TEXTS are what's searched: a passage's content, or its
    content with its document's title and its heading in front."""

    def __init__(
        self, name: str, config: dict[str, Any], passages: Sequence[Passage], texts: list[str]
    ):
        self.name, self.config, self.passages = name, config, passages
        self.bm25 = bm25s.BM25()
        self.bm25.index([_words(t) for t in texts], show_progress=False)

    async def search(self, question: str, k: int) -> list[Passage]:
        words = _words(question)
        if not words:
            return []
        k = min(k, len(self.passages))
        found, scores = self.bm25.retrieve([words], k=k, show_progress=False)
        return [
            replace(self.passages[int(i)], score=float(score))
            for i, score in zip(found[0], scores[0], strict=True)
            if score > 0
        ]


async def page_bm25(conn: psycopg.AsyncConnection) -> BM25:
    """The baseline from Topic 5: each parsed page is one passage."""
    cur = await conn.execute(
        "SELECT doc_id, page, text FROM pages WHERE text <> '' ORDER BY doc_id, page"
    )
    rows = await cur.fetchall()
    passages = [Passage(d, p, p, text, 0.0) for d, p, text in rows]
    config = {"passages": "pages", "search": "bm25", "stemming": False}
    return BM25("pages-bm25", config, passages, [p.content for p in passages])


async def chunk_bm25(conn: psycopg.AsyncConnection, chunker: Chunker, context: bool = True) -> BM25:
    """Chunks, searched with their document's title and their heading in front (CONTEXT): a
    table row of Schedule I doesn't say "claims", its heading does."""
    chunks = chunk.chunk_all(chunker, await chunk.load_elements(conn))
    cur = await conn.execute("SELECT doc_id, title FROM documents")
    titles = dict(await cur.fetchall())
    passages = [
        Passage(c.doc_id, c.page_start, c.page_end, c.content, 0.0, c.clause) for c in chunks
    ]
    texts = [
        "\n".join(filter(None, [titles[c.doc_id], c.heading, c.content])) if context else c.content
        for c in chunks
    ]
    config = {
        "passages": chunker.config(),
        "context": "title+heading" if context else None,
        "search": "bm25",
        "stemming": False,
    }
    name = f"{chunker.name}-bm25" + ("" if context else "-bare")
    return BM25(name, config, passages, texts)


def held(passages: Sequence[Passage], items: list[Item]) -> tuple[int, int, list[str]]:
    """Whether each question's evidence is whole inside some passage, searched or not: the most
    any search over these passages can find. (questions held, questions, ids of the others)."""
    by_doc: dict[str, list[tuple[Passage, str]]] = {}
    for p in passages:
        by_doc.setdefault(p.doc_id, []).append((p, normalize(p.content)))
    missed = []
    scored = [i for i in items if i.kind == "answerable"]
    for item in scored:
        for evidence in item.evidence:
            if not any(
                testset.holds(place, p.doc_id, p.page_start, p.page_end, text)
                for place in evidence.places()
                for p, text in by_doc.get(place.doc, [])
            ):
                missed.append(item.id)
                break
    return len(scored) - len(missed), len(scored), missed


def _words(text: str) -> list[str]:
    return [w for w in normalize(text).split() if w not in STOPWORDS_EN]


@dataclass
class Result:
    """One question's outcome."""

    id: str
    kind: str
    tags: list[str]
    regulation: str
    found: list[int | None]  # per piece of evidence: the rank of the first passage holding it
    rank: int | None  # all pieces found by this rank; None if not within DEPTH
    outdated: int | None  # the rank of the first passage holding outdated text
    has_outdated: bool
    relevant_top3: int  # passages in the top 3 that hold evidence
    fits: int  # passages, from the top, that fit in BUDGET words
    words_top8: int
    seconds: float
    top: list[dict[str, Any]] = field(default_factory=list)
    queries: list[str] = field(default_factory=list)  # what was searched, if not the question


async def run(
    retriever: Retriever, items: list[Item], regulations: dict[str, str]
) -> tuple[list[Result], list[Result]]:
    """(scored, unanswerable): every question searched once, in test-set order."""
    scored: list[Result] = []
    unanswerable: list[Result] = []
    for item in items:
        start = time.perf_counter()
        queries: list[str] = []
        if isinstance(retriever, Conversational):
            history = testset.history(item, items)
            passages, queries = await retriever.search_turn(item.question, history, DEPTH)
        else:
            passages = await retriever.search(item.question, DEPTH)
        seconds = time.perf_counter() - start
        result = score(item, passages, seconds, regulations)
        if queries != [item.question]:
            result.queries = queries
        (unanswerable if item.kind == "unanswerable" else scored).append(result)
    return scored, unanswerable


def score(
    item: Item, passages: list[Passage], seconds: float, regulations: dict[str, str]
) -> Result:
    contents = [normalize(p.content) for p in passages]
    pieces = [e.places() for e in item.evidence]
    outdated = [
        o.model_copy(update={"quote": o.quote or e.quote})
        for e in item.evidence
        for o in e.outdated
    ]

    def first(places: list[testset.Place]) -> int | None:
        for rank, (p, content) in enumerate(zip(passages, contents, strict=True), 1):
            if any(testset.holds(pl, p.doc_id, p.page_start, p.page_end, content) for pl in places):
                return rank
        return None

    found = [first(places) for places in pieces]
    holding = [
        [
            i
            for i, places in enumerate(pieces)
            if any(testset.holds(pl, p.doc_id, p.page_start, p.page_end, c) for pl in places)
        ]
        for p, c in zip(passages, contents, strict=True)
    ]
    words = [count_words(p.content) for p in passages]
    fits, total = 0, 0
    for n in words:
        total += n
        if total > BUDGET:
            break
        fits += 1
    first_doc = item.evidence[0].doc if item.evidence else ""
    return Result(
        id=item.id,
        kind=item.kind,
        tags=list(item.tags),
        regulation=regulations.get(first_doc, ""),
        found=found,
        rank=max(found) if found and None not in found else None,  # pyright: ignore[reportArgumentType]
        outdated=first(outdated) if outdated else None,
        has_outdated=bool(outdated),
        relevant_top3=sum(bool(h) for h in holding[:3]),
        fits=fits,
        words_top8=sum(words[:8]),
        seconds=seconds,
        top=[
            {
                "doc": p.doc_id,
                "pages": [p.page_start, p.page_end],
                "clause": p.clause,
                "score": round(p.score, 4),
                "holds": h,
            }
            for p, h in zip(passages[:SHOWN], holding[:SHOWN], strict=True)
        ],
    )


def metrics(results: list[Result]) -> dict[str, float]:
    if not results:
        return {}
    n = len(results)
    out = {f"recall@{k}": sum(r.rank is not None and r.rank <= k for r in results) / n for k in KS}
    in_budget = sum(r.rank is not None and r.rank <= r.fits for r in results)
    out[f"recall@{BUDGET} words"] = in_budget / n
    pieces = [f for r in results for f in r.found]
    out["evidence recall@8"] = sum(f is not None and f <= 8 for f in pieces) / len(pieces)
    out["mrr"] = sum(1 / r.rank for r in results if r.rank and r.rank <= MRR_DEPTH) / n
    out["words in top 8"] = sum(r.words_top8 for r in results) / n
    out["precision@3"] = sum(r.relevant_top3 for r in results) / (3 * n)
    with_outdated = [r for r in results if r.has_outdated]
    if with_outdated:
        out["outdated in top 8"] = sum(
            r.outdated is not None and r.outdated <= 8 for r in with_outdated
        ) / len(with_outdated)
        # the harmful case: the old text is there and the current text isn't (Topic 12)
        out["outdated in top 8, current not"] = sum(
            r.outdated is not None and r.outdated <= 8 and not (r.rank and r.rank <= 8)
            for r in with_outdated
        ) / len(with_outdated)
    return out


def groups(results: list[Result], items: list[Item]) -> dict[str, list[Result]]:
    """Slices to compare: by kind, by tag, by regulation, and the originals of the Hinglish
    and follow-up questions (the same questions asked plainly, so the gap is the language, or
    the missing context, alone)."""
    out: dict[str, list[Result]] = {}
    for r in results:
        out.setdefault(f"kind: {r.kind}", []).append(r)
        for tag in r.tags:
            out.setdefault(f"tag: {tag}", []).append(r)
        out.setdefault(f"regulation: {r.regulation}", []).append(r)
    for kind, label in (("hinglish", "Hinglish ones'"), ("followup", "follow-ups'")):
        originals = {i.of for i in items if i.kind == kind}
        if paired := [r for r in results if r.id in originals]:
            out[f"kind: answerable, {label} originals"] = paired
    return dict(sorted(out.items()))


def save(
    name: str,
    retriever: Retriever,
    scored: list[Result],
    unanswerable: list[Result],
    pending: list[str],
    items: list[Item],
) -> Path:
    seconds = [r.seconds for r in [*scored, *unanswerable]]
    tops = {
        kind: [r.top[0]["score"] for r in rs if r.top]
        for kind, rs in (("answerable", scored), ("unanswerable", unanswerable))
    }
    body = {
        "name": name,
        "retriever": retriever.name,
        "config": retriever.config,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": _commit(),
        "testset_sha256": hashlib.sha256(testset.TESTSET.read_bytes()).hexdigest(),
        "scored": len(scored),
        "pending": pending,
        "metrics": metrics(scored),
        "groups": {g: {"n": len(rs), **metrics(rs)} for g, rs in groups(scored, items).items()},
        "seconds": {"p50": _quantile(seconds, 0.5), "p95": _quantile(seconds, 0.95)},
        # For the refusal threshold later: top scores of answerable vs unanswerable questions.
        "top_score_median": {k: statistics.median(v) if v else None for k, v in tops.items()},
        "items": [asdict(r) for r in [*scored, *unanswerable]],
    }
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{name}.json"
    path.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n")
    return path


def load_run(name: str) -> dict[str, Any]:
    path = Path(name) if name.endswith(".json") else RUNS / f"{name}.json"
    return json.loads(path.read_text())


def compare(runs: list[dict[str, Any]], *, group_metric: str = "recall@8") -> str:
    """Markdown: the headline metrics, then one metric per group, a column per run."""
    names = [r["name"] for r in runs]
    lines = ["| | " + " | ".join(names) + " |", "|---|" + "---|" * len(runs)]
    keys = list(dict.fromkeys(k for r in runs for k in r["metrics"]))
    for key in keys:
        cells = [_fmt(key, r["metrics"].get(key)) for r in runs]
        lines.append(f"| {key} | " + " | ".join(cells) + " |")
    lines.append(
        "| ms per search, p50 / p95 | "
        + " | ".join(
            f"{r['seconds']['p50'] * 1000:.1f} / {r['seconds']['p95'] * 1000:.1f}" for r in runs
        )
        + " |"
    )
    lines += ["", f"| {group_metric} by group (n) | " + " | ".join(names) + " |"]
    lines.append("|---|" + "---|" * len(runs))
    for g in dict.fromkeys(g for r in runs for g in r["groups"]):
        n = next(r["groups"][g]["n"] for r in runs if g in r["groups"])
        cells = [_fmt(group_metric, r["groups"].get(g, {}).get(group_metric)) for r in runs]
        lines.append(f"| {g} ({n}) | " + " | ".join(cells) + " |")
    if len(runs) > 1:
        lines += ["", f"| vs {names[0]}: questions gained / lost | " + " | ".join(names[1:]) + " |"]
        lines.append("|---|" + "---|" * (len(runs) - 1))
        for label, k in (("recall@8", 8), (f"recall@{BUDGET} words", None)):
            cells = []
            for run in runs[1:]:
                gained, lost = paired(runs[0], run, k)
                p = sign_test(gained, lost)
                cells.append(
                    f"+{gained} / -{lost} (p = {p:.3f})"
                    if p < 0.01
                    else f"+{gained} / -{lost} (p = {p:.2f})"
                )
            lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def paired(base: dict[str, Any], run: dict[str, Any], k: int | None) -> tuple[int, int]:
    """Questions found within k (None: within the word budget) by RUN and not by BASE, and the
    other way round. With ~100 questions a point is a question, so the totals hide whether a
    change helped or just moved questions around."""

    def hits(r: dict[str, Any]) -> dict[str, bool]:
        return {
            i["id"]: i["rank"] is not None and i["rank"] <= (k or i.get("fits", 0))
            for i in r.get("items", [])
            if i["kind"] != "unanswerable"
        }

    a, b = hits(base), hits(run)
    both = a.keys() & b.keys()
    return sum(b[i] and not a[i] for i in both), sum(a[i] and not b[i] for i in both)


def sign_test(gained: int, lost: int) -> float:
    """Two-sided exact sign test: the chance of a split at least this uneven if the change made
    no difference and each changed question went either way at 50/50."""
    n = gained + lost
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(gained, lost) + 1)) / 2**n
    return min(1.0, 2 * tail)


def _fmt(key: str, value: float | None) -> str:
    """Shares as percentages; MRR as a number; word counts whole."""
    if value is None:
        return "-"
    if key == "mrr":
        return f"{value:.2f}"
    return f"{value:,.0f}" if key.startswith("words") else f"{value:.0%}"


def _quantile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]


def _commit() -> str | None:
    """The git commit the run used, with "+dirty" if the working tree had changes."""
    try:
        head = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    return head + ("+dirty" if dirty else "")
