"""Every LLM and embedding call goes through the LLM gateway (../llm_gateway), over its
OpenAI-compatible API. Each call names its pipeline step (`feature`) and the user it is for, so
the gateway's budgets, traces and dashboards show cost and latency per step."""

from collections.abc import Sequence
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Literal

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletion, ChatCompletionMessageParam

from regrag.config import Settings

# embed-index is the offline bulk embedding: kept apart so it never counts toward the cost of
# an answer. check is `regrag check`.
Feature = Literal["embed-index", "embed-query", "rewrite", "answer", "judge", "check"]
# auto: the feature's cache rule in the gateway; its default is an exact match, per user. Never
# give answer a semantic rule: two questions a number apart embed almost the same.
# off: evals, so latency and cost are measured, not served from the cache.
Cache = Literal["auto", "refresh", "off"]

# The user an online request is for: the chat API builds the pipeline once, with one user_id,
# and sets this per turn, so the gateway's per-user budgets, rate limits and cache keep each
# conversation apart. Unset (offline, CLI): the user_id passed in.
USER: ContextVar[str | None] = ContextVar("regrag_user", default=None)

# Inputs per request. The gateway takes up to 2048, but its provider timeout is 60 s, and local
# nomic on CPU embeds ~3,500 characters a second: 64 table-heavy chunks timed out (Topic 7).
# 16 take 5-10 s.
EMBED_BATCH = 16


@dataclass(frozen=True, slots=True)
class Embedder:
    dims: int
    # Some models are trained with a task prefix on passages and on questions, and their model
    # cards say to use it. Leaving it out raises no error, so the client always adds it. Whether
    # it helps on this corpus is measured on the test set (Topic 7), not assumed.
    document_prefix: str = ""
    query_prefix: str = ""


# Vectors from different models can't be compared, so an index records its model and a
# question is embedded with the same one.
EMBEDDERS = {
    "nomic-embed-text": Embedder(768, "search_document: ", "search_query: "),
}


def make_client(settings: Settings, *, max_retries: int) -> AsyncOpenAI:
    """max_retries: 0 online, where the gateway already retries and falls back and an answer
    has 4 s. A few offline, so a 429 from the gateway's rate limit waits and tries again (a
    budget 429 says x-should-retry: false, which the SDK obeys)."""
    return AsyncOpenAI(
        base_url=settings.gateway_url,
        api_key=settings.gateway_api_key.get_secret_value(),
        max_retries=max_retries,
        timeout=settings.gateway_timeout_s,
    )


async def embed_documents(
    client: AsyncOpenAI, texts: Sequence[str], *, model: str, user_id: str, prefix: bool = True
) -> list[list[float]]:
    """PREFIX False leaves the model's task prefix off: only for the experiment that measures
    it. An index records which way it was built, and its questions are embedded the same way."""
    embedder = EMBEDDERS[model]
    head = embedder.document_prefix if prefix else ""
    vectors: list[list[float]] = []
    for start in range(0, len(texts), EMBED_BATCH):
        batch = [head + t for t in texts[start : start + EMBED_BATCH]]
        vectors += await _embed(client, batch, model, embedder.dims, user_id, "embed-index")
    return vectors


async def embed_query(
    client: AsyncOpenAI, text: str, *, model: str, user_id: str, prefix: bool = True
) -> list[float]:
    embedder = EMBEDDERS[model]
    inputs = [(embedder.query_prefix if prefix else "") + text]
    [vector] = await _embed(client, inputs, model, embedder.dims, user_id, "embed-query")
    return vector


async def chat(
    client: AsyncOpenAI,
    messages: list[ChatCompletionMessageParam],
    *,
    model: str,
    feature: Feature,
    user_id: str,
    cache: Cache = "auto",
    **params: Any,
) -> ChatCompletion:
    """Temperature 0 unless given: answers should be reproducible, and the gateway caches only
    reproducible requests."""
    params.setdefault("temperature", 0.0)
    gateway = {"user_id": USER.get() or user_id, "feature": feature, "cache": cache}
    return await client.chat.completions.create(
        model=model, messages=messages, extra_body={"gateway": gateway}, **params
    )


async def chat_flagged(
    client: AsyncOpenAI,
    messages: list[ChatCompletionMessageParam],
    *,
    model: str,
    feature: Feature,
    user_id: str,
    cache: Cache = "auto",
    **params: Any,
) -> tuple[ChatCompletion, list[str]]:
    """chat, and what the gateway's guardrails found and let through (x-gateway-flagged:
    prompt_injection in the request, a leak or the wrong format in the answer)."""
    params.setdefault("temperature", 0.0)
    gateway = {"user_id": USER.get() or user_id, "feature": feature, "cache": cache}
    raw = await client.chat.completions.with_raw_response.create(
        model=model, messages=messages, extra_body={"gateway": gateway}, **params
    )
    flagged = raw.headers.get("x-gateway-flagged", "")
    return raw.parse(), [f.strip() for f in flagged.split(",") if f.strip()]


async def _embed(
    client: AsyncOpenAI,
    inputs: list[str],
    model: str,
    dims: int,
    user_id: str,
    feature: Feature,
) -> list[list[float]]:
    response = await client.embeddings.create(
        model=model,
        input=inputs,
        extra_body={"gateway": {"user_id": USER.get() or user_id, "feature": feature}},
    )
    data = sorted(response.data, key=lambda e: e.index)
    if len(data) != len(inputs) or any(len(e.embedding) != dims for e in data):
        raise ValueError(f"{model}: expected {len(inputs)} vectors of {dims} dims")
    return [e.embedding for e in data]
