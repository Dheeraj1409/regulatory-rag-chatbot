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

Production (Topic 14): every INDEX_POLL_S a watcher asks Postgres which index is active. When
`regrag refresh` switched it, or a connection broke (Postgres restarted), it builds a fresh
pipeline beside the old one and swaps it in; turns already running finish on the old one,
whose connections close RELOAD_GRACE_S later. A turn that hits a dead connection gets a 503
and the next poll repairs it. Each turn stores its steps' seconds (rewrite, embed, vector,
rerank, retrieve, answer): `regrag stats` reads them for p50/p95.
"""

import asyncio
import logging
import time
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Protocol

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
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
    # Returns the turn's seconds per search step and clears what the search wrappers keep per
    # search for eval reports (timings, rewrite errors): a server would grow those lists for as
    # long as it runs.
    forget: Callable[[], dict[str, float]] = dict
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


def forgetter(retriever: Any) -> Callable[[], dict[str, float]]:
    timings: dict[str, list[float]] = getattr(retriever, "timings", {})
    lists = [*timings.values(), getattr(retriever, "errors", []), getattr(retriever, "added", [])]

    def forget() -> dict[str, float]:
        # Summed: a turn can search more than once. Two turns at the same moment would mix
        # their timings; a single-process demo accepts that.
        seconds = {step: sum(values) for step, values in timings.items() if values}
        for items in lists:
            items.clear()
        return seconds

    return forget


async def live_index(settings: Settings) -> str | None:
    """The active index's name, over a new connection (the service's may be the broken one)."""
    async with await psycopg.AsyncConnection.connect(settings.database_url) as conn:
        cur = await conn.execute("SELECT name FROM search_indexes WHERE active")
        row = await cur.fetchone()
        return row[0] if row else None


def stale(svc: Service, active: str | None) -> str | None:
    """Why the loaded pipeline should be rebuilt, if it should."""
    if any(c.broken or c.closed for c in svc.closing):
        return "a connection to Postgres broke"
    if active is not None and active != svc.index_name:
        return f"the active index is now {active} (was {svc.index_name})"
    return None


async def close_later(conns: Sequence[psycopg.AsyncConnection], grace_s: float) -> None:
    await asyncio.sleep(grace_s)
    for conn in conns:
        await conn.close()


async def watch(app: FastAPI, settings: Settings) -> None:
    """Rebuilds the pipeline when it's stale (see the module docstring). A failed rebuild is
    logged and tried again next poll; the old pipeline keeps serving meanwhile."""
    while True:
        await asyncio.sleep(settings.index_poll_s)
        try:
            why = stale(app.state.service, await live_index(settings))
            if why is None:
                continue
            log.warning("reloading the pipeline: %s", why)
            started = time.perf_counter()
            old, app.state.service = app.state.service, await build(settings)
            log.info("pipeline reloaded in %.1f s", time.perf_counter() - started)
            app.state.closing.add(
                asyncio.create_task(close_later(old.closing, settings.reload_grace_s))
            )
        except Exception:
            log.exception("reload failed; trying again in %.0f s", settings.index_poll_s)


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
        watcher = None
        if app.state.service is None:
            settings = get_settings()
            started = time.perf_counter()
            app.state.service = await build(settings)
            log.info("pipeline loaded in %.1f s", time.perf_counter() - started)
            watcher = asyncio.create_task(watch(app, settings))
        yield
        tasks = [t for t in (watcher, *app.state.closing) if t]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for conn in app.state.service.closing:
            await conn.close()

    app = FastAPI(title="regrag", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)
    app.state.service = service
    app.state.closing = set()  # tasks closing a replaced pipeline's connections

    @app.exception_handler(psycopg.OperationalError)
    async def database_down(request: Request, exc: psycopg.OperationalError) -> Response:
        log.error("Postgres: %s", exc)
        return JSONResponse({"detail": "the database is unavailable; please try again"}, 503)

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
            steps = svc.forget()
        seconds = time.perf_counter() - started
        result.seconds = steps | result.seconds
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
