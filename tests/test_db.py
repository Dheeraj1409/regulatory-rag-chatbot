"""The schema against a real Postgres (docker compose up -d), in a throwaway database. Skipped
when Postgres isn't running."""

import json
import uuid
from collections.abc import AsyncIterator

import psycopg
import pytest
from pgvector import Vector
from psycopg import errors, sql

from regrag import db
from regrag.config import Settings

pytestmark = pytest.mark.anyio

DIMS = 4


@pytest.fixture
async def url() -> AsyncIterator[str]:
    admin_url = Settings(gateway_api_key="unused").database_url  # pyright: ignore[reportArgumentType]
    try:
        admin = await psycopg.AsyncConnection.connect(admin_url, autocommit=True)
    except psycopg.OperationalError:
        pytest.skip("Postgres isn't running")
    name = f"regrag_test_{uuid.uuid4().hex[:8]}"
    async with admin:
        await admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            yield psycopg.conninfo.make_conninfo(admin_url, dbname=name)
        finally:
            await admin.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name))
            )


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


async def _new_index(conn: psycopg.AsyncConnection, name: str, **columns: object) -> int:
    names = ["name", "chunker", "embed_model", "dims", *columns]
    values = [name, json.dumps({"by": "clause"}), "test-model", DIMS, *columns.values()]
    query = sql.SQL("INSERT INTO search_indexes ({}) VALUES ({}) RETURNING index_id").format(
        sql.SQL(", ").join(map(sql.Identifier, names)),
        sql.SQL(", ").join(sql.Placeholder() * len(values)),
    )
    cur = await conn.execute(query, values)
    row = await cur.fetchone()
    assert row
    return row[0]


async def _add_chunk(
    conn: psycopg.AsyncConnection, index_id: int, seq: int, vector: list[float], pages=(9, 9)
) -> None:
    await conn.execute(
        "INSERT INTO chunks (index_id, doc_id, seq, page_start, page_end, content, embedding)"
        " VALUES (%s, 'labelling-2020', %s, %s, %s, %s, %s)",
        (index_id, seq, *pages, f"passage {seq}", Vector(vector)),
    )


async def test_migrate_applies_each_file_once(url: str) -> None:
    assert await db.migrate(url) == ["0001_init.sql"]
    assert await db.migrate(url) == []


async def test_exact_search_returns_the_nearest_chunks_of_one_index(
    conn: psycopg.AsyncConnection,
) -> None:
    index_id = await _new_index(conn, "clause-test")
    other_id = await _new_index(conn, "other-test")
    await _add_chunk(conn, index_id, 0, [1, 0, 0, 0])
    await _add_chunk(conn, index_id, 1, [0, 1, 0, 0])
    await _add_chunk(conn, index_id, 2, [0.9, 0.1, 0, 0])
    await _add_chunk(conn, other_id, 0, [1, 0, 0, 0])

    cur = await conn.execute(
        "SELECT seq FROM chunks WHERE index_id = %s ORDER BY embedding <=> %s LIMIT 2",
        (index_id, Vector([1.0, 0, 0, 0])),
    )

    assert [seq for (seq,) in await cur.fetchall()] == [0, 2]


async def test_only_one_index_is_active(conn: psycopg.AsyncConnection) -> None:
    await _new_index(conn, "a", status="ready", active=True)
    with pytest.raises(errors.UniqueViolation):
        await _new_index(conn, "b", status="ready", active=True)


async def test_an_index_still_building_cannot_be_active(conn: psycopg.AsyncConnection) -> None:
    with pytest.raises(errors.CheckViolation):
        await _new_index(conn, "a", active=True)


async def test_a_chunk_ends_on_or_after_its_first_page(conn: psycopg.AsyncConnection) -> None:
    index_id = await _new_index(conn, "a")
    with pytest.raises(errors.CheckViolation):
        await _add_chunk(conn, index_id, 0, [1, 0, 0, 0], pages=(10, 9))
