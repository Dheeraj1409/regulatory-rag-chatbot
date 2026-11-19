"""The chat API and page (Topic 13). `regrag serve` runs it.

POST /api/chat                  a message -> its answer, stored as a turn of the conversation
GET  /api/conversations/{id}    a conversation's turns as the page showed them (on reload)
POST /api/feedback              thumbs up or down and a comment on a turn
GET  /healthz                   Postgres reachable, pipeline loaded
GET  /                          the chat page (static/: plain HTML, CSS and JS, no build step)

The pipeline is built once at startup: BM25 over every chunk, the passages, the tokenizer and
the amendment links live in memory (~10 s to load), so this runs as one process. A
conversation has no login: its random id, kept by the page, is the key to it.

The answer comes back whole, not streamed word by word: the model writes JSON (sentences with
passage numbers) that the code checks before anything is shown (Topic 10).
"""

import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Protocol

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from regrag import answer, chat, db, gateway, pipeline
from regrag.config import Settings, get_settings

log = logging.getLogger("regrag.api")

# The page loads only its own files; model text is put in with textContent, never as HTML,
# and this stops any script that slipped in anyway.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class Asks(Protocol):
    async def ask(self, question: str, history: Sequence[str] = ()) -> answer.Answer: ...


@dataclass
class Service:
    answerer: Asks
    store: psycopg.AsyncConnection  # conversations, turns, feedback
    index_name: str
    reranker: str | None
    # Clears what the search wrappers keep per search for eval reports (timings, rewrite
    # errors): a server would grow those lists for as long as it runs.
    forget: Callable[[], None] = lambda: None
    closing: list[psycopg.AsyncConnection] = field(default_factory=list)


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: uuid.UUID | None = None  # None: start one
    message: str = Field(min_length=1, max_length=chat.MAX_MESSAGE)


class FeedbackIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: uuid.UUID
    turn_id: int
    rating: chat.Rating
    comment: str | None = Field(None, max_length=chat.MAX_COMMENT)


def forgetter(retriever: Any) -> Callable[[], None]:
    lists = [
        *getattr(retriever, "timings", {}).values(),
        getattr(retriever, "errors", []),
        getattr(retriever, "added", []),
    ]

    def forget() -> None:
        for items in lists:
            items.clear()

    return forget


async def build(settings: Settings) -> Service:
    """The online pipeline (`regrag ask`'s), over the active index, and the store."""
    if await _pending(settings):
        raise RuntimeError("the database schema is behind: run `regrag migrate`")
    client = gateway.make_client(settings, max_retries=0)
    # The searcher keeps its own connection: one AsyncConnection runs one query at a time.
    searching = await db.connect(settings.database_url)
    store = await db.connect(settings.database_url)
    index_name = await pipeline.active_index(searching)
    answerer = await pipeline.answerer(
        settings,
        searching,
        client,
        index_name=index_name,
        reranker=settings.chat_rerank,
        user_id="web",  # replaced per turn by gateway.USER
        cache="auto",
        passages=settings.answer_passages,
    )
    return Service(
        answerer,
        store,
        index_name,
        settings.chat_rerank,
        forgetter(answerer.retriever),
        [searching, store],
    )


async def _pending(settings: Settings) -> bool:
    async with await psycopg.AsyncConnection.connect(settings.database_url) as conn:
        return bool(await db.pending(conn))


def create_app(service: Service | None = None) -> FastAPI:
    """SERVICE given (tests): served as is. Otherwise built at startup from the settings."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if app.state.service is None:
            started = time.perf_counter()
            app.state.service = await build(get_settings())
            log.info("pipeline loaded in %.1f s", time.perf_counter() - started)
        yield
        for conn in app.state.service.closing:
            await conn.close()

    app = FastAPI(title="regrag", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)
    app.state.service = service

    @app.middleware("http")
    async def security_headers(request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    @app.post("/api/chat")
    async def ask(body: ChatIn, request: Request) -> dict[str, Any]:
        svc: Service = request.app.state.service
        message = body.message.strip()
        if not message:
            raise HTTPException(422, "the message is empty")
        conversation_id = body.conversation_id
        if conversation_id is None:
            conversation_id = await chat.start(svc.store)
        elif not await chat.exists(svc.store, conversation_id):
            raise HTTPException(404, "no such conversation")
        history = await chat.history(svc.store, conversation_id)
        token = gateway.USER.set(chat.gateway_user(conversation_id))
        started = time.perf_counter()
        try:
            result = await svc.answerer.ask(message, history)
        except Exception:  # search failed (the answer step's own failures come back as "failed")
            log.exception("turn failed in conversation %s", conversation_id)
            raise HTTPException(503, "search failed; please try again") from None
        finally:
            gateway.USER.reset(token)
            svc.forget()
        seconds = time.perf_counter() - started
        shown = chat.view(result)
        turn_id = await chat.save_turn(
            svc.store,
            conversation_id,
            result,
            shown,
            index_name=svc.index_name,
            reranker=svc.reranker,
            seconds=seconds,
        )
        log.info(
            "turn %d: %s %s in %.1f s", turn_id, result.status, result.confidence or "", seconds
        )
        return {
            "conversation_id": str(conversation_id),
            "turn_id": turn_id,
            "answer": shown,
            "seconds": round(seconds, 1),
        }

    @app.get("/api/conversations/{conversation_id}")
    async def conversation(conversation_id: uuid.UUID, request: Request) -> dict[str, Any]:
        svc: Service = request.app.state.service
        if not await chat.exists(svc.store, conversation_id):
            raise HTTPException(404, "no such conversation")
        return {
            "conversation_id": str(conversation_id),
            "turns": await chat.turns(svc.store, conversation_id),
        }

    @app.post("/api/feedback")
    async def feedback(body: FeedbackIn, request: Request) -> dict[str, bool]:
        svc: Service = request.app.state.service
        comment = body.comment.strip() if body.comment else None
        if not await chat.rate(svc.store, body.conversation_id, body.turn_id, body.rating, comment):
            raise HTTPException(404, "no such turn in this conversation")
        return {"ok": True}

    @app.get("/healthz")
    async def healthz(request: Request) -> dict[str, str]:
        svc: Service = request.app.state.service
        try:
            await svc.store.execute("SELECT 1")
        except psycopg.Error as e:
            raise HTTPException(503, "Postgres unreachable") from e
        return {"status": "ok", "index": svc.index_name}

    app.mount("/", StaticFiles(packages=[("regrag", "static")], html=True), name="page")
    return app
