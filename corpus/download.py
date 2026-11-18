"""Download the FSSAI corpus listed in sources.csv and write manifest.csv.

Run from this folder:  python3 download.py [--force]

Each PDF lands in pdfs/<doc_id>.pdf. A file that is already there is not fetched
again unless --force is given. A download that fails, or that is not a PDF, is
reported in the manifest with status "failed: ..." and the run carries on.

The manifest adds, per document: size, sha256 (the ingestion step uses it to skip
unchanged files), page count, and how many pages have a text layer. Pages without
one are most likely scans and will need OCR. Page stats use poppler's pdfinfo and
pdftotext; without poppler those columns stay empty.
"""

import argparse
import csv
import hashlib
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
SOURCES = HERE / "sources.csv"
MANIFEST = HERE / "manifest.csv"
PDF_DIR = HERE / "pdfs"

USER_AGENT = "Mozilla/5.0 (compatible; regulatory-rag-corpus/0.1)"
TIMEOUT_S = 120
ATTEMPTS = 3
PAUSE_S = 1.0  # between requests, to be gentle with the server
# A page whose extracted text has fewer non-space characters than this is
# counted as having no text layer (a scan, or a page that is only an image).
MIN_TEXT_CHARS = 100

MANIFEST_FIELDS = [
    "doc_id",
    "doc_type",
    "regulation",
    "title",
    "site_date",
    "url",
    "file",
    "bytes",
    "sha256",
    "pages",
    "text_pages",
    "status",
    "fetched_at",
]


def encode_url(url: str) -> str:
    """Percent-encode spaces and other unsafe characters, keeping existing %XX."""
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(parts.path, safe="/%()")
    return urllib.parse.urlunsplit(parts._replace(path=path))


def fetch(url: str) -> bytes:
    request = urllib.request.Request(encode_url(url), headers={"User-Agent": USER_AGENT})
    last_error: Exception | None = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                return response.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise  # retrying won't help
            last_error = e
        except (urllib.error.URLError, TimeoutError) as e:
            last_error = e
        time.sleep(2 * attempt)
    assert last_error is not None
    raise last_error


def page_stats(path: Path) -> tuple[str, str]:
    """Return (pages, pages with a text layer) as strings, or ("", "") without poppler."""
    if not (shutil.which("pdfinfo") and shutil.which("pdftotext")):
        return "", ""
    info = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True)
    pages = next(
        (line.split()[-1] for line in info.stdout.splitlines() if line.startswith("Pages:")),
        "",
    )
    text = subprocess.run(
        ["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, errors="replace"
    ).stdout
    # pdftotext ends every page with a form feed, so the last piece is empty.
    page_texts = text.split("\f")[:-1]
    with_text = sum(1 for t in page_texts if len("".join(t.split())) >= MIN_TEXT_CHARS)
    return pages, str(with_text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="download files that already exist")
    args = parser.parse_args()

    PDF_DIR.mkdir(exist_ok=True)
    with SOURCES.open(newline="", encoding="utf-8") as f:
        sources = list(csv.DictReader(f))

    rows: list[dict[str, str]] = []
    failed = 0
    for i, source in enumerate(sources, 1):
        doc_id = source["doc_id"]
        path = PDF_DIR / f"{doc_id}.pdf"
        row = {**source, "file": f"pdfs/{path.name}"}
        try:
            if args.force or not path.exists():
                data = fetch(source["url"])
                if not data.startswith(b"%PDF"):
                    raise ValueError(f"not a PDF (starts with {data[:15]!r})")
                path.write_bytes(data)
                row["fetched_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                time.sleep(PAUSE_S)
            data = path.read_bytes()
            pages, text_pages = page_stats(path)
            row |= {
                "bytes": str(len(data)),
                "sha256": hashlib.sha256(data).hexdigest(),
                "pages": pages,
                "text_pages": text_pages,
                "status": "ok",
            }
        except Exception as e:  # report and carry on with the next file
            failed += 1
            row["status"] = f"failed: {e}"
        rows.append(row)
        print(f"[{i}/{len(sources)}] {doc_id}: {row['status']} {row.get('pages', '')}", flush=True)

    # Keep fetched_at for files that were already on disk from an earlier run.
    if MANIFEST.exists():
        with MANIFEST.open(newline="", encoding="utf-8") as f:
            earlier = {r["doc_id"]: r.get("fetched_at", "") for r in csv.DictReader(f)}
        for row in rows:
            row.setdefault("fetched_at", earlier.get(row["doc_id"], ""))

    with MANIFEST.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=MANIFEST_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n{len(rows) - failed} ok, {failed} failed; manifest: {MANIFEST}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
