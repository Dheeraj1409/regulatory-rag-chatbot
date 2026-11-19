"""The gateway client against a fake gateway: what goes over the wire, and what comes back."""

import json
from collections.abc import Callable

import httpx2 as httpx  # the HTTP library the openai SDK runs on
import pytest
from openai import AsyncOpenAI

from regrag import gateway

pytestmark = pytest.mark.anyio

DIMS = gateway.EMBEDDERS["nomic-embed-text"].dims


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> AsyncOpenAI:
    transport = httpx.MockTransport(handler)
    return AsyncOpenAI(
        base_url="http://gateway.test/v1",
        api_key="test-key",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=transport),
    )


def _fake_embeddings(requests: list[dict], dims: int = DIMS):
    """Each input "<prefix>t<n>" gets the vector [n, n, ...], listed in reverse order: the
    client must put them back in input order."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        requests.append(body)
        data = [
            {"object": "embedding", "index": i, "embedding": [float(text.rsplit("t", 1)[1])] * dims}
            for i, text in enumerate(body["input"])
        ]
        usage = {"prompt_tokens": 1, "total_tokens": 1}
        model = body["model"]
        return httpx.Response(
            200, json={"object": "list", "data": data[::-1], "model": model, "usage": usage}
        )

    return handler


async def test_documents_are_batched_prefixed_and_tagged() -> None:
    requests: list[dict] = []
    client = _client(_fake_embeddings(requests))
    texts = [f"t{n}" for n in range(gateway.EMBED_BATCH + 6)]

    vectors = await gateway.embed_documents(
        client, texts, model="nomic-embed-text", user_id="ingest"
    )

    assert [len(r["input"]) for r in requests] == [gateway.EMBED_BATCH, 6]
    assert all(t.startswith("search_document: ") for r in requests for t in r["input"])
    assert all(r["gateway"] == {"user_id": "ingest", "feature": "embed-index"} for r in requests)
    assert [v[0] for v in vectors] == [float(n) for n in range(len(texts))]


async def test_query_gets_the_query_prefix() -> None:
    requests: list[dict] = []
    client = _client(_fake_embeddings(requests))

    vector = await gateway.embed_query(client, "t7", model="nomic-embed-text", user_id="u1")

    assert requests[0]["input"] == ["search_query: t7"]
    assert requests[0]["gateway"] == {"user_id": "u1", "feature": "embed-query"}
    assert vector == [7.0] * DIMS


async def test_wrong_size_vectors_are_refused() -> None:
    client = _client(_fake_embeddings([], dims=DIMS - 1))
    with pytest.raises(ValueError, match="768 dims"):
        await gateway.embed_query(client, "t1", model="nomic-embed-text", user_id="u1")


async def test_chat_sends_gateway_options_and_temperature_zero() -> None:
    requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        message = {"role": "assistant", "content": "ok"}
        return httpx.Response(
            200,
            json={
                "id": "c1",
                "object": "chat.completion",
                "created": 0,
                "model": "llama3.2",
                "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            },
        )

    reply = await gateway.chat(
        _client(handler),
        [{"role": "user", "content": "hi"}],
        model="standard",
        feature="answer",
        user_id="u1",
    )

    assert requests[0]["gateway"] == {"user_id": "u1", "feature": "answer", "cache": "auto"}
    assert requests[0]["temperature"] == 0.0
    assert reply.choices[0].message.content == "ok"


async def test_the_online_user_replaces_the_pipelines() -> None:
    """The chat API builds the pipeline once with one user_id and sets gateway.USER per turn."""
    requests: list[dict] = []
    client = _client(_fake_embeddings(requests))
    token = gateway.USER.set("web-0123")
    try:
        await gateway.embed_query(client, "t1", model="nomic-embed-text", user_id="web")
    finally:
        gateway.USER.reset(token)
    await gateway.embed_query(client, "t2", model="nomic-embed-text", user_id="web")
    assert [r["gateway"]["user_id"] for r in requests] == ["web-0123", "web"]
