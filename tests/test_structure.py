"""Structure: clause numbers, headings and dates, on text written the way the corpus prints it.
Then a few real documents end to end (skipped when corpus/pdfs/ hasn't been downloaded)."""

from datetime import date
from pathlib import Path

import pytest

from regrag import clean, parse, structure
from regrag.parse import Block, table_markdown

PDFS = Path(__file__).parent.parent / "corpus" / "pdfs"


def _text(text: str, lang: str = "en") -> Block:
    return Block("text", (72, 100, 500, 112), text=text, lang=lang)


def _table(rows: list[list[str]], continued: bool = False) -> Block:
    return Block(
        "table", (72, 100, 500, 300), text=table_markdown(rows), rows=rows, lang="en",
        continued=continued,
    )  # fmt: skip


def _build(*pages: list[Block | str], doc_type: str = "regulation") -> structure.Structure:
    """One list per page; a string is a block of lines."""
    blocks = [[_text(b) if isinstance(b, str) else b for b in page] for page in pages]
    return structure.build(doc_type, list(enumerate(blocks, 1)))


def _clauses(built: structure.Structure) -> list[tuple[str | None, str]]:
    """Each element's clause and its first line."""
    return [(e.clause, e.text.split("\n")[0]) for e in built.elements]


REGULATION = """\
1.
Short Title and Commencement. -(1) These regulations may be called the Food
Safety and Standards (Labelling and Display) Regulations, 2020.
(2) They shall come into force on the date of their publication.
2. Definitions. -(1) In these regulations unless the context otherwise requires: -
(a) “Act” means the Food Safety and Standards Act, 2006;
(b) “Assorted pack” means any package of different food products;
(2) Other words shall have the meanings assigned in the Act."""


def test_regulations_sub_regulations_and_clauses() -> None:
    built = _build([REGULATION])
    assert _clauses(built) == [
        ("1", "1."),
        ("1(1)", "Short Title and Commencement. -(1) These regulations may be called the Food"),
        ("1(2)", "(2) They shall come into force on the date of their publication."),
        (
            "2(1)",
            "2. Definitions. -(1) In these regulations unless the context otherwise requires: -",
        ),  # fmt: skip  # noqa: E501
        ("2(1)(a)", "(a) “Act” means the Food Safety and Standards Act, 2006;"),
        ("2(1)(b)", "(b) “Assorted pack” means any package of different food products;"),
        ("2(2)", "(2) Other words shall have the meanings assigned in the Act."),
    ]
    assert built.elements[0].kind == "heading"  # "1." alone, then its title
    assert [e.heading for e in built.elements[1:5]] == [
        "Short Title and Commencement",
        "Short Title and Commencement",
        "Definitions",
        "Definitions",
    ]


def test_i_is_a_letter_after_h_and_a_numeral_after_a_colon() -> None:
    terms = "".join(f"({c}) “{c}” means a term;\n" for c in "abcdefg")
    letters = _build([f"1. Definitions.- {terms}(h) “fat” means fat;\n(i) “infant” means a child;"])
    assert [c for c, _ in _clauses(letters)][-2:] == ["1(h)", "1(i)"]
    numerals = _build(
        [f"1. Definitions.- {terms}(h) “claim” includes:-\n(i) a nutrition claim;\n"
         "(ii) a health claim;\n(j) “label” means a label;"]
    )  # fmt: skip
    assert [c for c, _ in _clauses(numerals)][-4:] == ["1(h)", "1(h)(i)", "1(h)(ii)", "1(j)"]


def test_wrapped_cross_references_and_years_are_not_labels() -> None:
    built = _build(
        [
            "1. Scope.- (1) The Authority may, by regulations under clause (k) of sub-section\n"
            "(2) of section 92, specify the limits.\n"
            "(2) The draft was published on the 25th June,\n"
            "2019. The objections were considered.\n"
            "(3) The claims in sub-regulations (1),\n"
            "(4) and (5) of regulation 9 apply."
        ]
    )
    assert [c for c, _ in _clauses(built)] == ["1(1)", "1(2)", "1(3)"]


def test_sections_with_numbered_items_and_amendment_markers() -> None:
    built = _build(
        [
            "2.4.1 ATTA\n"
            "82[1. Wheat Flour (Atta) and Resultant Wheat Flour\n"
            "(1) Description:\n"
            "(a) “Wheat Flour (Atta)” means the product obtained by milling clean wheat.\n"
            "2. 70[Omitted]\n"
            "77[3. Protein rich wheat flour (Protein prachur atta)\n"
            "1. Protein rich wheat flour means wheat flour mixed with soya flour.\n"
            "2. It shall conform to the following standards, namely: -\n"
            "15.0 per cent. by weight of the flour.\n"
            "2.4.2 MAIDA:"
        ]
    )
    assert [c for c, _ in _clauses(built)] == [
        "2.4.1",
        "2.4.1(1)",
        "2.4.1(1)(1)",
        "2.4.1(1)(1)(a)",
        "2.4.1(2)",
        "2.4.1(3)",
        "2.4.1(3)(1)",
        "2.4.1(3)(2)",
        "2.4.2",
    ]
    assert built.elements[3].heading == "ATTA > Wheat Flour (Atta) and Resultant Wheat Flour"
    assert built.elements[7].heading == "ATTA > Protein rich wheat flour (Protein prachur atta)"
    assert "15.0 per cent." in built.elements[7].text  # a value, not section 15.0
    assert built.elements[-1].heading == "MAIDA"


def test_a_schedule_numbers_its_own_clauses() -> None:
    built = _build(
        [
            "CHAPTER 2\nLABELLING OF PREPACKAGED FOODS\n"
            "10. Display.- (1) Every food business shall display its licence.\n"
            "(2) A label may refer to\nSchedule III.\n"
            "SCHEDULE – II\nLABELLING OF PRODUCTS\n"
            "2.2 Coffee-Chicory Mixture\n(1) Every package shall declare the coffee."
        ]
    )
    clauses = _clauses(built)
    assert clauses[1] == ("10(1)", "10. Display.- (1) Every food business shall display its licence.")  # fmt: skip  # noqa: E501
    assert clauses[2] == ("10(2)", "(2) A label may refer to")  # "Schedule III." isn't a heading
    assert clauses[-1] == ("Schedule II, 2.2(1)", "(1) Every package shall declare the coffee.")
    assert built.elements[1].heading == "Chapter 2: LABELLING OF PREPACKAGED FOODS > Display"
    assert built.elements[-1].heading == (
        "Schedule II: LABELLING OF PRODUCTS > Coffee-Chicory Mixture"
    )


def test_numbering_after_a_chapter_carries_on_or_starts_again() -> None:
    built = _build(["3. Three.- Text.\nCHAPTER 2\nLABELS\n4. Four.- Text.\nPART II\n1. One.- A."])
    assert [c for c, _ in _clauses(built)] == ["3", None, "4", None, "1"]


def test_a_lettered_or_roman_group_numbers_its_items_again() -> None:
    built = _build(
        [
            "SCHEDULE 4\n19. Records shall be kept.\n20. The licence shall be displayed.\n"
            "A.\nSANITARY REQUIREMENTS FOR STREET FOOD VENDORS\n1. Carts shall be clean.\n"
            "2. Bins shall be covered.\nII. PERSONAL HYGIENE\n1. Hands shall be washed.\n"
            "I.\nNot a heading: no capitals follow."
        ]
    )
    assert [(e.kind, e.clause) for e in built.elements] == [
        ("heading", "Schedule 4"),
        ("text", "Schedule 4, 19"),
        ("text", "Schedule 4, 20"),
        ("heading", "Schedule 4"),
        ("text", "Schedule 4, 1"),
        ("text", "Schedule 4, 2"),
        ("heading", "Schedule 4"),
        ("text", "Schedule 4, 1"),
    ]
    assert built.elements[-1].heading == "Schedule 4 > II. PERSONAL HYGIENE"
    assert built.elements[-1].text.endswith("I.\nNot a heading: no capitals follow.")


def test_quoted_text_in_an_amendment_is_cited_by_the_amendment() -> None:
    built = _build(
        [
            "2. In the said regulations, -\n"
            "(a) in regulation 10, for sub-regulation (1), the following shall be substituted:-\n"
            "“(1) Every packaged food shall carry:\n"
            "(a) Name of the food;\n"
            "(b) FSSAI logo;\n"
            "(d) Lot number.”;\n"
            "(b) in regulation 11, sub-regulation (2) shall be omitted;"
        ],
        doc_type="amendment",
    )
    assert _clauses(built) == [
        ("2", "2. In the said regulations, -"),
        (
            "2(a)",
            "(a) in regulation 10, for sub-regulation (1), the following shall be substituted:-",
        ),  # fmt: skip  # noqa: E501
        ("2(b)", "(b) in regulation 11, sub-regulation (2) shall be omitted;"),
    ]
    assert "(d) Lot number.”;" in built.elements[1].text


def test_a_quote_left_open_ends_at_the_next_instruction() -> None:
    built = _build(
        [
            "7. In the said regulations, in regulation 8, -\n"
            "(a) for clause (b), the following shall be substituted, namely:-\n"
            "“(b) every package shall carry a warning.\n"  # never closed
            "8. In the said regulations, in Schedule I, -\n"
            "(a) item 3 shall be omitted;"
        ],
        doc_type="amendment",
    )
    assert [c for c, _ in _clauses(built)] == ["7", "7(a)", "8", "8(a)"]


def test_an_element_is_on_one_page_and_a_table_keeps_its_clause() -> None:
    built = _build(
        ["5. Labelling.- (1) Every package shall carry the name of the food and"],
        [
            "the list of ingredients.",
            _table([["Nutrient", "Per 100 g"], ["Energy", "kcal"]], continued=False),
            "(2) A table follows.",
        ],
    )
    assert [(e.page, e.kind, e.clause) for e in built.elements] == [
        (1, "text", "5(1)"),
        (2, "text", "5(1)"),
        (2, "table", "5(1)"),
        (2, "text", "5(2)"),
    ]


def test_hindi_furniture_and_images_are_left_out() -> None:
    hindi = _text("(1) यह विनियम", lang="hi")
    header = Block("text", (72, 30, 500, 40), text="THE GAZETTE OF INDIA", furniture=True)
    image = Block("image", (72, 300, 500, 600))
    built = _build([hindi, header, image, "1. Short title.- (1) These regulations."])
    assert [e.text for e in built.elements] == ["1. Short title.- (1) These regulations."]


def test_the_closing_note_is_not_clauses_and_dates_a_compendium() -> None:
    built = _build(
        [
            "4. Packages.- (1) Every package shall be sealed.\n"
            "Note. - The principal regulations were published in the Gazette of India vide\n"
            "notification dated the 24th December, 2018 and subsequently amended vide:\n"
            "1. F. No. Std/SP-08/A-1.2019/N-01, dated 25th January 2022;\n"
            "2. F.No. STD/SP-20/T(Recycledplastics-N), dated 28th March 2025."
        ],
        doc_type="compendium",
    )
    assert [(e.clause, e.heading) for e in built.elements] == [
        ("4(1)", "Packages"),
        (None, "Note"),
    ]
    assert built.dates.consolidated_to == date(2025, 3, 28)


GAZETTE_PAGE_1 = _text(
    "सं. 562]\nनई दिल्ली, मंगलवार, अगस्त 12, 2025\nNo. 562]\n"
    "NEW DELHI, TUESDAY, AUGUST 12, 2025/SHRAVANA 21, 1947",
    lang="hi",  # set aside with its Hindi, and still read for the date
)
NOTIFICATION = (
    "NOTIFICATION\nNew Delhi, the 8th August, 2025\n"
    "F. No. SS-T017/1/2023-Standard-FSSAI.—Whereas the draft regulations, vide notification\n"
    "number F.No. SS-T017/1/2023-Standard-FSSAI, dated the 17th February, 2025, were published;\n"
    "Regulations\n"
    "1. (1) These regulations may be called the First Amendment Regulations, 2025.\n"
)


def test_a_gazette_notification_is_signed_published_and_comes_into_force() -> None:
    built = _build(
        [GAZETTE_PAGE_1],
        [NOTIFICATION + "(2) They shall come into force on 01 July, 2026."],
        doc_type="amendment",
    )
    assert built.dates == structure.Dates(
        notification_no="SS-T017/1/2023-Standard-FSSAI",
        notified_on=date(2025, 8, 8),
        published_on=date(2025, 8, 12),
        in_force_on=date(2026, 7, 1),
        in_force_text="(2) They shall come into force on 01 July, 2026.",
    )
    assert built.elements[0].clause is None  # the preamble
    assert built.elements[-1].clause == "1(2)"


def test_in_force_on_publication_is_the_gazette_date() -> None:
    built = _build(
        [GAZETTE_PAGE_1],
        [NOTIFICATION + "(2) They shall come into force on the date of their publication in the"
         "\nOfficial Gazette, except clause 3, which comes into force on 1st July, 2027."],
        doc_type="amendment",
    )  # fmt: skip
    assert built.dates.in_force_on == date(2025, 8, 12)
    assert "except clause 3" in (built.dates.in_force_text or "")


def test_dates_are_read_however_they_are_printed() -> None:
    assert structure._date("10th June, 2022") == date(2022, 6, 10)
    assert structure._date("1st July,2027") == date(2027, 7, 1)
    assert structure._date("1st December , 2026") == date(2026, 12, 1)
    assert structure._date("01 July, 2026") == date(2026, 7, 1)
    assert structure._date("31st February, 2026") is None


# Real documents, parsed and cleaned as `regrag parse` does.


def _real(doc_id: str, doc_type: str) -> structure.Structure:
    path = PDFS / f"{doc_id}.pdf"
    if not path.exists():
        pytest.skip(f"{path} isn't downloaded (corpus/download.py)")
    with parse.pymupdf.open(path) as doc:
        count = doc.page_count
    pages = parse.parse_pages(str(path), 1, count)
    clean.finish(pages)
    return structure.build(doc_type, [(p.number, p.blocks) for p in pages])


def _find(built: structure.Structure, start: str) -> structure.Element:
    return next(e for e in built.elements if e.text.startswith(start))


def test_labelling_2020_amendment_4() -> None:
    built = _real("labelling-amd-4", "amendment")
    assert built.dates == structure.Dates(
        notification_no="SS-T017/1/2023-Standard-FSSAI",
        notified_on=date(2025, 8, 8),
        published_on=date(2025, 8, 12),
        in_force_on=date(2026, 7, 1),
        in_force_text="(2) They shall come into force on 01 July, 2026.",
    )
    substituted = _find(built, "2. In the Food Safety and Standards (Labelling and Display)")
    assert substituted.clause == "2"
    assert "“2.2 Coffee-Chicory Mixture" in substituted.text  # quoted: not a clause of its own
    assert not any(e.clause and "2.2" in e.clause for e in built.elements)


def test_the_claims_compendium_protein_table() -> None:
    """The spec's example question ("high protein" on a sattu pack) is answered by this table."""
    built = _real("claims-compendium", "compendium")
    table = next(e for e in built.elements if "| 11. | Protein | Rich / High |" in e.text)
    assert (table.page, table.clause) == (9, "Schedule I")
    assert table.continued
    assert built.dates.consolidated_to == date(2022, 12, 13)
