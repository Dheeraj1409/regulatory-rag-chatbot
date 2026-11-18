"""Cleaning a parsed document: languages, page furniture, tables over page breaks, page text."""

from regrag.clean import (
    carry_over_tables,
    judge_language,
    mark_furniture,
    page_text,
    settle_languages,
)
from regrag.parse import Block, Page, table_markdown

ENGLISH = "Every package of food shall carry the name of the food and a list of its ingredients."
# Kruti Dev / Chanakya Hindi as it extracts: "in these regulations, unless the context
# otherwise requires" and so on.
LEGACY = "bu fofu;eksa esa] tc rd fd lUnHkZ ls vU;Fkk visf{kr u gks] [kk| lqj{kk vkSj ekud"
HINDI = "खाद्य सुरक्षा और मानक प्राधिकरण"


def _block(text: str, y: float = 400, kind: str = "text", **fields) -> Block:
    return Block(kind, (72, y, 500, y + 12), text=text, **fields)


def _page(number: int, *blocks: Block) -> Page:
    return Page(number, 595, 842, "text", "ok", list(blocks))


def test_languages() -> None:
    assert judge_language(ENGLISH) == "en"
    assert judge_language(LEGACY) == "hi-legacy"
    assert judge_language(HINDI) == "hi"  # Devanagari is told at any length
    assert judge_language("NOTIFICATION") is None  # too short to tell
    assert judge_language("vuqlwph", legacy_font_share=0.9) == "hi-legacy"  # the font says so


def test_a_table_row_of_abbreviations_is_english() -> None:
    """No vowels to speak of, but none of legacy Hindi's words or shapes."""
    row = "1 Lecithin GMP GMP GMP GMP GMP GMP GMP GMP 200 ppm max ppm max"
    assert judge_language(row) == "en"


def test_a_short_block_takes_the_language_of_its_nearest_latin_neighbour() -> None:
    """The English heading right under the Hindi signature stays English: Unicode Hindi is
    never the answer for a block in Latin letters."""
    blocks = [_block(HINDI), _block("NOTIFICATION"), _block("(2)"), _block(ENGLISH)]
    for b in blocks:
        b.lang = judge_language(b.text)
    settle_languages(blocks)
    assert [b.lang for b in blocks] == ["hi", "en", "en", "en"]


def test_short_blocks_among_legacy_hindi_are_legacy_hindi() -> None:
    blocks = [_block(LEGACY), _block("vuqlwph & II"), _block(LEGACY)]
    for b in blocks:
        b.lang = judge_language(b.text)
    settle_languages(blocks)
    assert [b.lang for b in blocks] == ["hi-legacy"] * 3


def test_a_page_of_short_blocks_is_english() -> None:
    blocks = [_block("Table 1"), _block("(i)")]
    settle_languages(blocks)
    assert [b.lang for b in blocks] == ["en", "en"]


def test_furniture_is_what_repeats_in_the_header_and_footer_bands() -> None:
    pages = [
        _page(
            n,
            _block(f"{n} THE GAZETTE OF INDIA : EXTRAORDINARY [PART III—SEC. 4]", y=40),
            _block("Chapter 2: Labelling", y=400),  # the same line, but mid-page: kept
            _block(f"{n}", y=800),  # a page number
        )
        for n in range(1, 5)
    ]
    pages.append(_page(5, _block("A heading at the top of one page only", y=40)))

    mark_furniture(pages)

    flags = [[b.furniture for b in p.blocks] for p in pages]
    assert flags[:4] == [[True, False, True]] * 4
    assert flags[4] == [False]


def test_letter_spaced_footers_match_across_pages() -> None:
    pages = [
        _page(n, _block(f"{n} | V e r s i o n 3 ( 0 1 . 0 8 . 2 0 2 5 )", y=760)) for n in (1, 2)
    ]
    mark_furniture(pages)
    assert all(p.blocks[0].furniture for p in pages)


def test_a_header_in_the_same_block_as_the_first_line_is_peeled_off() -> None:
    """PyMuPDF put packaging-amd-1's Hindi running header and its first clause in one block. A
    3-page Gazette's header is on too few pages to repeat; it's known by its words."""
    first = "2. In the Food Safety and Standards (Packaging) Regulations, 2018,—"
    block = _block(f"[भाग III—खण् ड 4]\nभारत का रािपत्र : असाधारण\n3\n{first}", y=37)
    page = _page(3, block)

    mark_furniture([page])

    assert [(b.text, b.furniture) for b in page.blocks] == [
        ("[भाग III—खण् ड 4]\nभारत का रािपत्र : असाधारण\n3", True),
        (first, False),
    ]


def test_a_clause_number_at_the_bottom_of_a_page_is_not_a_page_number() -> None:
    page = _page(1, _block("(a) the name of the food;\n(3)", y=790))
    mark_furniture([page])
    assert [b.furniture for b in page.blocks] == [False]


def test_a_gazettes_masthead_is_furniture() -> None:
    """Page 1 of every Gazette: "PART III—Section 4" mid-page, and at the foot the issue code
    and the page number in brackets. Structure would read that "(1)" as a clause."""
    page = _page(
        1,
        _block("भाग III—खण् ड 4\nPART III—Section 4", y=343),
        _block("5361 GI/2025\n(1)", y=762),
    )
    mark_furniture([page])
    assert [(b.text, b.furniture) for b in page.blocks] == [
        ("भाग III—खण् ड 4\nPART III—Section 4", True),
        ("5361 GI/2025\n(1)", True),
    ]


def _table(rows: list[list[str]], y: float = 100) -> Block:
    return Block("table", (72, y, 500, y + 300), text=table_markdown(rows), rows=rows)


HEADER = [["Category", "Name", "Additive", "INS", "Level", "Note"]]


def test_a_table_over_a_page_break_gets_its_row_labels_back() -> None:
    """The food category is printed once, where its rows start; on the next page its rows get
    it back. The note column is never filled: an empty note is really empty."""
    before = _table(HEADER + [["1.2.1", "Fermented milks", "Guar gum", "412", "GMP", "234"]])
    after = _table(
        HEADER
        + [
            ["", "", "Gellan gum", "418", "GMP", "234"],
            ["", "", "Glucono delta-lactone", "575", "GMP", ""],
            ["1.2.2", "Renneted milk", "Karaya gum", "416", "GMP", ""],
        ]
    )
    pages = [_page(1, before), _page(2, _block("75", y=800, furniture=True), after)]

    carry_over_tables(pages)

    assert after.continued
    assert after.rows == HEADER + [
        ["1.2.1", "Fermented milks", "Gellan gum", "418", "GMP", "234"],
        ["1.2.1", "Fermented milks", "Glucono delta-lactone", "575", "GMP", ""],
        ["1.2.2", "Renneted milk", "Karaya gum", "416", "GMP", ""],
    ]
    assert "| 1.2.1 | Fermented milks | Gellan gum |" in after.text


def test_a_row_split_over_a_page_break_gets_its_labels() -> None:
    """The claims table: row 9 starts on page 8 and its last line is on page 9, with no header
    repeated."""
    before = _table([["S.No", "Nutrient", "Claim", "Conditions"], ["9.", "Omega 3", "High", "at"]])
    after = _table([["", "", "", "least 80 mg"], ["10.", "Sugars", "Low", "not more than 5 g"]])
    carry_over_tables([_page(8, before), _page(9, after)])
    assert after.rows == [
        ["9.", "Omega 3", "High", "least 80 mg"],
        ["10.", "Sugars", "Low", "not more than 5 g"],
    ]


def test_a_table_that_doesnt_start_the_page_is_its_own() -> None:
    before = _table(HEADER + [["1.2.1", "Fermented milks", "Guar gum", "412", "GMP", "234"]])
    after = _table(HEADER + [["", "", "Gellan gum", "418", "GMP", "234"]], y=300)
    carry_over_tables([_page(1, before), _page(2, _block("Table 2", y=100), after)])
    assert not after.continued
    assert after.rows[1][0] == ""


def test_page_text_keeps_english_and_tables_and_sets_the_rest_aside() -> None:
    blocks = [
        _block("THE GAZETTE OF INDIA", furniture=True),
        _block(HINDI, lang="hi"),
        _block("Labelling requirements", lang="en"),
        _table([["a", "b"], ["1", "2"]]),
        Block("image", (0, 0, 100, 100)),
    ]
    blocks[3].lang = "en"
    assert page_text(blocks) == "Labelling requirements\n\n| a | b |\n|---|---|\n| 1 | 2 |"
