"""Postgres: connections, and the schema migrations (plain SQL files in migrations/, applied in
name order, each once)."""

from importlib.resources import files
from importlib.resources.abc import Traversable

import psycopg
from pgvector.psycopg import register_vector_async

MIGRATIONS = files("regrag") / "migrations"


async def connect(url: str) -> psycopg.AsyncConnection:
    """Autocommit: a write that spans statements opens `conn.transaction()` itself. `vector`
    values read as pgvector.Vector, and a parameter for one is a Vector too (a plain list
    would go as a Postgres array)."""
    conn = await psycopg.AsyncConnection.connect(url, autocommit=True)
    await register_vector_async(conn)
    return conn


async def pending(conn: psycopg.AsyncConnection) -> list[Traversable]:
    cur = await conn.execute("SELECT to_regclass('schema_migrations') IS NOT NULL")
    row = await cur.fetchone()
    applied: set[str] = set()
    if row and row[0]:
        cur = await conn.execute("SELECT name FROM schema_migrations")
        applied = {name for (name,) in await cur.fetchall()}
    todo = [f for f in MIGRATIONS.iterdir() if f.name.endswith(".sql") and f.name not in applied]
    return sorted(todo, key=lambda f: f.name)


async def migrate(url: str) -> list[str]:
    """Applies the pending migrations, each in its own transaction, and returns their names.
    Takes a plain connection: register_vector_async needs the extension the first one makes."""
    async with await psycopg.AsyncConnection.connect(url, autocommit=True) as conn:
        await conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations"
            " (name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        todo = await pending(conn)
        for migration in todo:
            async with conn.transaction():
                await conn.execute(migration.read_text())  # pyright: ignore[reportArgumentType]
                await conn.execute(
                    "INSERT INTO schema_migrations (name) VALUES (%s)", (migration.name,)
                )
    return [m.name for m in todo]
