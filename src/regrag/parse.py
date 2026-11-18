"""Parsing: each PDF page to blocks of text and tables, each with its place on the page.

A page with a text layer is read from it. A page without one (a scan, a table pasted in as a
picture, a logo drawn as vector shapes) is rendered and read with Tesseract, and gets a quality
score: the mean confidence of its words. A page that can't be read is recorded as failed, with
the reason; it is never dropped.

PyMuPDF, chosen in a bake-off on the eight hardest pages (README, "Parsing"): its table finder
got the merged cells of the claims table right, where pdfplumber split a row and Docling shifted
rows, at 0.1-2 s a page against Docling's 1-114 s on CPU. Its own cell text loses spaces and
moves decimal points on some PDFs ("0.12 g" came out "012g"), so cells are filled from the
characters inside each cell instead, which keep them.

The table finder runs PyMuPDF's ONNX layout model first (use_layout), at 5x the time of ruling
lines alone, measured on a sample of every 8th page: it finds the tables printed without lines
(the limits in contaminants-2011 and fpsfa-2011, which would otherwise be runs of numbers like
"1 Lecithin GMP GMP GMP GMP"), and it rejects boxed paragraphs that ruling lines alone take for
tables and cut mid-word ("recommended dail | y allowance", nutra-compendium p16).

This module only records what is on the page; clean.py decides what is furniture or Hindi.
Pages are parsed in worker processes, so everything here is plain, picklable data.
"""

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import NamedTuple

import pymupdf

PARSER_VERSION = "1"  # bump on any change to the output: every document is parsed again

# Ligatures come out as their letters ("fi", not "ﬁ"); images are found separately.
TEXT_FLAGS = (
    pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_LIGATURES & ~pymupdf.TEXT_PRESERVE_IMAGES
)
MIN_TEXT_CHARS = 200  # a text layer with fewer characters than this ...
OCR_IMAGE_COVER = 0.5  # ... and images over this share of the page is read with OCR instead
MIN_IMAGE_SHARE = 0.05  # smaller images (logos, signatures) aren't recorded
OCR_DPI = 300
OCR_LANGS = "eng+hin"  # Hindi is recognised as Hindi, so it can be set aside
MIN_OCR_QUALITY = 0.80  # below it a page is kept but flagged low_quality: the manual fix list
BLANK_INK = 0.001  # share of dark pixels below which a page counts as blank

DEVANAGARI = re.compile(r"[\u0900-\u097f]")
LEGACY_FONT = re.compile(r"chanakya|kruti|devlys|walkman", re.IGNORECASE)
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")  # some Type3 Hindi fonts emit these

Box = tuple[float, float, float, float]


@dataclass
class Block:
    kind: str  # text | table | image
    bbox: Box
    text: str = ""  # a table's is Markdown
    rows: list[list[str]] | None = None  # a table's cells; a merged cell is in every row it spans
    bold: bool = False  # every character bold: a heading candidate (Topic 4)
    size: float = 0.0  # the largest font size
    legacy_font: float = 0.0  # share of the characters in a legacy Hindi font
    lang: str | None = None  # en | hi | hi-legacy: set by clean.finish
    furniture: bool = False  # running header or footer, page number: set by clean.finish
    continued: bool = False  # a table that carries on from the page before: set by clean.finish


@dataclass
class Page:
    number: int  # 1-based
    width: float
    height: float
    method: str  # text | ocr
    status: str  # ok | low_quality | empty | failed
    blocks: list[Block] = field(default_factory=list)
    quality: float | None = None  # OCR pages: mean word confidence, 0-1
    error: str | None = None  # why a failed page failed
    text: str = ""  # the English text and tables: set by clean.finish


class Span(NamedTuple):
    line: tuple[int, int]  # (block, line) in PyMuPDF's reading order
    bbox: Box
    text: str
    chars: tuple[tuple[str, Box], ...]  # a table cell takes the characters inside it, not spans
    superscript: bool
    bold: bool
    size: float
    legacy: bool


def single_threaded() -> None:
    """Runs this process's native libraries on one thread; worker processes call it first, before
    numpy is imported. The layout model's ONNX sessions and numpy's BLAS each start a thread per
    core by default: 16 workers came to 62 threads each, spinning, and the machine swapped."""
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = "1"
    import onnxruntime

    class OneThread(onnxruntime.SessionOptions):
        def __init__(self) -> None:
            super().__init__()
            self.intra_op_num_threads = 1
            self.inter_op_num_threads = 1

    onnxruntime.SessionOptions = OneThread  # PyMuPDF makes its sessions with these


def parse_pages(path: str, first: int, last: int) -> list[Page]:
    """Pages first..last (1-based, inclusive) of one PDF."""
    with pymupdf.open(path) as doc:
        return [parse_page(doc[n - 1]) for n in range(first, last + 1)]


def parse_page(page: pymupdf.Page) -> Page:
    number, width, height = page.number + 1, page.rect.width, page.rect.height  # pyright: ignore[reportOptionalOperand]
    try:
        blocks = read_text_layer(page)
        chars = sum(len("".join(b.text.split())) for b in blocks)
        if chars >= MIN_TEXT_CHARS or (chars and _image_cover(blocks, page) < OCR_IMAGE_COVER):
            return Page(number, width, height, "text", "ok", blocks)
        if _is_blank(page):
            return Page(number, width, height, "text", "empty", blocks)
        if shutil.which("tesseract") is None:
            error = "needs OCR, and tesseract isn't installed"
            return Page(number, width, height, "ocr", "failed", blocks, error=error)
        blocks, quality = read_with_ocr(page)
        if quality is None:
            error = "OCR found no words on a page that isn't blank"
            return Page(number, width, height, "ocr", "failed", blocks, error=error)
        status = "ok" if quality >= MIN_OCR_QUALITY else "low_quality"
        return Page(number, width, height, "ocr", status, blocks, quality)
    except Exception as e:  # one bad page must not lose the document; the reason is recorded
        return Page(number, width, height, "text", "failed", error=f"{type(e).__name__}: {e}")


def read_text_layer(page: pymupdf.Page) -> list[Block]:
    """Tables, paragraphs and large images, in reading order (top to bottom, then left to
    right). Text inside a table belongs to the table only."""
    spans = _spans(page)
    found = page.find_tables(use_layout=True).tables
    tables = [t for t in found if t.row_count >= 2 and t.col_count >= 2]
    blocks = [b for b in (_table_block(t, spans) for t in tables) if b.text]
    paragraphs: dict[int, list[Span]] = {}
    for span in spans:
        if not any(_inside(span.bbox, t.bbox) for t in tables):
            paragraphs.setdefault(span.line[0], []).append(span)
    blocks += [b for b in map(_text_block, paragraphs.values()) if b.text]
    page_area = page.rect.width * page.rect.height
    for image in page.get_image_info():
        box = pymupdf.Rect(image["bbox"]) & page.rect
        if box.width * box.height >= MIN_IMAGE_SHARE * page_area:
            blocks.append(Block("image", _round(tuple(box))))
    blocks.sort(key=lambda b: (round(b.bbox[1]), b.bbox[0]))
    return blocks


def read_with_ocr(page: pymupdf.Page) -> tuple[list[Block], float | None]:
    """The page rendered at 300 dpi and read by Tesseract: one block per paragraph it finds, and
    the mean confidence of the words, weighted by length (Hindi words left out when there is
    other text: they score lower, and they are set aside anyway). None when it found no words."""
    image = page.get_pixmap(dpi=OCR_DPI, colorspace=pymupdf.csGRAY).tobytes("png")
    run = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", OCR_LANGS, "tsv"],
        input=image,
        capture_output=True,
        timeout=300,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},  # one thread each: pages run in parallel
    )
    if run.returncode:
        raise RuntimeError(f"tesseract: {run.stderr.decode(errors='replace').strip()[-300:]}")
    paragraphs: dict[tuple[int, int], dict[int, list[tuple[str, float, Box]]]] = {}
    for row in run.stdout.decode().splitlines()[1:]:
        f = row.split("\t")
        if len(f) < 12 or f[0] != "5" or not f[11].strip():  # level 5 is a word
            continue
        left, top, w, h = (int(v) for v in f[6:10])
        word = (f[11], float(f[10]), (left, top, left + w, top + h))
        paragraphs.setdefault((int(f[2]), int(f[3])), {}).setdefault(int(f[4]), []).append(word)
    scale = 72 / OCR_DPI
    blocks, words = [], []
    for lines in paragraphs.values():
        para = [word for line in lines.values() for word in line]
        words += para
        text = "\n".join(" ".join(w for w, _, _ in line) for line in lines.values())
        box = _union(b for _, _, b in para)
        blocks.append(Block("text", _round(tuple(v * scale for v in box)), text=text))  # pyright: ignore[reportArgumentType]
    scored = [(w, c) for w, c, _ in words if c >= 0]
    latin = [(w, c) for w, c in scored if not DEVANAGARI.search(w)] or scored
    letters = sum(len(w) for w, _ in latin)
    quality = round(sum(c * len(w) for w, c in latin) / letters / 100, 3) if letters else None
    return blocks, quality


def table_markdown(rows: list[list[str]]) -> str:
    cells = [[c.replace("|", "\\|") for c in row] for row in rows]
    head, *body = cells
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(row) + " |" for row in body])


def _spans(page: pymupdf.Page) -> list[Span]:
    spans = []
    for block in page.get_text("rawdict", flags=TEXT_FLAGS, sort=True)["blocks"]:
        for i, line in enumerate(block.get("lines", [])):
            for s in line["spans"]:
                chars = tuple((c["c"], tuple(c["bbox"])) for c in s["chars"])
                bold = bool(s["flags"] & pymupdf.TEXT_FONT_BOLD) or "bold" in s["font"].lower()
                spans.append(
                    Span(
                        (block["number"], i),
                        tuple(s["bbox"]),
                        "".join(c for c, _ in chars),
                        chars,  # pyright: ignore[reportArgumentType]
                        bool(s["flags"] & pymupdf.TEXT_FONT_SUPERSCRIPT),
                        bold,
                        s["size"],
                        bool(LEGACY_FONT.search(s["font"])),
                    )
                )
    return spans


def _lines(spans: list[Span], clip: Box | None = None) -> list[str]:
    """The spans' text line by line; with a clip, only the characters inside it. A superscript
    number after a digit gets a caret: the claims table's "≥10⁸ CFU" would otherwise read
    "≥108"."""
    lines: dict[tuple[int, int], str] = {}
    for s in spans:
        text = s.text if clip is None else "".join(c for c, b in s.chars if _inside(b, clip))
        so_far = lines.get(s.line, "")
        if s.superscript and so_far[-1:].isdigit() and text.strip().isdigit():
            text = "^" + text.strip()
        lines[s.line] = so_far + text
    return [t for t in (" ".join(CONTROL.sub("", v).split()) for v in lines.values()) if t]


def _text_block(spans: list[Span]) -> Block:
    inked = [s for s in spans if s.text.strip()]
    chars = sum(len(s.text.strip()) for s in inked) or 1
    return Block(
        "text",
        _round(_union(s.bbox for s in inked)) if inked else (0, 0, 0, 0),
        text="\n".join(_lines(spans)),
        bold=bool(inked) and all(s.bold for s in inked),
        size=round(max((s.size for s in inked), default=0), 1),
        legacy_font=round(sum(len(s.text.strip()) for s in inked if s.legacy) / chars, 2),
    )


def _table_block(table, spans: list[Span]) -> Block:  # table: pymupdf.table.Table
    """A table's rows, each cell filled from the spans inside it. A merged cell shows as None in
    the rows under its first; it's copied into every row its box spans, so each row stands
    alone (row "Rich / High" keeps "11. Protein" when the table is chunked). A cell merged
    across columns is not copied sideways: that's a group heading, like "Dairy products"."""
    inside = [s for s in spans if _inside(s.bbox, table.bbox)]
    rows = [[""] * table.col_count for _ in table.rows]
    for i, row in enumerate(table.rows):
        for j, cell in enumerate(row.cells):
            if cell is None:
                continue
            text = _cell_text([s for s in inside if _overlaps(s.bbox, cell)], cell)
            rows[i][j] = text
            for k in range(i + 1, len(table.rows)):
                below = table.rows[k]
                middle = (below.bbox[1] + below.bbox[3]) / 2
                if below.cells[j] is not None or not cell[1] <= middle <= cell[3]:
                    break
                rows[k][j] = text
    # The layout model's grid sometimes has columns that are empty in every row.
    keep = [j for j in range(table.col_count) if any(row[j] for row in rows)]
    rows = [[row[j] for j in keep] for row in rows]
    chars = sum(len(s.text.strip()) for s in inside) or 1
    return Block(
        "table",
        _round(tuple(table.bbox)),
        text=table_markdown(rows) if keep else "",
        rows=rows,
        size=round(max((s.size for s in inside), default=0), 1),
        legacy_font=round(sum(len(s.text.strip()) for s in inside if s.legacy) / chars, 2),
    )


def _cell_text(spans: list[Span], cell: Box) -> str:
    """A cell's lines on one line. A line ending in a hyphen after a letter ("delta-") joins the
    next without a space; a dash after a space ("at least -") doesn't."""
    text = ""
    for line in _lines(spans, clip=cell):
        text = text + line if re.search(r"[A-Za-z]-$", text) else f"{text} {line}".strip()
    return text


def _inside(box: Box, outer: Box) -> bool:
    """The box's centre is inside the outer box."""
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return outer[0] <= x <= outer[2] and outer[1] <= y <= outer[3]


def _overlaps(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _union(boxes) -> Box:
    boxes = list(boxes)
    return (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )


def _round(box: Box) -> Box:
    return tuple(round(v, 1) for v in box)  # pyright: ignore[reportReturnType]


def _image_cover(blocks: list[Block], page: pymupdf.Page) -> float:
    images = [b.bbox for b in blocks if b.kind == "image"]
    area = sum((b[2] - b[0]) * (b[3] - b[1]) for b in images)
    return min(1.0, area / (page.rect.width * page.rect.height))


def _is_blank(page: pymupdf.Page) -> bool:
    samples = page.get_pixmap(dpi=30, colorspace=pymupdf.csGRAY).samples
    return sum(map((200).__gt__, samples)) < BLANK_INK * len(samples)
