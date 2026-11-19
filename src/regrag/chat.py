"""Conversations, turns and feedback (Topic 13): what the chat API stores, the answer as the
page shows it, and the review list of poor answers that become test set items (spec F7).

Poor answers reach the test set by hand: `regrag feedback --drafts` writes each thumbs-down
turn as a test set item with the question filled in and TODO for the correct answer and its
evidence. A person writes those against the PDFs and moves the item into evals/testset.yaml;
`regrag testset` then checks its quotes like any other item's.
"""

import dataclasses
import hashlib
import uuid
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import psycopg
import yaml
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from regrag import answer

MAX_MESSAGE = 1000  # characters in a question
MAX_COMMENT = 2000  # characters in a feedback comment (the table checks it too)
HISTORY = 10  # earlier questions loaded for a turn; the rewriter reads the last 3
FAILED = "Sorry, something went wrong while answering. Please try again."
Rating = Literal["up", "down"]
RATINGS: dict[str, int] = {"up": 1, "down": -1}


def gateway_user(conversation_id: uuid.UUID) -> str:
    """The gateway's user id for a conversation: a hash, so the gateway's logs and traces never
    hold the id that opens the conversation."""
    return "web-" + hashlib.sha256(conversation_id.bytes).hexdigest()[:16]


def view(a: answer.Answer) -> dict[str, Any]:
    """The answer as the page shows it: answer.render() as data. A failure's error stays in
    the stored record (it can name internals); the page gets an apology."""
    answered = a.status == "answered"
    shown = a.cited() if answered else a.sources[: answer.CLOSEST]
    amendments = None
    if answered and a.amendments is not None:
        amendments = [
            {"line": n.line(), "text": n.text or None, "link": n.link or None} for n in a.amendments
        ]
    return {
        "question": a.question,
        "query": a.query if a.query != a.question else None,
        "status": a.status,
        "text": None if answered else answer.REFUSAL if a.status == "refused" else FAILED,
        "sentences": [{"text": s.text, "sources": s.sources} for s in a.sentences]
        if answered
        else [],
        "sources": [
            {
                "n": s.n,
                "cite": s.cite(),
                # a heading is a path ("Chapter 2 > Cereals > Malted foods"): its last part
                "heading": s.heading.split(" > ")[-1] if s.heading else None,
                "link": s.link or None,
            }
            for s in shown
        ],
        "confidence": a.confidence,
        "reasons": a.reasons,
        "amendments": amendments,
        "no_amendments": answer.NO_AMENDMENTS if amendments == [] else None,
        "note": answer.NOTE + (f" {answer.EXPERT}" if a.confidence == "Low" else ""),
    }


async def start(conn: psycopg.AsyncConnection) -> uuid.UUID:
    conversation_id = uuid.uuid4()
    await conn.execute("INSERT INTO conversations (id) VALUES (%s)", (conversation_id,))
    return conversation_id


async def exists(conn: psycopg.AsyncConnection, conversation_id: uuid.UUID) -> bool:
    cur = await conn.execute("SELECT 1 FROM conversations WHERE id = %s", (conversation_id,))
    return await cur.fetchone() is not None


async def history(conn: psycopg.AsyncConnection, conversation_id: uuid.UUID) -> list[str]:
    """The conversation's last HISTORY questions as the user typed them, oldest first."""
    cur = await conn.execute(
        "SELECT question FROM (SELECT id, question FROM turns WHERE conversation_id = %s"
        " ORDER BY id DESC LIMIT %s) t ORDER BY id",
        (conversation_id, HISTORY),
    )
    return [q for (q,) in await cur.fetchall()]


async def save_turn(
    conn: psycopg.AsyncConnection,
    conversation_id: uuid.UUID,
    a: answer.Answer,
    shown: dict[str, Any],
    *,
    index_name: str,
    reranker: str | None,
    seconds: float,
) -> int:
    record = dataclasses.asdict(a) | {"shown": shown}
    cur = await conn.execute(
        "INSERT INTO turns (conversation_id, question, query, status, confidence, answer,"
        " index_name, reranker, prompt_version, seconds)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (
            conversation_id,
            a.question,
            a.query,
            a.status,
            a.confidence,
            Jsonb(record),
            index_name,
            reranker,
            a.prompt_version,
            seconds,
        ),
    )
    row = await cur.fetchone()
    assert row is not None
    return row[0]


async def turns(conn: psycopg.AsyncConnection, conversation_id: uuid.UUID) -> list[dict[str, Any]]:
    """The conversation's turns as the page showed them, with their feedback, oldest first."""
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        "SELECT t.id, t.answer->'shown' AS shown, f.rating, f.comment FROM turns t"
        " LEFT JOIN feedback f ON f.turn_id = t.id WHERE t.conversation_id = %s ORDER BY t.id",
        (conversation_id,),
    )
    return [
        {
            "turn_id": r["id"],
            "answer": r["shown"],
            "rating": {1: "up", -1: "down"}.get(r["rating"]),
            "comment": r["comment"],
        }
        for r in await cur.fetchall()
    ]


async def rate(
    conn: psycopg.AsyncConnection,
    conversation_id: uuid.UUID,
    turn_id: int,
    rating: Rating,
    comment: str | None,
) -> bool:
    """Stores the feedback, replacing any earlier one. False when the turn isn't in the
    conversation: turn ids count up, so a guessed one must not reach another user's turn."""
    cur = await conn.execute(
        "INSERT INTO feedback (turn_id, rating, comment)"
        " SELECT id, %s, %s FROM turns WHERE id = %s AND conversation_id = %s"
        " ON CONFLICT (turn_id) DO UPDATE SET rating = excluded.rating,"
        " comment = excluded.comment, updated_at = now()",
        (RATINGS[rating], comment or None, turn_id, conversation_id),
    )
    return cur.rowcount == 1


@dataclasses.dataclass(frozen=True, slots=True)
class Review:
    """A turn with feedback, for the review list."""

    turn_id: int
    at: datetime
    rating: Rating
    comment: str | None
    question: str
    query: str
    status: str
    confidence: str | None
    shown: dict[str, Any]
    drafted: bool


async def reviews(conn: psycopg.AsyncConnection, *, everything: bool = False) -> list[Review]:
    """Thumbs-down turns, newest first; EVERYTHING: all turns with feedback."""
    cur = await conn.execute(
        "SELECT t.id, f.updated_at, f.rating, f.comment, t.question, t.query, t.status,"
        " t.confidence, t.answer->'shown', f.drafted_at IS NOT NULL"
        " FROM feedback f JOIN turns t ON t.id = f.turn_id"
        " WHERE %s OR f.rating = -1 ORDER BY f.updated_at DESC",
        (everything,),
    )
    return [
        Review(i, at, "up" if r == 1 else "down", c, q, qu, s, conf, shown, d)
        for (i, at, r, c, q, qu, s, conf, shown, d) in await cur.fetchall()
    ]


def draft(review: Review) -> str:
    """REVIEW as a test set item, with comments saying what was asked and shown: the question
    is the rewrite (a follow-up's question doesn't stand alone), and the answer and evidence
    are TODO for a person to write against the PDFs."""

    def one_line(text: str) -> str:
        return " ".join(text.split())

    shown = review.shown
    notes = [f"turn {review.turn_id}, {review.at:%Y-%m-%d}: thumbs {review.rating}"]
    if review.comment:
        notes.append(f"comment: {one_line(review.comment)}")
    if review.query != review.question:
        notes.append(f"asked as: {one_line(review.question)}")
    notes.append(
        f"shown: {review.status}" + (f" ({review.confidence})" if review.confidence else "")
    )
    notes += [f"  {one_line(s['text'])} {s['sources']}" for s in shown.get("sentences", [])]
    if shown.get("text"):
        notes.append(f"  {shown['text']}")
    notes += [f"  [{s['n']}] {s['cite']}" for s in shown.get("sources", [])]
    item = {
        "id": f"fb-{review.turn_id}",
        "kind": "answerable",
        "question": one_line(review.query),
        "answer": "TODO the correct answer (or kind: unanswerable, and why)",
        "evidence": [{"doc": "TODO", "page": 1, "quote": "TODO a few words copied from the page"}],
        "reviewed": False,
    }
    body = yaml.safe_dump([item], allow_unicode=True, sort_keys=False, width=100)
    return "".join(f"# {n}\n" for n in notes) + body


def append_drafts(path: Path, reviews: Sequence[Review]) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write("".join("\n" + draft(r) for r in reviews))


async def mark_drafted(conn: psycopg.AsyncConnection, turn_ids: list[int]) -> None:
    await conn.execute(
        "UPDATE feedback SET drafted_at = now() WHERE turn_id = ANY(%s)", (turn_ids,)
    )
