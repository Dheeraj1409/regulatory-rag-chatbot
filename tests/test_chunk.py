"""Chunking: the clause tree, tables split between rows with their header, fixed windows. On
made-up elements, then one real document end to end (skipped without corpus/pdfs/)."""

from pathlib import Path

import pytest

from regrag import chunk, clean, parse, structure
from regrag.chunk import Chunker, count_words
from regrag.structure import Element

PDFS = Path(__file__).parent.parent / "corpus" / "pdfs"
HEADING = "Chapter 2 > Labelling Requirements"


def _text(clause: str | None, words: int, page: int = 1, heading: str | None = HEADING) -> Element:
    """A paragraph of WORDS words that starts with its clause."""
    return Element(page, "text", clause, heading, f"{clause} " + "word " * (words - 1))


def _table(rows: list[str], page: int = 1, continued: bool = False, clause: str = "S") -> Element:
    header, *body = rows
    text = "\n".join([header, "|---|---|", *body])
    return Element(page, "table", clause, "Schedule I", text, continued)


def _chunks(size: int, *elements: Element) -> list[chunk.Chunk]:
    return Chunker("clause", size).chunk("doc", elements)


def test_count_words_counts_runs_with_a_letter_or_digit():
    assert count_words("| 11. | Protein | Rich / High | 20 per cent. |") == 7
    assert count_words("10.8 g") == 2


def test_small_sub_clauses_are_packed_and_cited_by_their_parent():
    found = _chunks(100, _text("5(1)(a)", 20), _text("5(1)(b)", 20), _text("5(1)(c)", 20))
    assert len(found) == 1
    assert found[0].clause == "5(1)"
    assert found[0].words == 60


def test_two_regulations_are_never_packed_together():
    found = _chunks(100, _text("4", 10, heading=None), _text("5", 10, heading=None))
    assert [c.clause for c in found] == ["4", "5"]


def test_a_clause_too_long_is_split_into_its_sub_clauses():
    found = _chunks(
        100,
        _text("5", 10),  # the regulation's own words, before its sub-regulations
        _text("5(1)", 50),
        _text("5(2)", 30),
        _text("5(2)(a)", 40),  # 5(2) with (a) and (b) is 110 words: split
        _text("5(2)(b)", 40),
        _text("5(3)", 30),
    )
    assert [(c.clause, c.words) for c in found] == [
        ("5", 60),  # the regulation's words with 5(1): whole siblings packed
        ("5(2)", 70),  # 5(2)'s words with (a)
        ("5(2)(b)", 40),  # part of 5(2): not packed with 5(3)
        ("5(3)", 30),
    ]


def test_siblings_under_different_headings_are_not_packed():
    other = "Schedule 4 > Part II"
    found = _chunks(
        25, _text("5(1)", 10), _text("5(2)", 10, heading=other), _text("5(3)", 10, heading=other)
    )
    assert [(c.clause, c.words) for c in found] == [("5(1)", 10), ("5", 20)]


def test_a_heading_goes_with_the_text_below_it():
    heading = Element(2, "heading", "4(8)", "Chapter 2", "CHAPTER 3: DISPLAY")
    found = _chunks(30, _text("4(8)", 25), heading, _text("9", 25, page=2, heading="Chapter 3"))
    assert [c.clause for c in found] == ["4(8)", "9"]
    assert found[1].content.startswith("CHAPTER 3: DISPLAY\n9 word")
    assert found[1].heading == "Chapter 3"


def test_a_long_paragraph_is_cut_between_sentences():
    sentence = "The label shall state it. "
    text = sentence * 6 + "See S. No. 5 of the Table. " + sentence * 6
    found = _chunks(20, Element(1, "text", "5(1)", HEADING, text))
    assert all(c.words <= 20 for c in found)
    assert all(c.content.endswith(".") for c in found)
    assert any("See S. No. 5 of the Table." in c.content for c in found)  # not cut after "No."


def test_a_table_is_split_between_rows_and_every_piece_has_its_header():
    header = "| Nutrient | Condition |"
    rows = [f"| N{i} | at least {i} g per 100 g |" for i in range(10)]
    found = _chunks(40, _table([header, *rows[:6]], page=8), _table(rows[6:], 9, continued=True))
    for c in found:
        assert c.content.startswith(header + "\n|---|---|\n")
        assert c.words <= 40
    contents = "\n".join(c.content for c in found)
    assert all(contents.count(row) == 1 for row in rows)  # every row once, none cut
    # A continued table's first line is a row of the table, not a header.
    assert any(c.page_start == 8 and c.page_end == 9 for c in found)


def test_a_row_longer_than_the_size_is_kept_whole():
    long_row = "| Protein | " + "condition " * 50 + "|"
    (found,) = _chunks(20, _table(["| Nutrient | Condition |", long_row]))
    assert long_row in found.content
    assert found.words > 20


def test_fixed_windows_overlap_so_short_quotes_are_never_cut():
    elements = [_text("1", 100, page=1), _text("2", 100, page=2), _text("3", 100, page=3)]
    found = Chunker("fixed", 60, 10).chunk("doc", elements)
    assert [c.words for c in found] == [60, 60, 60, 60, 60, 50]
    assert (found[1].page_start, found[1].page_end) == (1, 2)
    words = " ".join(e.text for e in elements).split()
    for start in range(len(words) - 10):
        quote = " ".join(words[start : start + 10])
        assert any(quote in " ".join(c.content.split()) for c in found)


def test_clause_paths():
    assert chunk._path("Schedule I, 19(4)") == ("Schedule I, ", "19", "(4)")
    assert chunk._path("Schedule I") == ("Schedule I, ",)
    assert chunk._path("2.4.33(1)") == ("2.4.33", "(1)")
    assert chunk._common([("Schedule I, ", "19", "(4)"), ("Schedule I, ", "20")]) == "Schedule I"
    assert chunk._common([("5", "(1)"), ("6",)]) is None


def test_the_claims_compendium_protein_row_keeps_its_table_header():
    """The spec's example question: the "high protein" condition, on a page whose table carries
    on from the page before without its header."""
    path = PDFS / "claims-compendium.pdf"
    if not path.exists():
        pytest.skip(f"{path} isn't downloaded (corpus/download.py)")
    with parse.pymupdf.open(path) as doc:
        count = doc.page_count
    pages = parse.parse_pages(str(path), 1, count)
    clean.finish(pages)
    elements = structure.build("compendium", [(p.number, p.blocks) for p in pages]).elements
    for chunker in chunk.CHUNKERS.values():
        found = chunker.chunk("claims-compendium", elements)
        assert all(c.words <= chunker.size for c in found)
    found = chunk.CHUNKERS["clause-300"].chunk("claims-compendium", elements)
    protein = next(c for c in found if "| 11. | Protein | Rich / High |" in c.content)
    assert protein.content.startswith("| Sl. | Nutrient or | Claim | Conditions |")
    assert (protein.clause, protein.page_end) == ("Schedule I", 9)
