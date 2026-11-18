"""Search indexes: fusion, and loading, searching and activating against a real Postgres (the
`url` fixture) with a fake gateway. The Postgres tests skip when it isn't running."""

import json
from collections.abc import AsyncIterator

import httpx2 as httpx
import psycopg
import pytest
from openai import AsyncOpenAI
from pgvector import Vector

from regrag import db, index
from regrag.evals import Passage

pytestmark = pytest.mark.anyio

DIMS = 768
TOPICS = ["salt", "sugar", "colour"]  # chunk n is about TOPICS[n], its vector is one-hot n
CHUNKS = ["Salt in namkeen shall not exceed 2 g.", "Sugar in biscuits.", "Colour additives."]


def _onehot(n: int) -> list[float]:
    return [1.0 if i == n else 0.0 for i in range(DIMS)]


def _passage(chunk_id: int) -> Passage:
    return Passage("doc", 1, 1, f"p{chunk_id}", 0.0, chunk_id=chunk_id)


def test_fuse_puts_a_passage_found_twice_above_one_found_first_once() -> None:
    keyword = [_passage(1), _passage(2)]
    vector = [_passage(3), _passage(2)]
    fused = index.fuse([keyword, vector])
    assert [p.chunk_id for p in fused] == [2, 1, 3]
    assert fused[0].score == pytest.approx(2 / (index.RRF_K + 2))


@pytest.fixture
async def conn(url: str) -> AsyncIterator[psycopg.AsyncConnection]:
    await db.migrate(url)
    conn = await db.connect(url)
    async with conn:
        await conn.execute(
            "INSERT INTO documents (doc_id, doc_type, regulation, title, url, sha256, pages)"
            " VALUES ('labelling-2020', 'regulation', 'labelling', 'Labelling', 'u', 's', 48)"
        )
        yield conn


async def _index(conn: psycopg.AsyncConnection, name: str, prefix: bool = True) -> None:
    cur = await conn.execute(
        "INSERT INTO search_indexes (name, chunker, embed_model, dims, embed_prefix, status)"
        " VALUES (%s, '{}', 'nomic-embed-text', %s, %s, 'ready') RETURNING index_id",
        (name, DIMS, prefix),
    )
    [index_id] = await cur.fetchone()  # pyright: ignore[reportGeneralTypeIssues]
    for seq, text in enumerate(CHUNKS):
        await conn.execute(
            "INSERT INTO chunks (index_id, doc_id, seq, page_start, page_end, content, embedding)"
            " VALUES (%s, 'labelling-2020', %s, 1, 1, %s, %s)",
            (index_id, seq, text, Vector(_onehot(seq))),
        )


def _client(sent: list[str]) -> AsyncOpenAI:
    """Embeds a question as the one-hot vector of the first topic word in it."""

    def handler(request: httpx.Request) -> httpx.Response:
        [text] = json.loads(request.content)["input"]
        sent.append(text)
        n = next(i for i, t in enumerate(TOPICS) if t in text)
        data = [{"object": "embedding", "index": 0, "embedding": _onehot(n)}]
        usage = {"prompt_tokens": 1, "total_tokens": 1}
        body = {"object": "list", "data": data, "model": "m", "usage": usage}
        return httpx.Response(200, json=body)

    transport = httpx.MockTransport(handler)
    return AsyncOpenAI(
        base_url="http://gateway.test/v1",
        api_key="k",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=transport),
    )


async def test_vector_search_finds_by_meaning_and_uses_the_index_prefix(
    conn: psycopg.AsyncConnection,
) -> None:
    await _index(conn, "on")
    await _index(conn, "off", prefix=False)
    sent: list[str] = []
    # "sweet" isn't in any chunk, so BM25 can't find it; the fake embeds it as sugar
    searcher = await index.load(conn, _client(sent), "on", "vector")
    found = await searcher.search("how much sugar is sweet", 2)
    assert [p.content for p in found] == ["Sugar in biscuits.", CHUNKS[0]]
    assert found[0].score == pytest.approx(1.0)
    off = await index.load(conn, _client(sent), "off", "vector")
    await off.search("sugar", 1)
    assert sent == ["search_query: how much sugar is sweet", "sugar"]


async def test_hybrid_ranks_chunks_both_searches_find_above_one_only_a_vector_finds(
    conn: psycopg.AsyncConnection,
) -> None:
    await _index(conn, "i")
    searcher = await index.load(conn, _client([]), "i", "hybrid")
    found = await searcher.search("colour sugar", 3)
    # BM25 finds chunks 1 and 2; the vector (sugar) ranks all three, salt among the last
    assert {p.content for p in found[:2]} == {CHUNKS[1], CHUNKS[2]}
    assert found[2].content == CHUNKS[0]


async def test_one_ready_index_is_active(conn: psycopg.AsyncConnection) -> None:
    await _index(conn, "a")
    await _index(conn, "b")
    await index.activate(conn, "a")
    await index.activate(conn, "b")
    assert [(i.name, i.active) for i in await index.list_all(conn)] == [("a", False), ("b", True)]
    with pytest.raises(ValueError, match="no ready index"):
        await index.activate(conn, "missing")
    assert [i.active for i in await index.list_all(conn)] == [False, True]
