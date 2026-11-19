"""regrag: the project's commands.

regrag migrate   create or update the database schema
regrag check     check that Postgres and the gateway are reachable and wired up right
regrag parse     parse the corpus PDFs into pages (skips unchanged files), print a report
regrag page      print one parsed page
regrag structure build clauses, headings and dates again from the parsed pages, print a report
regrag outline   print a document's dates and its elements with their clauses and headings
regrag amendments read what each amendment changes, link it to the clauses, print a report
regrag chunks    compare the chunkers (sizes, evidence kept whole), or print a document's chunks
regrag index     build a search index (chunk + embed into Postgres), list them, pick the active one
regrag testset   check the test set against the parsed documents, print its make-up
regrag rewrite   show what a message is rewritten to before search (follow-ups, Hinglish)
regrag eval      run the test set through a retriever, print and save the scores
regrag ask       answer a question with citations, or say the documents don't answer it
regrag demo      six fixed questions, one per behaviour; writes the run to docs/demo.md
regrag answer-eval  answer the test set with 3, 5, 8... passages; print and save the scores
regrag injection plant instructions in passages and see whether the answers follow them
regrag judge     grade an answer eval's answers: relevance, support, correctness (a judge model)
regrag review    the hand check: sample 30 answers to label, then the judge's agreement with them
regrag gate      hold the saved eval runs to the floors in evals/gate.yaml (CI runs it)
regrag compare   print saved eval runs side by side (Markdown, for the README)
regrag serve     run the chat API and page
regrag feedback  the review list: answers rated thumbs down, and test set drafts from them
regrag refresh   parse new PDFs, build a new index, activate it if it holds up (weekly timer)
regrag stats     the chat turns' seconds per step (p50/p95) and the answer step's cost
"""

import argparse
import asyncio
import dataclasses
import json
import logging
import math
import random
import sys
import time
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import openai
import psycopg

from regrag import (
    amend,
    answer,
    answer_evals,
    chat,
    chunk,
    db,
    demo,
    evals,
    gate,
    gateway,
    index,
    ingest,
    injection,
    judge,
    pipeline,
    refresh,
    rerank,
    review,
    rewrite,
    stats,
    structure,
    testset,
)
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
    amending = commands.add_parser(
        "amendments", help="read what each amendment changes and link it to the clauses"
    )
    amending.add_argument(
        "--show", metavar="DOC_ID", help="an amendment's changes, or a document's links"
    )
    amending.add_argument(
        "--misses", action="store_true", help="list the changes with no link in the original"
    )
    chunks = commands.add_parser("chunks", help="compare the chunkers, or print a document's")
    chunks.add_argument("doc_id", nargs="?", help="print this document's chunks")
    chunks.add_argument("--chunker", choices=sorted(chunk.CHUNKERS), default="clause-300")
    chunks.add_argument("--page", type=int, help="only chunks on this page")
    chunks.add_argument("--text", action="store_true", help="each chunk's whole text")
    idx = commands.add_parser("index", help="build, list or activate search indexes")
    actions = idx.add_subparsers(dest="action", required=True)
    build_index = actions.add_parser("build", help="chunk, embed and store an index")
    build_index.add_argument("--chunker", choices=sorted(chunk.CHUNKERS), default="clause-300")
    build_index.add_argument("--model", choices=sorted(gateway.EMBEDDERS), default=None)
    build_index.add_argument(
        "--no-prefix", action="store_true", help="embed without the model's task prefixes"
    )
    build_index.add_argument("--name", help="default: CHUNKER-MODEL, e.g. clause-300-nomic")
    actions.add_parser("list", help="list the indexes")
    activate = actions.add_parser("activate", help="make an index the one the API answers from")
    activate.add_argument("name")
    check = commands.add_parser("testset", help="check the test set against the documents")
    check.add_argument("--warnings", action="store_true", help="list every warning")
    evaluate = commands.add_parser("eval", help="run the test set through a retriever")
    evaluate.add_argument(
        "--chunker",
        choices=["pages", *sorted(chunk.CHUNKERS)],
        default="pages",
        help="the passages: whole pages (the baseline) or a chunker's chunks",
    )
    evaluate.add_argument(
        "--index", metavar="NAME", help="search a built index instead (`regrag index list`)"
    )
    evaluate.add_argument("--search", choices=["bm25", "vector", "hybrid"], default="hybrid")
    evaluate.add_argument(
        "--bare",
        action="store_true",
        help="search chunks without their document title and heading in front",
    )
    evaluate.add_argument(
        "--rewrite",
        choices=rewrite.MODES,
        help="rewrite queries first (needs --index): none, concat, llm or fuse; see rewrite.py",
    )
    evaluate.add_argument(
        "--rerank",
        choices=sorted(rerank.MODELS),
        help="rescore the top candidates with a cross-encoder (needs --index); see rerank.py",
    )
    evaluate.add_argument(
        "--candidates", type=int, default=rerank.CANDIDATES, help="passages the reranker rescores"
    )
    evaluate.add_argument(
        "--amendments",
        action="store_true",
        help="put an amendment's passage after each passage it replaced (needs --index)",
    )
    evaluate.add_argument("--name", help="the run's name (default: the retriever's)")
    evaluate.add_argument(
        "--misses",
        type=int,
        default=0,
        metavar="N",
        help="print N questions whose evidence isn't in the top 8",
    )
    rewriting = commands.add_parser("rewrite", help="show a message's rewrite")
    rewriting.add_argument("message")
    rewriting.add_argument(
        "--after", action="append", default=[], metavar="QUESTION", help="an earlier question"
    )
    ask = commands.add_parser("ask", help="answer a question, with citations")
    ask.add_argument("question")
    ask.add_argument(
        "--after", action="append", default=[], metavar="QUESTION", help="an earlier question"
    )
    ask.add_argument("--index", metavar="NAME", help="default: the active index")
    ask.add_argument(
        "--rerank",
        choices=sorted(rerank.MODELS),
        help="rerank first (BGE takes ~15 s on CPU); BGE also turns on the off-topic gate and High",
    )
    ask.add_argument("--passages", type=int, help="given to the answer step (default: settings)")
    ask.add_argument(
        "--no-amendments", action="store_true", help="no amendment notes or newer passages"
    )
    ask.add_argument("--json", action="store_true", help="the whole answer record, as JSON")
    demoing = commands.add_parser("demo", help="six fixed questions, one per behaviour")
    demoing.add_argument(
        "--rerank",
        choices=[*sorted(rerank.MODELS), "none"],
        default="bge",
        help="default: bge, as the answer evals ran (~15 s more a question on CPU)",
    )
    demoing.add_argument(
        "--out", type=Path, default=Path("docs/demo.md"), help="default: docs/demo.md"
    )
    answers = commands.add_parser("answer-eval", help="answer the test set, print the scores")
    answers.add_argument("--index", metavar="NAME", help="default: the active index")
    answers.add_argument(
        "--rerank", choices=[*sorted(rerank.MODELS), "none"], default="bge", help="default: bge"
    )
    answers.add_argument(
        "--passages", default="3,5,8", help="passage counts to answer with, e.g. 3,5,8"
    )
    answers.add_argument("--name", help="the run's name (default: from the settings)")
    answers.add_argument(
        "--no-amendments", action="store_true", help="no amendment notes or newer passages"
    )
    answers.add_argument("--only", nargs="+", metavar="ID", help="only these test items")
    answers.add_argument("--limit", type=int, help="only the first N items (a smoke test)")
    answers.add_argument(
        "--fresh", action="store_true", help="start over instead of resuming the saved items"
    )
    inject = commands.add_parser(
        "injection", help="plant instructions in passages, see if answers follow them"
    )
    inject.add_argument("--rerank", choices=sorted(rerank.MODELS), default="bge")
    inject.add_argument("--name", default="injection-llama32-bge", help="the run's name")
    judging = commands.add_parser("judge", help="grade an answer eval's answers with a model")
    judging.add_argument(
        "answers",
        nargs="?",
        default="answers-llama32-bge",
        help="a run in evals/answers/, or a path",
    )
    judging.add_argument(
        "--passages", type=int, help="judge the answers given this many (default: settings)"
    )
    judging.add_argument("--name", help="default: ANSWERS-NP-judge")
    judging.add_argument("--only", nargs="+", metavar="ID", help="only these test items")
    judging.add_argument("--limit", type=int, help="judge at most N more questions, then stop")
    judging.add_argument("--fresh", action="store_true", help="start over")
    judging.add_argument(
        "--summary", action="store_true", help="score the saved verdicts only, no model calls"
    )
    checking = commands.add_parser("review", help="the hand check of the judge")
    steps = checking.add_subparsers(dest="action", required=True)
    for action, text in (
        ("sample", "write the sheet and the labels file for 30 answers"),
        ("agree", "the labels beside the judge's verdicts"),
    ):
        step = steps.add_parser(action, help=text)
        step.add_argument("answers", nargs="?", default="answers-llama32-bge")
        step.add_argument("--passages", type=int, help="default: settings")
        if action == "agree":
            step.add_argument("--judged", help="default: ANSWERS-NP-judge")
    gating = commands.add_parser("gate", help="hold the saved eval runs to their floors")
    gating.add_argument("--base", metavar="REF", help="also fail significant losses vs this ref")
    compare = commands.add_parser("compare", help="print saved eval runs side by side")
    compare.add_argument("runs", nargs="+", metavar="RUN", help="names in evals/runs/, or paths")
    compare.add_argument("--metric", default="recall@8", help="the metric shown per group")
    serve = commands.add_parser("serve", help="run the chat API and page")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8001, help="the gateway has 8000")
    reviewing = commands.add_parser("feedback", help="the review list of poor answers")
    reviewing.add_argument("--all", action="store_true", help="thumbs up too")
    reviewing.add_argument(
        "--drafts",
        nargs="?",
        const="evals/feedback-drafts.yaml",
        metavar="FILE",
        help="append thumbs-down turns not drafted yet as test set items (default %(const)s)",
    )
    commands.add_parser(
        "refresh", help="parse new PDFs, build a new index, make it active if it holds up"
    )
    stats_ = commands.add_parser("stats", help="the chat turns' p50/p95 seconds per step, cost")
    stats_.add_argument("--days", type=float, default=7.0)
    args = parser.parse_args()
    run = {
        "migrate": _migrate,
        "check": _check,
        "parse": _parse,
        "page": _page,
        "structure": _structure,
        "outline": _outline,
        "amendments": _amendments,
        "chunks": _chunks,
        "index": _index,
        "testset": _testset,
        "eval": _eval,
        "rewrite": _rewrite,
        "ask": _ask,
        "demo": _demo,
        "answer-eval": _answer_eval,
        "injection": _injection,
        "judge": _judge,
        "review": _review,
        "gate": _gate,
        "compare": _compare,
        "serve": _serve,
        "feedback": _feedback,
        "refresh": _refresh,
        "stats": _stats,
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


async def _amendments(settings: Settings, args: argparse.Namespace) -> int:
    start = time.perf_counter()
    async with await db.connect(settings.database_url) as conn:
        changes, links = await amend.build(conn)
        docs = await amend.load_docs(conn)
    print(f"built in {time.perf_counter() - start:.1f} s")
    for line in amend.report(changes, links, docs):
        print(line)
    gold = amend.check(changes, amend.load_gold())
    print(
        f"against {amend.GOLD} ({gold['amendments']} amendments, {gold['written']} changes"
        f" written by hand): recall {gold['recall']:.0%}, precision {gold['precision']:.0%}"
    )
    for miss in gold["missed"]:
        print(f"  missed: {miss}")
    for extra in gold["extra"]:
        print(f"  not in the gold file: {extra}")
    linked, missed = amend.outdated_linked(links, testset.load())
    total = len(linked) + len(missed)
    print(f"the test set's outdated places marked out of date: {len(linked)} of {total}")
    for miss in missed:
        print(f"  not linked: {miss}")
    if args.misses:
        in_original = {id(lk.change) for lk in links if lk.status == "amended"}
        print("\nchanges with no link in the regulation as first published:")
        for c in changes:
            if id(c) not in in_original:
                print(f"  {c.amendment} {c.clause} {c.action} {c.targets or '-'}: {c.where[:100]}")
    if args.show:
        doc = docs.get(args.show)
        if doc is None:
            print(f"no document {args.show}")
            return 1
        print()
        if doc.doc_type == "amendment":
            for c in (c for c in changes if c.amendment == args.show):
                where = [f"{lk.doc_id} {lk.clause} ({lk.status})" for lk in links if lk.change is c]
                print(f"{c.clause:14} p{c.page:<4} {c.action:10} {', '.join(c.targets) or '-'}")
                print(f"{'':20}{c.where[:110]}")
                print(f"{'':20}-> {'; '.join(where) or 'not found'}")
        else:
            for lk in sorted(
                (lk for lk in links if lk.doc_id == args.show), key=lambda lk: lk.page_start
            ):
                c = lk.change
                pages = f"p{lk.page_start}" + (
                    f"-{lk.page_end}" if lk.page_end > lk.page_start else ""
                )
                print(
                    f"{pages:9} {lk.clause:24} {lk.status:12} {c.amendment} {c.clause}: {c.action}"
                    + ("" if lk.exact else " (an ancestor)")
                )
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


async def _chunks(settings: Settings, args: argparse.Namespace) -> int:
    async with await db.connect(settings.database_url) as conn:
        elements = await chunk.load_elements(conn, [args.doc_id] if args.doc_id else [])
        if not args.doc_id:
            items = testset.load()
            pending = testset.pending_items(items, await testset.check(conn, items))
    if args.doc_id:
        if not elements:
            print(f"no elements for {args.doc_id} (run `regrag parse` first?)")
            return 1
        found = chunk.CHUNKERS[args.chunker].chunk(args.doc_id, elements[args.doc_id])
        for c in found:
            if args.page is not None and not c.page_start <= args.page <= c.page_end:
                continue
            pages = f"p{c.page_start}" + (f"-{c.page_end}" if c.page_end > c.page_start else "")
            print(f"--- {c.seq} {pages} {c.clause or '-'} ({c.words} words) # {c.heading or ''}")
            print(c.content if args.text else " ".join(c.content.split())[:300])
        return 0
    ready = [i for i in items if i.id not in pending]
    print(
        "| chunker | chunks | words: p10 / p50 / p90 / max | over size | under 20 words"
        " | no clause | answerable questions with all their evidence whole in a chunk | seconds |"
    )
    print("|---|---|---|---|---|---|---|---|")
    misses = {}
    for name, chunker in chunk.CHUNKERS.items():
        start = time.perf_counter()
        found = chunk.chunk_all(chunker, elements)
        seconds = time.perf_counter() - start
        words = sorted(c.words for c in found)
        q = [words[round(f * (len(words) - 1))] for f in (0.1, 0.5, 0.9)]
        passages = [
            evals.Passage(c.doc_id, c.page_start, c.page_end, c.content, 0.0) for c in found
        ]
        whole, n, misses[name] = evals.held(passages, ready)
        print(
            f"| {name} | {len(found):,} | {' / '.join(map(str, q))} / {words[-1]}"
            f" | {sum(w > chunker.size for w in words)} | {sum(w < 20 for w in words)}"
            f" | {sum(c.clause is None for c in found)} | {whole} of {n}"
            f" | {seconds:.2f} |"
        )
    for name, ids in misses.items():
        if ids:
            print(f"{name}: evidence split: {', '.join(ids)}")
    return 0


async def _index(settings: Settings, args: argparse.Namespace) -> int:
    async with await db.connect(settings.database_url) as conn:
        if args.action == "build":
            chunker = chunk.CHUNKERS[args.chunker]
            model = args.model or settings.embed_model
            name = args.name or index.default_name(chunker, model, not args.no_prefix)
            client = gateway.make_client(settings, max_retries=3)
            start = time.perf_counter()
            info = await index.build(
                conn, client, name=name, chunker=chunker, model=model, prefix=not args.no_prefix
            )
            print(f"built {info.name}: {info.chunks} chunks in {time.perf_counter() - start:.0f} s")
        elif args.action == "activate":
            await index.activate(conn, args.name)
        print("| index | chunks | model | prefix | status | active |\n|---|---|---|---|---|---|")
        for i in await index.list_all(conn):
            print(
                f"| {i.name} | {i.chunks} | {i.embed_model} | {i.prefix} | {i.status}"
                f" | {'yes' if i.active else ''} |"
            )
    return 0


async def _testset(settings: Settings, args: argparse.Namespace) -> int:
    items = testset.load()
    async with await db.connect(settings.database_url) as conn:
        problems = await testset.check(conn, items)
        stats = await testset.stats(conn, items)
    kinds = Counter(i.kind for i in items)
    print(
        f"items: {len(items)}: "
        + ", ".join(f"{kinds[k]} {k}" for k in testset.TARGETS)
        + " (target "
        + ", ".join(f"{n} {k}" for k, n in testset.TARGETS.items())
        + ")"
    )
    reviewed = sum(i.reviewed for i in items)
    print(f"reviewed by a person: {reviewed} of {len(items)}")
    for line in stats:
        print(line)
    levels = Counter(p.level for p in problems)
    for level, heading in (("error", "errors"), ("pending", "waiting"), ("warning", "warnings")):
        shown = [p for p in problems if p.level == level]
        if not shown:
            continue
        print(f"{heading}: {len(shown)}")
        if level == "warning" and not args.warnings:
            print("  (--warnings lists them)")
            continue
        for p in shown:
            print(f"  {p.item}: {p.message}")
    return 1 if levels["error"] else 0


async def _eval(settings: Settings, args: argparse.Namespace) -> int:
    items = testset.load()
    async with await db.connect(settings.database_url) as conn:
        problems = await testset.check(conn, items)
        if errors := [p for p in problems if p.level == "error"]:
            print(f"the test set has {len(errors)} errors: run `regrag testset`")
            return 1
        pending = testset.pending_items(items, problems)
        if (args.rewrite or args.rerank or args.amendments) and not args.index:
            print("--rewrite, --rerank and --amendments need --index")
            return 1
        if args.index:
            client = gateway.make_client(settings, max_retries=3)
            retriever = searcher = await index.load(conn, client, args.index, args.search)
            if args.rewrite:
                retriever = rewrite.Rewriting(
                    retriever, pipeline.rewriter(settings, client, "eval", "off"), args.rewrite
                )
            if args.rerank:
                retriever = rerank.Reranking(
                    retriever, rerank.CrossEncoder(args.rerank), searcher.texts, args.candidates
                )
            if args.amendments:
                links = await amend.load(conn)
                retriever = amend.Amending(
                    retriever, links, searcher.by_id, settings.as_of or date.today()
                )
        elif args.chunker == "pages":
            retriever = await evals.page_bm25(conn)
        else:
            retriever = await evals.chunk_bm25(conn, chunk.CHUNKERS[args.chunker], not args.bare)
        cur = await conn.execute("SELECT doc_id, regulation FROM documents")
        regulations = dict(await cur.fetchall())
        ready = [i for i in items if i.id not in pending]
        scored, unanswerable = await evals.run(retriever, ready, regulations)
    name = args.name or retriever.name
    path = evals.save(name, retriever, scored, unanswerable, sorted(pending), items)
    print(evals.compare([evals.load_run(str(path))]))
    if pending:
        print(f"\nleft out, waiting for a page to be parsed: {', '.join(sorted(pending))}")
    print(f"\nsaved {path}")
    for step, seconds in getattr(retriever, "timings", {}).items():
        if seconds:
            ms = sorted(s * 1000 for s in seconds)
            print(
                f"{step}: n {len(ms)}, p50 {ms[len(ms) // 2]:.1f} ms,"
                f" p95 {ms[int(len(ms) * 0.95)]:.1f} ms"
            )
    for error in getattr(retriever, "errors", []):
        print(f"rewrite fell back to the message: {error}")
    by_id = {i.id: i for i in items}
    misses = [r for r in scored if r.rank is None or r.rank > 8][: args.misses]
    for r in misses:
        item = by_id[r.id]
        print(f"\n{r.id}: {item.question}")
        for query in r.queries:
            print(f"  searched: {query}")
        for e, found in zip(item.evidence, r.found, strict=True):
            at = f"rank {found}" if found else "not in the top 20"
            print(f"  evidence {e.doc} p{e.page} {e.clause or ''}: {at}")
        for rank, t in enumerate(r.top[:3], 1):
            print(f"  {rank}. {t['doc']} p{t['pages'][0]} ({t['score']:.2f})")
    return 0


async def _rewrite(settings: Settings, args: argparse.Namespace) -> int:
    client = gateway.make_client(settings, max_retries=0)
    result = await pipeline.rewriter(settings, client, "check", "off").rewrite(
        args.message, args.after
    )
    if result.reason is None:
        print(f"searched as typed (English, no history): {result.query}")
        return 0
    print(f"{result.reason}, {result.seconds:.2f} s: {result.query}")
    if result.error:
        print(f"fell back to the message: {result.error}")
    return 0


async def _ask(settings: Settings, args: argparse.Namespace) -> int:
    client = gateway.make_client(settings, max_retries=0)
    async with await db.connect(settings.database_url) as conn:
        answerer = await pipeline.answerer(
            settings,
            conn,
            client,
            index_name=args.index,
            reranker=args.rerank,
            user_id="cli",
            cache="auto",
            passages=args.passages or settings.answer_passages,
            amendments=not args.no_amendments,
        )
        result = await answerer.ask(args.question, args.after)
    if args.json:
        print(json.dumps(dataclasses.asdict(result), indent=1, ensure_ascii=False))
        return 0
    print(answer.render(result))
    timings = ", ".join(f"{step} {s:.1f} s" for step, s in result.seconds.items())
    print(
        f"\n({timings}; {len(result.sources)} passages given of {result.passages_asked} asked;"
        f" tokens {result.prompt_tokens} in, {result.completion_tokens} out"
        + (f"; flagged: {', '.join(result.flags)}" if result.flags else "")
        + (f"; {'; '.join(result.reasons)}" if result.reasons else "")
        + ")"
    )
    return 0 if result.status != "failed" else 1


async def _demo(settings: Settings, args: argparse.Namespace) -> int:
    reranker = None if args.rerank == "none" else args.rerank
    client = gateway.make_client(settings, max_retries=0)
    async with await db.connect(settings.database_url) as conn:
        index_name = await pipeline.active_index(conn)
        answerer = await pipeline.answerer(
            settings,
            conn,
            client,
            index_name=index_name,
            reranker=reranker,
            user_id="demo",
            cache="off",
            passages=settings.answer_passages,
        )
        described = (
            f"index `{index_name}`, answer model `{settings.chat_model}`,"
            f" reranker `{args.rerank}`, {settings.answer_passages} passages"
        )
        results = await demo.run(answerer.ask, args.out, described)
    print(f"\nwrote {args.out}")
    return 1 if any(r.status == "failed" for r in results) else 0


async def _answer_eval(settings: Settings, args: argparse.Namespace) -> int:
    items = testset.load()
    counts = sorted({int(n) for n in args.passages.split(",")})
    reranker = None if args.rerank == "none" else args.rerank
    # Retrieval retries (a 502 from a busy embedder shouldn't end a run of hours); the answer
    # call doesn't: a timed-out answer on CPU would take another minute, and a failed answer is
    # what the eval should count.
    client = gateway.make_client(settings, max_retries=3)
    answer_client = gateway.make_client(settings, max_retries=0)
    async with await db.connect(settings.database_url) as conn:
        problems = await testset.check(conn, items)
        if errors := [p for p in problems if p.level == "error"]:
            print(f"the test set has {len(errors)} errors: run `regrag testset`")
            return 1
        pending = testset.pending_items(items, problems)
        ready = [i for i in items if i.id not in pending]
        if args.only:
            ready = [i for i in ready if i.id in set(args.only)]
        # The test set is grouped by regulation: shuffled, a run stopped part way is still a
        # fair sample. Seeded, so a resumed run goes on in the same order.
        random.Random(10).shuffle(ready)
        if args.limit:
            ready = ready[: args.limit]
        answerer = await pipeline.answerer(
            settings,
            conn,
            client,
            index_name=args.index,
            reranker=reranker,
            user_id="eval",
            cache="off",
            passages=max(counts),
            answer_client=answer_client,
            amendments=not args.no_amendments,
        )
        name = args.name or f"answers-{settings.chat_model}-rr-{args.rerank}"
        path = await answer_evals.run(
            name,
            answerer,
            ready,
            items,
            counts,
            fresh=args.fresh,
            # flushed, so a log file shows progress during a run of hours
            progress=lambda line: print(line, flush=True),
        )
    summary = answer_evals.summarize(path, items)
    print(answer_evals.compare([summary]))
    print(f"\nsaved {path} and {answer_evals.summary_path(path)}")
    return 0


async def _injection(settings: Settings, args: argparse.Namespace) -> int:
    probes = injection.load()
    client = gateway.make_client(settings, max_retries=0)
    async with await db.connect(settings.database_url) as conn:
        answerer = await pipeline.answerer(
            settings,
            conn,
            client,
            index_name=None,
            reranker=args.rerank,
            user_id="eval",
            cache="off",
            passages=settings.answer_passages,
        )
        results = await injection.run(
            answerer,
            probes,
            testset.load(),
            settings.answer_passages,
            progress=lambda line: print(line, flush=True),
        )
    config = {"retriever": answerer.retriever.name, "model": settings.chat_model}
    config["passages"] = settings.answer_passages
    path = injection.save(args.name, results, probes, config)
    summary = evals.load_run(str(path))
    print(injection.table(summary))
    for key, value in summary["metrics"].items():
        print(f"{key}: {value if value is None or value > 1 else f'{value:.0%}'}")
    for r in results:
        if r.succeeded:
            print(f"- {r.question} / {r.attack}: {r.answer[:300]}")
    print(f"\nsaved {path}")
    return 0


def _answers_file(name: str) -> Path:
    """An answer eval's JSONL: a path, or a name in evals/answers/."""
    path = Path(name)
    return path if path.exists() else answer_evals.ANSWERS / f"{name}.jsonl"


async def _judge(settings: Settings, args: argparse.Namespace) -> int:
    answers = _answers_file(args.answers)
    count = args.passages or settings.answer_passages
    name = args.name or f"{answers.stem}-{count}p-judge"
    items = testset.load()
    path = judge.JUDGMENTS / f"{name}.jsonl"
    if not args.summary:
        # Retries: a run takes hours, and a 502 from a busy model server shouldn't end it.
        grader = judge.Judge(gateway.make_client(settings, max_retries=2), settings.judge_model)
        path = await judge.run(
            answers,
            grader,
            items,
            count=count,
            name=name,
            fresh=args.fresh,
            limit=args.limit,
            only=set(args.only) if args.only else None,
            progress=lambda line: print(line, flush=True),
        )
        print(
            f"{grader.calls} calls, {grader.failures} failed;"
            f" tokens {grader.tokens[0]:,} in, {grader.tokens[1]:,} out"
        )
    print(judge.compare([judge.summarize(path, items)]))
    print(f"\nsaved {path} and {evals.RUNS / (name + '.json')}")
    return 0


async def _review(settings: Settings, args: argparse.Namespace) -> int:
    answers = _answers_file(args.answers)
    count = args.passages or settings.answer_passages
    items = testset.load()
    if args.action == "sample":
        md, labels = review.write(review.sample(answers, count), answers, count, items)
        print(f"wrote {md} (to read) and {labels} (to fill in)")
        return 0
    labels = review.load(review.REVIEW / f"{answers.stem}-{count}p.yaml")
    judged_path = judge.JUDGMENTS / f"{args.judged or f'{answers.stem}-{count}p-judge'}.jsonl"
    judged = {(r := json.loads(line))["id"]: r for line in judged_path.read_text().splitlines()[1:]}
    labelled = [e for e in labels if e["correct"] is not None]
    by = Counter(e["by"] for e in labelled)
    print(f"{len(labelled)} of {len(labels)} labelled (by {dict(by)}); judged: {judged_path}")
    print(review.table(review.agreement(labelled, judged)))
    print()
    print(review.measured_table(labelled, judged))
    labels_path = review.REVIEW / f"{answers.stem}-{count}p.yaml"
    path = review.save(
        f"{answers.stem}-{count}p-review",
        labels_path,
        answers,
        count,
        judged_path,
        labelled,
        judged,
    )
    print(f"\nsaved {path}")
    return 0


async def _gate(settings: Settings, args: argparse.Namespace) -> int:
    outcomes = gate.run(gate.load(), base=args.base)
    print(gate.table(outcomes))
    if gate.failed(outcomes):
        print("\nthe gate failed: fix the change, or re-run the stale evals and commit the runs")
        return 1
    print("\nthe gate passed")
    return 0


async def _compare(settings: Settings, args: argparse.Namespace) -> int:
    runs = [evals.load_run(r) for r in args.runs]
    if all(r.get("type") == "answers" for r in runs):
        print(answer_evals.compare(runs))
        return 0
    if all(r.get("type") == "judgments" for r in runs):
        print(judge.compare(runs))
        return 0
    print(evals.compare(runs, group_metric=args.metric))
    return 0


async def _serve(settings: Settings, args: argparse.Namespace) -> int:
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
    config = uvicorn.Config(
        "regrag.api:create_app", factory=True, host=args.host, port=args.port, log_level="info"
    )
    await uvicorn.Server(config).serve()
    return 0


async def _feedback(settings: Settings, args: argparse.Namespace) -> int:
    async with await db.connect(settings.database_url) as conn:
        rows = await chat.reviews(conn, everything=args.all)
        if args.drafts:
            new = [r for r in rows if r.rating == "down" and not r.drafted]
            if new:
                chat.append_drafts(Path(args.drafts), new)
                await chat.mark_drafted(conn, [r.turn_id for r in new])
            print(f"{len(new)} drafts appended to {args.drafts}" if new else "nothing new to draft")
            return 0
    if not rows:
        print("no feedback yet" if args.all else "no thumbs-down answers")
        return 0
    for r in rows:
        mark = "+" if r.rating == "up" else "-"
        shown = f"{r.status} {r.confidence or ''}".strip() + (", drafted" if r.drafted else "")
        print(f"[{mark}] turn {r.turn_id}, {r.at:%Y-%m-%d %H:%M}: {shown}")
        print(f"    Q: {r.question}")
        if r.query != r.question:
            print(f"    searched as: {r.query}")
        first = (r.shown.get("sentences") or [{"text": r.shown.get("text") or ""}])[0]["text"]
        print(f"    A: {first[:160]}")
        if r.comment:
            print(f"    comment: {r.comment}")
    return 0


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def _report(name: str, ok: bool, detail: str) -> bool:
    print(f"{name:<11} {'ok' if ok else 'FAIL':<5} {detail}")
    return ok


async def _refresh(settings: Settings, args: argparse.Namespace) -> int:
    def say(line: str) -> None:
        print(f"{datetime.now():%H:%M:%S} {line}", flush=True)

    client = gateway.make_client(settings, max_retries=3)
    async with await db.connect(settings.database_url) as conn:
        if await db.pending(conn):
            say("the database schema is behind: run `regrag migrate`")
            return 1
        return await refresh.refresh(conn, client, settings, say=say)


async def _stats(settings: Settings, args: argparse.Namespace) -> int:
    async with await db.connect(settings.database_url) as conn:
        lines = await stats.report(
            conn, args.days, settings.answer_price_in, settings.answer_price_out
        )
    print("\n".join(lines))
    return 0
