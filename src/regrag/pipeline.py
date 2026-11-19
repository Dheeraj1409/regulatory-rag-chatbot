"""The online pipeline, as `regrag ask`, the answer evals and the chat API build it."""

from datetime import date

import openai
import psycopg

from regrag import amend, answer, evals, gateway, index, rerank, rewrite
from regrag.config import Settings


async def active_index(conn: psycopg.AsyncConnection) -> str:
    active = [i for i in await index.list_all(conn) if i.active]
    if not active:
        raise SystemExit("no active index: `regrag index activate NAME`, or pass --index")
    return active[0].name


def rewriter(
    settings: Settings, client: openai.AsyncOpenAI, user_id: str, cache: gateway.Cache
) -> rewrite.Rewriter:
    return rewrite.Rewriter(
        client,
        model=settings.rewrite_model,
        user_id=user_id,
        timeout_s=settings.rewrite_timeout_s,
        cache=cache,
    )


async def answerer(
    settings: Settings,
    conn: psycopg.AsyncConnection,
    client: openai.AsyncOpenAI,
    *,
    index_name: str | None,
    reranker: str | None,
    user_id: str,
    cache: gateway.Cache,
    passages: int,
    answer_client: openai.AsyncOpenAI | None = None,
    amendments: bool = True,
) -> answer.Answerer:
    """The online pipeline: hybrid search over the index, llm rewriting of follow-ups and
    Hinglish, an optional cross-encoder, the newer text next to passages an amendment replaced,
    then the answer step (through ANSWER_CLIENT if given, else CLIENT), which notes the cited
    passages' amendments."""
    index_name = index_name or await active_index(conn)
    searcher = await index.load(conn, client, index_name, "hybrid")
    retriever: evals.Retriever = rewrite.Rewriting(
        searcher, rewriter(settings, client, user_id, cache), "llm"
    )
    if reranker:
        retriever = rerank.Reranking(retriever, rerank.CrossEncoder(reranker), searcher.texts)
    as_of = settings.as_of or date.today()
    links = await amend.load(conn) if amendments else None
    if links:
        # on top of the passage count: each added passage is the newer text of a chosen one
        retriever = amend.Amending(retriever, links, searcher.by_id, as_of, displace=False)
    return answer.Answerer(
        retriever,
        answer_client or client,
        await answer.load_docs(conn),
        model=settings.chat_model,
        user_id=user_id,
        cache=cache,
        passages=passages,
        context_tokens=settings.answer_context_tokens,
        max_tokens=settings.answer_max_tokens,
        tokenizer=settings.answer_tokenizer,
        scale=answer.SCALES.get(reranker or ""),
        links=links,
        as_of=as_of,
    )
