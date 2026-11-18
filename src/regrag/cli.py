"""regrag: the project's commands.

regrag migrate   create or update the database schema
regrag check     check that Postgres and the gateway are reachable and wired up right
regrag parse     parse the corpus PDFs into pages (skips unchanged files), print a report
regrag page      print one parsed page
regrag structure build clauses, headings and dates again from the parsed pages, print a report
regrag outline   print a document's dates and its elements with their clauses and headings
"""

import argparse
import asyncio
import math
import sys
import time
from collections import Counter

import openai
import psycopg

from regrag import db, gateway, ingest, structure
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
    parse = commands.add_parser("parse", help="parse the corpus into pages, print a report")
    parse.add_argument("docs", nargs="*", metavar="DOC_ID", help="only these documents")
    parse.add_argument("--force", action="store_true", help="parse unchanged documents too")
    parse.add_argument("--workers", type=int, help="worker processes (default: CPUs / 2)")
    page = commands.add_parser("page", help="print one parsed page")
    page.add_argument("doc_id")
    page.add_argument("page", type=int)
    page.add_argument("--blocks", action="store_true", help="every block, set-aside ones too")
    build = commands.add_parser("structure", help="build clauses, headings and dates again")
    build.add_argument("docs", nargs="*", metavar="DOC_ID", help="only these documents")
    outline = commands.add_parser("outline", help="print a document's dates and elements")
    outline.add_argument("doc_id")
    outline.add_argument("--page", type=int, help="only this page")
    outline.add_argument("--text", action="store_true", help="each element's whole text")
    outline.add_argument(
        "--skipped",
        action="store_true",
        help="only the lines that start like a label but don't continue the numbering",
    )
    args = parser.parse_args()
    run = {
        "migrate": _migrate,
        "check": _check,
        "parse": _parse,
        "page": _page,
        "structure": _structure,
        "outline": _outline,
    }[args.command]
    sys.exit(asyncio.run(run(get_settings(), args)))


async def _migrate(settings: Settings, args: argparse.Namespace) -> int:
    applied = await db.migrate(settings.database_url)
    print("applied " + ", ".join(applied) if applied else "up to date")
    return 0


async def _check(settings: Settings, args: argparse.Namespace) -> int:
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


async def _parse(settings: Settings, args: argparse.Namespace) -> int:
    async with await db.connect(settings.database_url) as conn:
        report = await ingest.ingest(
            conn, settings.corpus_dir, force=args.force, only=args.docs, workers=args.workers
        )
    r = report
    print(
        f"documents: {len(r.added)} added, {len(r.changed)} changed, {len(r.reparsed)} parsed"
        f" again, {len(r.skipped)} skipped, {len(r.unreadable)} unreadable ({r.seconds:.0f} s)"
    )
    if r.pages:
        counts = ", ".join(f"{n:,} {status.replace('_', ' ')}" for status, n in r.pages.items())
        print(f"pages: {r.pages.total():,} parsed: {counts}; {r.ocr_pages} read with OCR")
    for doc_id, why in r.unreadable:
        print(f"unreadable: {doc_id}: {why}")
    if r.failed:
        print("failed pages (the next run retries their documents):")
        for doc_id, number, error in r.failed:
            print(f"  {doc_id} p{number}: {error}")
    if r.low_quality:
        print("low-quality OCR, worst first (the manual fix list):")
        for doc_id, number, quality in r.low_quality:
            print(f"  {doc_id} p{number}: {quality:.2f}")
    if r.unread_images:
        print("large images on text pages, not read (OCR reads pages without enough text):")
        print("  " + ", ".join(f"{doc_id} p{number}" for doc_id, number in r.unread_images))
    return 0 if r.ok else 1


async def _page(settings: Settings, args: argparse.Namespace) -> int:
    async with await db.connect(settings.database_url) as conn:
        cur = await conn.execute(
            "SELECT method, status, quality, error, text, blocks FROM pages"
            " WHERE doc_id = %s AND page = %s",
            (args.doc_id, args.page),
        )
        row = await cur.fetchone()
    if row is None:
        print(f"no page {args.page} of {args.doc_id} (run `regrag parse` first?)")
        return 1
    method, status, quality, error, text, blocks = row
    details = [method, status] + ([f"quality {quality:.2f}"] if quality is not None else [])
    print(f"{args.doc_id} p{args.page}: {', '.join(details)}" + (f": {error}" if error else ""))
    if not args.blocks:
        print(text)
        return 0
    for b in blocks:
        tags = [b["kind"], b["lang"] or "-"]
        tags += [t for t in ("furniture", "continued") if b[t]] + (["bold"] if b["bold"] else [])
        kept = b["kind"] != "image" and not b["furniture"] and b["lang"] == "en"
        print(f"--- {' '.join(tags)}{'' if kept else ' (set aside)'} at {b['bbox']}")
        if b["text"]:
            print(b["text"])
    return 0


async def _structure(settings: Settings, args: argparse.Namespace) -> int:
    start = time.perf_counter()
    async with await db.connect(settings.database_url) as conn:
        built = await ingest.restructure(conn, args.docs)
        cur = await conn.execute("SELECT doc_id, doc_type FROM documents")
        types = dict(await cur.fetchall())
    kinds = Counter(e.kind for s in built.values() for e in s.elements)
    print(
        f"documents: {len(built)}; elements: {kinds.total():,}: {kinds['heading']:,} headings,"
        f" {kinds['text']:,} paragraphs, {kinds['table']:,} tables"
        f" ({time.perf_counter() - start:.1f} s)"
    )
    empty = [d for d, s in built.items() if not s.elements and types[d] not in ("notice", "faq")]
    if empty:
        print(f"no English text: {', '.join(empty)}")
    clauses = Counter(e.clause is not None for s in built.values() for e in s.elements)
    print(f"elements under a clause: {clauses[True] / clauses.total():.1%} (the rest: preambles)")
    skipped = Counter({d: len(s.skipped) for d, s in built.items() if s.skipped})
    if skipped:
        print(
            f"lines that start like a label but don't continue the numbering: {skipped.total():,}"
            " (`regrag outline DOC --skipped` lists them); most in "
            + ", ".join(f"{d} {n}" for d, n in skipped.most_common(5))
        )
    gazettes = [d for d in built if types[d] in ("act", "regulation", "amendment")]
    for field in ("notified_on", "published_on", "in_force_on", "notification_no"):
        missing = [d for d in gazettes if getattr(built[d].dates, field) is None]
        found = len(gazettes) - len(missing)
        line = f"{field + ':':16} {found} of {len(gazettes)} acts, regulations and amendments"
        print(line + (f"; not found: {', '.join(missing)}" if missing else ""))
    compendiums = [d for d in built if types[d] == "compendium"]
    missing = [d for d in compendiums if built[d].dates.consolidated_to is None]
    line = f"consolidated_to: {len(compendiums) - len(missing)} of {len(compendiums)} compendiums"
    print(line + (f"; not found: {', '.join(missing)}" if missing else ""))
    return 0


async def _outline(settings: Settings, args: argparse.Namespace) -> int:
    async with await db.connect(settings.database_url) as conn:
        cur = await conn.execute(
            "SELECT title, notification_no, notified_on, published_on, in_force_on, in_force_text,"
            " consolidated_to FROM documents WHERE doc_id = %s",
            (args.doc_id,),
        )
        doc = await cur.fetchone()
        cur = await conn.execute(
            "SELECT page, kind, clause, heading, text, continued FROM elements"
            " WHERE doc_id = %s AND (%s::int IS NULL OR page = %s) ORDER BY seq",
            (args.doc_id, args.page, args.page),
        )
        rows = await cur.fetchall()
        if doc is not None and args.skipped:
            cur = await conn.execute(
                "SELECT doc_type FROM documents WHERE doc_id = %s", (args.doc_id,)
            )
            (doc_type,) = await cur.fetchone()  # pyright: ignore[reportGeneralTypeIssues]
            pages = await ingest.load_pages(conn, args.doc_id)
            for page, line in structure.build(doc_type, pages).skipped:
                if args.page is None or page == args.page:
                    print(f"p{page:<4} {line}")
            return 0
    if doc is None:
        print(f"no document {args.doc_id} (run `regrag parse` first?)")
        return 1
    title, number, notified, published, in_force, in_force_text, consolidated = doc
    print(title)
    dates = [
        ("F. No.", number),
        ("notified", notified),
        ("published", published),
        ("in force", in_force),
        ("consolidated to", consolidated),
    ]
    print("  " + "; ".join(f"{name} {value}" for name, value in dates if value))
    if in_force_text:
        print(f"  {in_force_text}")
    heading = None
    for page, kind, clause, head, text, continued in rows:
        if head != heading:
            print(f"  # {head}")
            heading = head
        shown = text if args.text else " ".join(text.split())[:100]
        tags = kind + (" continued" if continued else "")
        print(f"p{page:<4} {tags:<9} {clause or '-':<24} {shown}")
    return 0


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def _report(name: str, ok: bool, detail: str) -> bool:
    print(f"{name:<11} {'ok' if ok else 'FAIL':<5} {detail}")
    return ok
