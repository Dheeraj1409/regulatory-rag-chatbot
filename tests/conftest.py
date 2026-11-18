import pytest


@pytest.fixture
def anyio_backend() -> str:
    """Async tests run on asyncio only, like the app (anyio's plugin would add trio too)."""
    return "asyncio"
