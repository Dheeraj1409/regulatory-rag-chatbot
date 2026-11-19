"""Search indexes: the corpus chunked one way and embedded with one model, stored in Postgres
(search_indexes + chunks), and the three ways to search one.

- keyword: BM25 (evals.BM25) over the index's chunks, built in memory from Postgres when the
  index loads. One BM25 per index: a shared one would mix the word statistics of different
  chunkings.
- vector: the question embedded with the index's model, the nearest chunks by cosine distance.
  Exact search: a few thousand rows per index take milliseconds, no HNSW needed yet.
- hybrid: both, fused by reciprocal rank (RRF): each list gives a chunk 1 / (RRF_K + rank), the
  sums decide. Ranks, not scores: BM25 scores and cosine similarities aren't on one scale, and
  RRF has nothing to tune on a 100-question test set.

What's embedded and keyword-searched is the chunk with its document's title and its heading in
front (Topic 6's context); what's stored as content and cited is the chunk alone.
"""

import asyncio
import hashlib
import json
import time
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import psycopg
from openai import AsyncOpenAI
from pgvector import Vector

from regrag import chunk, gateway
from regrag.chunk import Chunker
from regrag.evals import BM25, DEPTH, Passage

Search = Literal["bm25", "vector", "hybrid"]
RRF_K = 60  # the usual constant: rank 1 scores 1/61, rank 60 scores 1/120


@dataclass(frozen=True, slots=True)
class Info:
    index_id: int
    name: str
    chunker: dict[str, Any]
    embed_model: str
    prefix: bool
    status: str
    active: bool
    chunks: int
    input_sha256: str | None
    created_at: Any  # datetime


def search_text(title: str, heading: str | None, content: str) -> str:
    return "\n".join(filter(None, [title, heading, content]))


def default_name(chunker: Chunker, model: str, prefix: bool) -> str:
    return f"{chunker.name}-{model.split('-')[0]}" + ("" if prefix else "-noprefix")


async def inputs(conn: psycopg.AsyncConnection, chunker: Chunker) -> tuple[list[Any], list[str]]:
    """Every document's chunks, and the text searched for each (title + heading + content)."""
    chunks = chunk.chunk_all(chunker, await chunk.load_elements(conn))
    cur = await conn.execute("SELECT doc_id, title FROM documents")
    titles = dict(await cur.fetchall())
    return chunks, [search_text(titles[c.doc_id], c.heading, c.content) for c in chunks]


def fingerprint(
    chunker: Chunker, model: str, prefix: bool, chunks: Sequence[Any], texts: Sequence[str]
) -> str:
    """The same documents, chunker and model give the same hash: the index would be the same."""
    h = hashlib.sha256(json.dumps([chunker.config(), model, prefix]).encode())
    for c, text in zip(chunks, texts, strict=True):
        h.update(json.dumps([c.doc_id, c.seq, c.page_start, c.page_end, c.clause, text]).encode())
    return h.hexdigest()


async def build(
    conn: psycopg.AsyncConnection,
    client: AsyncOpenAI,
    *,
    name: str,
    chunker: Chunker,
    model: str,
    prefix: bool = True,
) -> Info:
    """Chunks every document, embeds the chunks through the gateway, stores them. A same-named
    index is replaced, unless it's the active one. The new index is never made active here:
    that's `activate`, after its eval run."""
    old = await get(conn, name)
    if old and old.active:
        raise ValueError(f"{name} is the active index: activate another one first")
    chunks, texts = await inputs(conn, chunker)
    digest = fingerprint(chunker, model, prefix, chunks, texts)
    async with conn.transaction():
        await conn.execute("DELETE FROM search_indexes WHERE name = %s", (name,))
        cur = await conn.execute(
            "INSERT INTO search_indexes (name, chunker, embed_model, dims, embed_prefix,"
            " input_sha256) VALUES (%s, %s, %s, %s, %s, %s) RETURNING index_id",
            (
                name,
                psycopg.types.json.Jsonb(chunker.config()),
                model,
                gateway.EMBEDDERS[model].dims,
                prefix,
                digest,
            ),
        )
        [index_id] = await cur.fetchone()  # pyright: ignore[reportGeneralTypeIssues]
    try:
        vectors = await gateway.embed_documents(
            client, texts, model=model, user_id="ingest", prefix=prefix
        )
        async with conn.transaction(), conn.cursor() as cur:
            await cur.executemany(
                "INSERT INTO chunks (index_id, doc_id, seq, page_start, page_end, clause,"
                " heading, content, embedding) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                [
                    (
                        index_id,
                        c.doc_id,
                        c.seq,
                        c.page_start,
                        c.page_end,
                        c.clause,
                        c.heading,
                        c.content,
                        Vector(v),
                    )
                    for c, v in zip(chunks, vectors, strict=True)
                ],
            )
            await cur.execute(
                "UPDATE search_indexes SET status = 'ready' WHERE index_id = %s", (index_id,)
            )
    except BaseException:
        await conn.execute(
            "UPDATE search_indexes SET status = 'failed' WHERE index_id = %s", (index_id,)
        )
        raise
    info = await get(conn, name)
    assert info is not None
    return info


async def list_all(conn: psycopg.AsyncConnection) -> list[Info]:
    cur = await conn.execute(
        "SELECT i.index_id, name, chunker, embed_model, embed_prefix, status, active,"
        " (SELECT count(*) FROM chunks c WHERE c.index_id = i.index_id), input_sha256, created_at"
        " FROM search_indexes i ORDER BY name"
    )
    return [Info(*row) for row in await cur.fetchall()]


async def get(conn: psycopg.AsyncConnection, name: str) -> Info | None:
    return next((i for i in await list_all(conn) if i.name == name), None)


async def drop(conn: psycopg.AsyncConnection, name: str) -> None:
    """Deletes an index and its chunks (never the active one)."""
    cur = await conn.execute(
        "DELETE FROM search_indexes WHERE name = %s AND NOT active RETURNING 1", (name,)
    )
    if await cur.fetchone() is None:
        raise ValueError(f"no inactive index named {name}")


async def activate(conn: psycopg.AsyncConnection, name: str) -> None:
    """The index the API answers from. One transaction: readers never see zero or two active.
    Two statements: the one-active unique index is checked row by row, so a single UPDATE
    could switch the new one on before the old one off."""
    async with conn.transaction():
        cur = await conn.execute(
            "SELECT 1 FROM search_indexes WHERE name = %s AND status = 'ready'", (name,)
        )
        if await cur.fetchone() is None:
            raise ValueError(f"no ready index named {name}")
        await conn.execute("UPDATE search_indexes SET active = false WHERE active")
        await conn.execute("UPDATE search_indexes SET active = true WHERE name = %s", (name,))


class Searcher:
    """One index, loaded: its chunks in memory (for BM25 and to turn vector hits into
    passages), its vectors searched in Postgres. A Retriever (evals.Retriever) for one way of
    searching: SEARCH."""

    def __init__(
        self,
        conn: psycopg.AsyncConnection,
        client: AsyncOpenAI,
        info: Info,
        passages: list[Passage],
        texts: list[str],
        search: Search,
    ):
        self.conn, self.client, self.info, self.mode = conn, client, info, search
        self.by_id = {p.chunk_id: p for p in passages}
        # what each chunk was searched as; rerankers read it too
        self.texts = {p.chunk_id: t for p, t in zip(passages, texts, strict=True)}
        self.bm25 = BM25("bm25", {}, passages, texts)
        self.name = f"{info.name}-{search}"
        self.config = {
            "index": info.name,
            "passages": info.chunker,
            "context": "title+heading",
            "search": search,
            "embed_model": info.embed_model if search != "bm25" else None,
            "prefix": info.prefix if search != "bm25" else None,
            **({"fusion": "rrf", "rrf_k": RRF_K, "depth": DEPTH} if search == "hybrid" else {}),
        }
        self.timings: dict[str, list[float]] = {"embed": [], "vector": []}

    async def search(self, question: str, k: int) -> list[Passage]:
        if self.mode == "bm25":
            return await self.bm25.search(question, k)
        if self.mode == "vector":
            return await self.vector(question, k)
        keyword, vector = await asyncio.gather(
            self.bm25.search(question, DEPTH), self.vector(question, DEPTH)
        )
        return fuse([keyword, vector])[:k]

    async def vector(self, question: str, k: int) -> list[Passage]:
        start = time.perf_counter()
        embedding = await gateway.embed_query(
            self.client,
            question,
            model=self.info.embed_model,
            user_id="eval",
            prefix=self.info.prefix,
        )
        middle = time.perf_counter()
        cur = await self.conn.execute(
            "SELECT chunk_id, 1 - (embedding <=> %s) FROM chunks WHERE index_id = %s"
            " ORDER BY embedding <=> %s LIMIT %s",
            (Vector(embedding), self.info.index_id, Vector(embedding), k),
        )
        rows = await cur.fetchall()
        self.timings["embed"].append(middle - start)
        self.timings["vector"].append(time.perf_counter() - middle)
        return [replace(self.by_id[i], score=float(s)) for i, s in rows]


async def load(
    conn: psycopg.AsyncConnection, client: AsyncOpenAI, name: str, search: Search
) -> Searcher:
    info = await get(conn, name)
    if info is None or info.status != "ready":
        raise ValueError(f"no ready index named {name}: `regrag index list`")
    cur = await conn.execute(
        "SELECT c.chunk_id, c.doc_id, c.page_start, c.page_end, c.clause, c.heading, c.content,"
        " d.title FROM chunks c JOIN documents d USING (doc_id)"
        " WHERE c.index_id = %s ORDER BY c.doc_id, c.seq",
        (info.index_id,),
    )
    rows = await cur.fetchall()
    passages = [
        Passage(d, ps, pe, content, 0.0, clause, cid, heading)
        for cid, d, ps, pe, clause, heading, content, _ in rows
    ]
    texts = [search_text(title, heading, content) for *_, heading, content, title in rows]
    return Searcher(conn, client, info, passages, texts, search)


def fuse(lists: Sequence[Sequence[Passage]]) -> list[Passage]:
    """Reciprocal rank fusion: a passage's score is the sum over the lists of 1 / (RRF_K +
    its rank there). A passage near the top of both beats one at the top of only one."""
    scores: dict[int | None, float] = {}
    first: dict[int | None, Passage] = {}
    for passages in lists:
        for rank, p in enumerate(passages, 1):
            scores[p.chunk_id] = scores.get(p.chunk_id, 0.0) + 1 / (RRF_K + rank)
            first.setdefault(p.chunk_id, p)
    ranked = sorted(scores, key=lambda i: -scores[i])
    return [replace(first[i], score=scores[i]) for i in ranked]
