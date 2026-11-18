"""Ingestion: every PDF in corpus/manifest.csv parsed into the pages table, with a report of the
files added, changed, skipped and failed.

A document is skipped when its file (the sha256 of the bytes on disk, not the manifest's) and
the parser version are both unchanged since it was last parsed and none of its pages failed, so
a run after installing Tesseract retries the scans. --force parses everything again.

Parsing is CPU-bound, so pages go to worker processes, in slices: whole documents per worker
would leave the 361-page additive appendix running alone long after the rest. Furniture,
languages and tables over page breaks need the whole document, so they are settled here once
its slices are back, and then its structure (clauses, headings, dates). Each document is written
in one transaction: its row, its pages, its elements.

`restructure` builds the structure again from the stored pages, without parsing: structure rules
change far more often than parsing does, and it takes seconds instead of minutes.
"""

import asyncio
import csv
import hashlib
import multiprocessing
import os
import time
from collections import Counter
from collections.abc import Collection
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

import psycopg
import pymupdf
from psycopg.types.json import Jsonb

from regrag import clean, parse, structure

SLICE = 16  # pages per task
UNREAD_IMAGE_COVER = 0.25  # images over this share of a text page are reported: OCR skips them


@dataclass
class Source:
    """A row of corpus/manifest.csv."""

    doc_id: str
    doc_type: str
    regulation: str
    title: str
    site_date: date | None
    url: str
    path: Path


@dataclass
class Report:
    added: list[str] = field(default_factory=list)
    changed: list[str] = field(default_factory=list)  # the file is different
    reparsed: list[str] = field(default_factory=list)  # new parser, failed pages, --force
    skipped: list[str] = field(default_factory=list)
    unreadable: list[tuple[str, str]] = field(default_factory=list)  # (doc, why): nothing written
    pages: Counter[str] = field(default_factory=Counter)  # by status
    ocr_pages: int = 0
    failed: list[tuple[str, int, str]] = field(default_factory=list)  # (doc, page, error)
    low_quality: list[tuple[str, int, float]] = field(default_factory=list)  # worst first
    unread_images: list[tuple[str, int]] = field(default_factory=list)
    seconds: float = 0.0

    @property
    def ok(self) -> bool:
        return not self.failed and not self.unreadable


def read_manifest(corpus_dir: Path) -> list[Source]:
    with open(corpus_dir / "manifest.csv", newline="") as f:
        return [
            Source(
                doc_id=row["doc_id"],
                doc_type=row["doc_type"],
                regulation=row["regulation"],
                title=row["title"],
                site_date=date.fromisoformat(row["site_date"]) if row["site_date"] else None,
                url=row["url"],
                path=corpus_dir / row["file"],
            )
            for row in csv.DictReader(f)
        ]


async def ingest(
    conn: psycopg.AsyncConnection,
    corpus_dir: Path,
    *,
    force: bool = False,
    only: Collection[str] = (),
    workers: int | None = None,
) -> Report:
    """Parses the documents that need it (only those named in `only`, if given) and writes them."""
    start = time.perf_counter()
    sources = read_manifest(corpus_dir)
    unknown = set(only) - {s.doc_id for s in sources}
    if unknown:
        raise ValueError(f"not in the manifest: {', '.join(sorted(unknown))}")
    stored = await _stored(conn)
    report = Report()
    todo: list[tuple[Source, str, str]] = []  # (source, sha256, added / changed / reparsed)
    for source in sources:
        if only and source.doc_id not in only:
            continue
        try:
            sha256 = hashlib.sha256(source.path.read_bytes()).hexdigest()
        except OSError as e:
            report.unreadable.append((source.doc_id, str(e)))
            continue
        before = stored.get(source.doc_id)
        if before is None:
            todo.append((source, sha256, "added"))
        elif before[0] != sha256:
            todo.append((source, sha256, "changed"))
        elif force or before[1] != parse.PARSER_VERSION or before[2]:
            todo.append((source, sha256, "reparsed"))
        else:
            report.skipped.append(source.doc_id)

    if todo:
        # Half the logical CPUs: hyperthreads add little to CPU-bound parsing, and each worker
        # holds the layout model (~0.4 GB). Spawned, not forked: this process runs an event loop.
        workers = workers or max(1, (os.cpu_count() or 2) // 2)
        spawn = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(workers, spawn, initializer=parse.single_threaded) as pool:
            parsing = [_parse(pool, source, sha256, kind) for source, sha256, kind in todo]
            for done in asyncio.as_completed(parsing):
                source, sha256, kind, pages = await done
                if isinstance(pages, str):
                    report.unreadable.append((source.doc_id, pages))
                    continue
                built = structure.build(source.doc_type, [(p.number, p.blocks) for p in pages])
                await _write(conn, source, sha256, pages, built)
                getattr(report, kind).append(source.doc_id)
                _count(report, source.doc_id, pages)
    report.failed.sort()
    report.unread_images.sort()
    report.low_quality.sort(key=lambda item: item[2])
    report.seconds = time.perf_counter() - start
    return report


async def _stored(conn: psycopg.AsyncConnection) -> dict[str, tuple[str, str | None, int]]:
    """Each parsed document's (sha256, parser_version, failed pages)."""
    cur = await conn.execute(
        "SELECT d.doc_id, d.sha256, d.parser_version,"
        " count(p.page) FILTER (WHERE p.status = 'failed')"
        " FROM documents d LEFT JOIN pages p USING (doc_id) GROUP BY d.doc_id"
    )
    return {row[0]: (row[1], row[2], row[3]) for row in await cur.fetchall()}


async def _parse(pool: ProcessPoolExecutor, source: Source, sha256: str, kind: str):
    """The document's pages, cleaned; or why it couldn't be opened."""
    try:
        with pymupdf.open(source.path) as doc:
            count = doc.page_count
    except Exception as e:  # a broken file is reported; the other documents go on
        return source, sha256, kind, f"can't open: {type(e).__name__}: {e}"
    loop = asyncio.get_running_loop()
    slices = [
        loop.run_in_executor(
            pool, parse.parse_pages, str(source.path), first, min(first + SLICE - 1, count)
        )
        for first in range(1, count + 1, SLICE)
    ]
    pages = [page for part in await asyncio.gather(*slices) for page in part]
    clean.finish(pages)
    return source, sha256, kind, pages


async def _write(
    conn: psycopg.AsyncConnection,
    source: Source,
    sha256: str,
    pages: list[parse.Page],
    built: structure.Structure,
) -> None:
    async with conn.transaction():
        await conn.execute(
            "INSERT INTO documents (doc_id, doc_type, regulation, title, site_date, url, sha256,"
            " pages, parser_version, parsed_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, now())"
            " ON CONFLICT (doc_id) DO UPDATE SET doc_type = EXCLUDED.doc_type,"
            " regulation = EXCLUDED.regulation, title = EXCLUDED.title,"
            " site_date = EXCLUDED.site_date, url = EXCLUDED.url, sha256 = EXCLUDED.sha256,"
            " pages = EXCLUDED.pages, parser_version = EXCLUDED.parser_version,"
            " parsed_at = EXCLUDED.parsed_at",
            (
                source.doc_id,
                source.doc_type,
                source.regulation,
                source.title,
                source.site_date,
                source.url,
                sha256,
                len(pages),
                parse.PARSER_VERSION,
            ),
        )
        await conn.execute("DELETE FROM pages WHERE doc_id = %s", (source.doc_id,))
        async with conn.cursor() as cur:
            await cur.executemany(
                "INSERT INTO pages (doc_id, page, method, status, quality, text, blocks, error)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                [
                    (
                        source.doc_id,
                        p.number,
                        p.method,
                        p.status,
                        p.quality,
                        p.text,
                        Jsonb([asdict(b) for b in p.blocks]),
                        p.error,
                    )
                    for p in pages
                ],
            )
        await write_structure(conn, source.doc_id, built)


async def restructure(
    conn: psycopg.AsyncConnection, only: Collection[str] = ()
) -> dict[str, structure.Structure]:
    """Builds every parsed document's structure (only those named in `only`, if given) again
    from its stored pages, and writes it."""
    cur = await conn.execute("SELECT doc_id, doc_type FROM documents ORDER BY doc_id")
    docs = [(d, t) for d, t in await cur.fetchall() if not only or d in only]
    unknown = set(only) - {d for d, _ in docs}
    if unknown:
        raise ValueError(f"not parsed: {', '.join(sorted(unknown))}")
    built = {}
    for doc_id, doc_type in docs:
        built[doc_id] = structure.build(doc_type, await load_pages(conn, doc_id))
        async with conn.transaction():
            await write_structure(conn, doc_id, built[doc_id])
    return built


async def write_structure(
    conn: psycopg.AsyncConnection, doc_id: str, built: structure.Structure
) -> None:
    """Replaces the document's elements and dates. Call inside a transaction."""
    d = built.dates
    await conn.execute(
        "UPDATE documents SET notification_no = %s, notified_on = %s, published_on = %s,"
        " in_force_on = %s, in_force_text = %s, consolidated_to = %s WHERE doc_id = %s",
        (
            d.notification_no,
            d.notified_on,
            d.published_on,
            d.in_force_on,
            d.in_force_text,
            d.consolidated_to,
            doc_id,
        ),
    )
    await conn.execute("DELETE FROM elements WHERE doc_id = %s", (doc_id,))
    async with conn.cursor() as cur:
        await cur.executemany(
            "INSERT INTO elements (doc_id, seq, page, kind, clause, heading, text, continued)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (doc_id, seq, e.page, e.kind, e.clause, e.heading, e.text, e.continued)
                for seq, e in enumerate(built.elements, 1)
            ],
        )


async def load_pages(
    conn: psycopg.AsyncConnection, doc_id: str
) -> list[tuple[int, list[parse.Block]]]:
    """A parsed document's pages as structure.build takes them: (page number, blocks)."""
    cur = await conn.execute(
        "SELECT page, blocks FROM pages WHERE doc_id = %s ORDER BY page", (doc_id,)
    )
    return [
        (number, [parse.Block(**{**b, "bbox": tuple(b["bbox"])}) for b in blocks])
        for number, blocks in await cur.fetchall()
    ]


def _count(report: Report, doc_id: str, pages: list[parse.Page]) -> None:
    for p in pages:
        report.pages[p.status] += 1
        report.ocr_pages += p.method == "ocr"
        if p.status == "failed":
            report.failed.append((doc_id, p.number, p.error or ""))
        if p.status == "low_quality":
            report.low_quality.append((doc_id, p.number, p.quality or 0.0))
        images = sum(
            (b.bbox[2] - b.bbox[0]) * (b.bbox[3] - b.bbox[1]) for b in p.blocks if b.kind == "image"
        )
        if p.method == "text" and images >= UNREAD_IMAGE_COVER * p.width * p.height:
            report.unread_images.append((doc_id, p.number))
