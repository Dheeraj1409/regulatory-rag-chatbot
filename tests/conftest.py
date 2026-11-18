import uuid
from collections.abc import AsyncIterator

import psycopg
import pytest
from psycopg import sql

from regrag.config import Settings


@pytest.fixture
def anyio_backend() -> str:
    """Async tests run on asyncio only, like the app (anyio's plugin would add trio too)."""
    return "asyncio"


@pytest.fixture
async def url() -> AsyncIterator[str]:
    """A throwaway database on the project's Postgres (docker compose up -d), dropped after the
    test. Skips the test when Postgres isn't running."""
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
