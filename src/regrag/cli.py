"""regrag: the project's commands.

regrag migrate   create or update the database schema
regrag check     check that Postgres and the gateway are reachable and wired up right
"""

import argparse
import asyncio
import math
import sys
import time

import openai
import psycopg

from regrag import db, gateway
from regrag.config import Settings, get_settings

# A passage that answers QUESTION, and one that doesn't: with the right model and prefixes the
# first scores clearly higher.
QUESTION = "What nutrition details must be printed on a food label?"
RELATED = "Every package of food shall carry nutritional information per 100 g of the product."
UNRELATED = "The Food Safety Appellate Tribunal shall hear appeals against orders of adjudication."


def main() -> None:
    parser = argparse.ArgumentParser(prog="regrag")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate", help="create or update the database schema")
    commands.add_parser("check", help="check Postgres and the gateway")
    args = parser.parse_args()
    run = {"migrate": _migrate, "check": _check}[args.command]
    sys.exit(asyncio.run(run(get_settings())))


async def _migrate(settings: Settings) -> int:
    applied = await db.migrate(settings.database_url)
    print("applied " + ", ".join(applied) if applied else "up to date")
    return 0


async def _check(settings: Settings) -> int:
    ok = await _check_postgres(settings)
    client = gateway.make_client(settings, max_retries=0)
    ok = await _check_embeddings(settings, client) and ok
    ok = await _check_chat(settings, client) and ok
    return 0 if ok else 1


async def _check_postgres(settings: Settings) -> bool:
    try:
        conn = await psycopg.AsyncConnection.connect(settings.database_url, autocommit=True)
        async with conn:
            cur = await conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            row = await cur.fetchone()
            todo = await db.pending(conn)
    except psycopg.OperationalError as e:
        return _report("postgres", False, str(e).strip())
    if row is None or todo:
        return _report("postgres", False, f"{len(todo)} migrations pending: run `regrag migrate`")
    return _report("postgres", True, f"pgvector {row[0]}, schema up to date")


async def _check_embeddings(settings: Settings, client: openai.AsyncOpenAI) -> bool:
    model = settings.embed_model
    start = time.perf_counter()
    try:
        passages = await gateway.embed_documents(
            client, [RELATED, UNRELATED], model=model, user_id="check"
        )
        question = await gateway.embed_query(client, QUESTION, model=model, user_id="check")
    except (openai.OpenAIError, ValueError) as e:
        return _report("embeddings", False, f"{model}: {e}")
    seconds = time.perf_counter() - start
    related, unrelated = (_cosine(question, p) for p in passages)
    detail = (
        f"{model}, {len(question)} dims, {seconds:.2f} s; "
        f"question vs related passage {related:.2f}, vs unrelated {unrelated:.2f}"
    )
    return _report("embeddings", related > unrelated, detail)


async def _check_chat(settings: Settings, client: openai.AsyncOpenAI) -> bool:
    start = time.perf_counter()
    try:
        reply = await gateway.chat(
            client,
            [{"role": "user", "content": "Reply with the single word: ok"}],
            model=settings.chat_model,
            feature="check",
            user_id="check",
            cache="off",
            max_tokens=5,
        )
    except openai.OpenAIError as e:
        return _report("chat", False, f"{settings.chat_model}: {e}")
    seconds = time.perf_counter() - start
    text = (reply.choices[0].message.content or "").strip()
    detail = f"{settings.chat_model} -> {reply.model}, {seconds:.2f} s: {text!r}"
    return _report("chat", True, detail)


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def _report(name: str, ok: bool, detail: str) -> bool:
    print(f"{name:<11} {'ok' if ok else 'FAIL':<5} {detail}")
    return ok
