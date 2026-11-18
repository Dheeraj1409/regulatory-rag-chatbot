"""Parsing pages: tables cell by cell, when a page needs OCR, what is recorded when a page can't be
read. Then the corpus's worst pages, from the parser bake-off, as regression tests (skipped
when corpus/pdfs/ hasn't been downloaded)."""

import shutil
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest

from regrag import clean, parse
from regrag.parse import Span

PDFS = Path(__file__).parent.parent / "corpus" / "pdfs"


def _span(text: str, box: tuple[float, float, float, float], line: int, **flags) -> Span:
    """A span whose characters share its box evenly, left to right."""
    x0, y0, x1, y1 = box
    w = (x1 - x0) / len(text)
    chars = tuple((c, (x0 + i * w, y0, x0 + (i + 1) * w, y1)) for i, c in enumerate(text))
    fields = {"superscript": False, "bold": False, "size": 10.0, "legacy": False} | flags
    return Span((line, 0), box, text, chars, **fields)  # pyright: ignore[reportArgumentType]


def _table(cells: list[list[tuple | None]], ys: list[float]):
    """A stand-in for PyMuPDF's Table: rows of cell boxes, None where a merged cell covers."""
    rows = [
        SimpleNamespace(cells=row, bbox=(72, ys[i], 500, ys[i + 1])) for i, row in enumerate(cells)
    ]
    return SimpleNamespace(bbox=(72, ys[0], 500, ys[-1]), rows=rows, col_count=len(cells[0]))


XS = [72, 160, 300, 400, 500]
YS = [100, 130, 160, 190, 220]


def _box(row: int, col: int, rows: int = 1) -> tuple[float, float, float, float]:
    return (XS[col], YS[row], XS[col + 1], YS[row + rows])


def test_a_merged_cell_is_copied_into_every_row_it_spans() -> None:
    """Row "High" keeps "11. Protein" when the table is chunked. The last column is empty in every
    row and is dropped."""
    table = _table(
        [
            [_box(0, 0), _box(0, 1), _box(0, 2), _box(0, 3)],
            [_box(1, 0, rows=2), _box(1, 1), _box(1, 2), _box(1, 3)],
            [None, _box(2, 1), _box(2, 2), _box(2, 3)],
            [_box(3, 0), _box(3, 1), _box(3, 2), _box(3, 3)],
        ],
        YS,
    )
    spans = [
        _span("Nutrient", (75, 108, 150, 120), 0),
        _span("Claim", (165, 108, 290, 120), 1),
        _span("Conditions", (305, 108, 390, 120), 2),
        _span("11. Protein", (75, 152, 150, 166), 3),  # mid-way down its merged cell
        _span("Source", (165, 138, 290, 150), 4),
        _span("0.12 g", (305, 138, 390, 150), 5),
        _span("High", (165, 168, 290, 180), 6),
        _span("20 per cent", (305, 168, 390, 180), 7),
        _span("12. Fibre", (75, 198, 150, 210), 8),
        _span("Source", (165, 198, 290, 210), 9),
        _span("3 g", (305, 198, 390, 210), 10),
    ]

    block = parse._table_block(table, spans)

    assert block.rows == [
        ["Nutrient", "Claim", "Conditions"],
        ["11. Protein", "Source", "0.12 g"],
        ["11. Protein", "High", "20 per cent"],
        ["12. Fibre", "Source", "3 g"],
    ]
    assert block.text.splitlines()[:3] == [
        "| Nutrient | Claim | Conditions |",
        "|---|---|---|",
        "| 11. Protein | Source | 0.12 g |",
    ]


def test_a_span_across_a_cell_border_is_split_by_character() -> None:
    """The claims PDF writes "10.   Sugars" as one run over two cells; whole spans put both in
    the second cell."""
    table = _table([[_box(0, 0), _box(0, 1)], [_box(1, 0), _box(1, 1)]], YS[:3])
    spans = [
        _span("10.  Sugars", (75, 108, 250, 120), 0),
        _span("11.  Fat", (75, 138, 250, 150), 1),
    ]
    spans = [s._replace(chars=_split(s, at=4)) for s in spans]
    assert parse._table_block(table, spans).rows == [["10.", "Sugars"], ["11.", "Fat"]]


def _split(span: Span, at: int) -> tuple:
    """The span's characters with the first `at` in the first column, the rest in the second."""
    left = _span(span.text[:at], (75, span.bbox[1], 150, span.bbox[3]), 0).chars
    right = _span(span.text[at:], (165, span.bbox[1], 250, span.bbox[3]), 0).chars
    return left + right


def test_cell_lines_join_on_a_hyphen_after_a_letter_only() -> None:
    cell = (72.0, 100.0, 300.0, 160.0)
    hyphen = [
        _span("Glucono delta-", (75, 105, 200, 115), 0),
        _span("lactone", (75, 120, 200, 130), 1),
    ]
    dash = [
        _span("at least -", (75, 105, 200, 115), 0),
        _span("15 per cent", (75, 120, 200, 130), 1),
    ]
    assert parse._cell_text(hyphen, cell) == "Glucono delta-lactone"
    assert parse._cell_text(dash, cell) == "at least - 15 per cent"


def test_a_superscript_after_a_digit_is_a_power() -> None:
    spans = [
        _span("≥10", (75, 105, 100, 115), 0),
        _span("8", (100, 103, 104, 109), 0, superscript=True),
        _span(" CFU", (104, 105, 130, 115), 0),
    ]
    assert parse._lines(spans) == ["≥10^8 CFU"]


def _pdf_page(make) -> pymupdf.Page:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    make(page)
    return page


def _scanned(page: pymupdf.Page) -> None:
    """A picture of text, and no text layer: what a scanned notice is."""
    source = pymupdf.open()
    text_page = source.new_page(width=595, height=842)
    text_page.insert_text((72, 120), "ADVISORY", fontsize=20)
    text_page.insert_text((72, 170), "Discontinuation of the term on food labels.", fontsize=14)
    page.insert_image(page.rect, pixmap=text_page.get_pixmap(dpi=150))


def test_a_page_with_a_text_layer_is_read_from_it() -> None:
    page = parse.parse_page(_pdf_page(lambda p: p.insert_text((72, 72), "Short page.")))
    assert (page.method, page.status, page.quality) == ("text", "ok", None)
    assert [b.text for b in page.blocks] == ["Short page."]


def test_a_blank_page_is_empty_not_failed() -> None:
    page = parse.parse_page(_pdf_page(lambda p: None))
    assert (page.status, page.error) == ("empty", None)


def test_a_scan_without_tesseract_fails_with_the_reason(monkeypatch) -> None:
    monkeypatch.setattr(parse.shutil, "which", lambda _: None)
    page = parse.parse_page(_pdf_page(_scanned))
    assert (page.method, page.status) == ("ocr", "failed")
    assert page.error == "needs OCR, and tesseract isn't installed"


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract isn't installed")
def test_a_scan_is_read_with_ocr_and_scored() -> None:
    page = parse.parse_page(_pdf_page(_scanned))
    clean.finish([page])
    assert (page.method, page.status) == ("ocr", "ok")
    assert page.quality is not None and page.quality >= parse.MIN_OCR_QUALITY
    assert "ADVISORY" in page.text
    assert "Discontinuation of the term on food labels." in page.text


def test_a_page_that_raises_is_recorded_as_failed(monkeypatch) -> None:
    def broken(page):
        raise ValueError("bad xref")

    monkeypatch.setattr(parse, "read_text_layer", broken)
    page = parse.parse_page(_pdf_page(lambda p: p.insert_text((72, 72), "Text.")))
    assert (page.status, page.error) == ("failed", "ValueError: bad xref")


# The corpus's worst pages: what the parser bake-off was decided on.


def _parsed(doc_id: str, first: int, last: int) -> dict[int, parse.Page]:
    path = PDFS / f"{doc_id}.pdf"
    if not path.exists():
        pytest.skip(f"{path} isn't downloaded (corpus/download.py)")
    pages = parse.parse_pages(str(path), first, last)
    clean.finish(pages)
    return {p.number: p for p in pages}


def test_the_claims_table_keeps_merged_cells_numbers_and_powers() -> None:
    text = _parsed("claims-compendium", 8, 9)[9].text
    assert "| 9. | Omega 3 fatty acids | High | at least 80 mg" in text  # row 9 runs on from p8
    assert "| 11. | Protein | Source | 10 per cent. of Recommended Dietary Allowance" in text
    assert "| 11. | Protein | Rich / High | 20 per cent. of Recommended Dietary Allowance" in text
    assert "0.12 g of sodium per 100 g" in text  # not "012gofsodium"
    assert "Product contains ≥10^8 Colony Forming Unit" in text  # not "≥108"
    assert "Version" not in text  # the compendium's footer


def test_a_gazette_keeps_its_english_half_and_sets_the_hindi_aside() -> None:
    pages = _parsed("labelling-2020", 25, 28)
    assert pages[27].text.startswith("FOOD SAFETY AND STANDARDS AUTHORITY OF INDIA\n\nNOTIFICATION")
    assert not parse.DEVANAGARI.search(pages[27].text)
    assert "GAZETTE OF INDIA" not in pages[28].text  # the running header
    assert pages[25].text == ""  # all Hindi


def test_legacy_font_hindi_is_set_aside() -> None:
    pages = _parsed("nutra-2016", 71, 73)
    assert pages[71].text == ""  # a legacy-font Hindi page
    assert pages[72].text.startswith("(FOOD SAFETY AND STANDARDS AUTHORITY OF INDIA)")
    assert "fofu;e" not in pages[72].text and "izhck;ksfVd" not in pages[72].text
    hindi_table = [b for b in pages[72].blocks if b.kind == "table"]
    assert hindi_table and hindi_table[0].lang == "hi-legacy"


def test_additive_rows_keep_their_food_category_over_page_breaks() -> None:
    page = _parsed("fpsfa-comp-app-a", 74, 75)[75]
    assert "| 1.2.1.2 | Fermented milks (plain) heat treated after fermentation | Gellan gum |" in (
        page.text
    )


def test_a_blank_appendix_page_is_empty() -> None:
    assert _parsed("fpsfa-comp-app-a", 166, 166)[166].status == "empty"
