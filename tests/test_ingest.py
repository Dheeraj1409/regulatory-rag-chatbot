"""Ingestion against a real Postgres, on a small corpus of generated PDFs: what is parsed, what
is skipped, what is retried, and that every page gets a row."""

import csv
from collections.abc import AsyncIterator
from pathlib import Path

import psycopg
import pymupdf
import pytest

from regrag import db, ingest, parse

pytestmark = pytest.mark.anyio

FIELDS = ["doc_id", "doc_type", "regulation", "title", "site_date", "url", "file"]


def _write_pdf(path: Path, pages: list[str]) -> None:
    """One page per string; an empty string is a blank page."""
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page(width=595, height=842)
        if text:
            page.insert_text((72, 200), text, fontsize=11)
    doc.save(path)


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    (tmp_path / "pdfs").mkdir()
    _write_pdf(tmp_path / "pdfs" / "regs.pdf", ["Labelling requirements.", "Nutrition claims."])
    _write_pdf(tmp_path / "pdfs" / "faq.pdf", ["Frequently asked questions.", ""])
    with open(tmp_path / "manifest.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        for doc_id, doc_type, site_date in [
            ("regs", "regulation", ""),
            ("faq", "faq", "2025-05-28"),
        ]:
            writer.writerow(
                {
                    "doc_id": doc_id,
                    "doc_type": doc_type,
                    "regulation": "labelling",
                    "title": doc_id.title(),
                    "site_date": site_date,
                    "url": f"https://example.org/{doc_id}.pdf",
                    "file": f"pdfs/{doc_id}.pdf",
                }
            )
    return tmp_path


@pytest.fixture
async def conn(url: str) -> AsyncIterator[psycopg.AsyncConnection]:
    await db.migrate(url)
    conn = await db.connect(url)
    async with conn:
        yield conn


async def _ingest(conn: psycopg.AsyncConnection, corpus: Path, **options) -> ingest.Report:
    return await ingest.ingest(conn, corpus, workers=1, **options)


async def _pages(conn: psycopg.AsyncConnection) -> list[tuple]:
    cur = await conn.execute("SELECT doc_id, page, method, status, text FROM pages ORDER BY 1, 2")
    return await cur.fetchall()


async def test_the_first_run_parses_every_document_and_writes_every_page(conn, corpus) -> None:
    report = await _ingest(conn, corpus)

    assert sorted(report.added) == ["faq", "regs"]
    assert report.ok and report.pages == {"ok": 3, "empty": 1}
    assert await _pages(conn) == [
        ("faq", 1, "text", "ok", "Frequently asked questions."),
        ("faq", 2, "text", "empty", ""),
        ("regs", 1, "text", "ok", "Labelling requirements."),
        ("regs", 2, "text", "ok", "Nutrition claims."),
    ]
    cur = await conn.execute(
        "SELECT doc_id, pages, site_date::text, parser_version FROM documents ORDER BY 1"
    )
    version = parse.PARSER_VERSION
    assert await cur.fetchall() == [("faq", 2, "2025-05-28", version), ("regs", 2, None, version)]


async def test_an_unchanged_document_is_skipped(conn, corpus) -> None:
    await _ingest(conn, corpus)
    report = await _ingest(conn, corpus)
    assert sorted(report.skipped) == ["faq", "regs"]
    assert not report.added and not report.changed and not report.reparsed


async def test_a_changed_file_is_parsed_again(conn, corpus) -> None:
    await _ingest(conn, corpus)
    _write_pdf(corpus / "pdfs" / "regs.pdf", ["Labelling requirements, amended."])

    report = await _ingest(conn, corpus)

    assert (report.changed, report.skipped) == (["regs"], ["faq"])
    pages = [p for p in await _pages(conn) if p[0] == "regs"]
    assert pages == [("regs", 1, "text", "ok", "Labelling requirements, amended.")]


async def test_a_document_with_a_failed_page_is_parsed_again(conn, corpus) -> None:
    """So installing Tesseract and running again picks up the scans."""
    await _ingest(conn, corpus)
    await conn.execute(
        "UPDATE pages SET status = 'failed', error = 'needs OCR' WHERE doc_id = 'faq' AND page = 1"
    )

    report = await _ingest(conn, corpus)

    assert (report.reparsed, report.skipped) == (["faq"], ["regs"])
    assert ("faq", 1, "text", "ok", "Frequently asked questions.") in await _pages(conn)


async def test_force_parses_unchanged_documents_and_only_limits_the_run(conn, corpus) -> None:
    await _ingest(conn, corpus)
    report = await _ingest(conn, corpus, force=True, only=["regs"])
    assert (report.reparsed, report.skipped) == (["regs"], [])


async def test_a_missing_file_is_reported_and_nothing_is_written(conn, corpus) -> None:
    (corpus / "pdfs" / "faq.pdf").unlink()

    report = await _ingest(conn, corpus)

    assert report.added == ["regs"]
    assert [doc_id for doc_id, _ in report.unreadable] == ["faq"]
    assert not report.ok
    cur = await conn.execute("SELECT count(*) FROM documents WHERE doc_id = 'faq'")
    assert await cur.fetchone() == (0,)


async def test_an_unknown_document_id_is_an_error(conn, corpus) -> None:
    with pytest.raises(ValueError, match="not in the manifest: nope"):
        await _ingest(conn, corpus, only=["nope"])
