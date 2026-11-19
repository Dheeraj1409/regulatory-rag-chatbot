"""Amendments: reading instructions (nesting, quotes, clause notation), linking them to the
original and its compendiums, which passages they affect, putting the newer passage next to the
old, and scoring against the hand-written gold file. Then two real amendments end to end
(skipped when corpus/pdfs/ hasn't been downloaded)."""

from datetime import date
from pathlib import Path

import pytest

from regrag import amend, answer, clean, parse, structure
from regrag.amend import Change, Doc, Link, Links
from regrag.evals import Passage
from regrag.structure import Element

pytestmark = pytest.mark.anyio

PDFS = Path(__file__).parent.parent / "corpus" / "pdfs"
TITLE = "In the Food Safety and Standards (Licensing and Registration of Food Businesses)"


def text(*lines: str, page: int = 3) -> list[Element]:
    return [Element(page, "text", None, None, line) for line in lines]


def changes(*lines: str) -> list[tuple[str, str, list[str]]]:
    return [(c.clause, c.action, c.targets) for c in amend.parse("amd", text(*lines))]


def test_nested_instructions_take_their_parents_words() -> None:
    out = amend.parse(
        "amd",
        text(
            "1. (1) These regulations may be called the ... Amendment Regulations, 2026.",
            f"2. {TITLE} Regulations, 2011 (hereinafter referred to as the said regulations), in"
            " regulation 1.2, in sub-regulation 1.2.1, for clause 4, the following clause shall"
            " be substituted, namely:- ‘4. “Petty Food Business Operator” means (a) one who"
            " sells food himself;’;",
            "3. In the said regulations, in regulation 2.1,- (a) in sub-regulation 2.1.1,- (i) in"
            " clause (4), after the proviso, the following proviso shall be inserted, namely:-"
            " “Provided further that ...”; (b) for sub-regulation 2.1.7, the following shall be"
            " substituted, namely: - “2.1.7 Validity.- (1) A license shall be valid unless"
            " suspended. (2) In case of closure, the licence shall be surrendered.”",
            "G. KAMALA VARDHANA RAO, Chief Executive Officer [ADVT.-III/4/Exty./1/2026-27]",
        ),
    )
    assert [(c.clause, c.action, c.targets) for c in out] == [
        ("2", "substitute", ["1.2.1(4)"]),
        ("3(a)(i)", "insert", ["2.1.1(4)"]),
        ("3(b)", "substitute", ["2.1.7"]),  # the quoted (1), (2) number the new text
    ]
    assert out[2].where == "in regulation 2.1, for sub-regulation 2.1.7"
    assert out[2].text.startswith("2.1.7 Validity.- (1) A license") and "ADVT" not in out[2].text
    assert out[0].text.startswith("4. “Petty Food Business Operator”")


def test_a_lost_closing_quote_doesnt_hide_the_next_instruction() -> None:
    """claims-amd-1: the PDF has no closing quote after "Schedule – IIA."."""
    assert changes(
        "2. In the Food Safety and Standards (Advertising and Claims) Regulations, 2018,- (1) in"
        " regulation 7, after sub-regulation (2), the following sub-regulation shall be inserted,"
        " namely:- ―(2A) Claims for edible vegetable oils may be made as provided in Schedule –"
        " IIA. (2) in Schedule-I, in the table, against SI. No. 11, for the entries, in column"
        " (3), the entries ―Source‖ and ―Rich/High‖ shall respectively be substituted; (3) after"
        " Schedule – II, the following Schedule shall be inserted, namely:- ―SCHEDULE – IIA ...",
    ) == [
        ("2(1)", "insert", ["7(2)"]),
        ("2(2)", "substitute", ["Schedule I"]),
        ("2(3)", "insert", ["Schedule II"]),
    ]


def test_schedules_tables_and_reordered_locations() -> None:
    assert changes(
        "2. In the Food Safety and Standards (Packaging) Regulations, 2018,- (1) In sub-regulation"
        " (4) of regulation 4, in clause (a), after second proviso, the following proviso shall"
        " be inserted, namely:- “Provided further ...”; (2) in Schedule-II, in paragraph 1, in"
        " sub-paragraph (3), in the Table,- (A) against serial number 3, under column (3), for"
        " clause (iv), following shall be substituted, namely:- “(iv) Not recommended”. (B) in"
        " Schedule 2, in Annexure 3, for serial number 8 and entries relating thereto, the"
        " following shall be substituted, namely:- “8. Maintain daily records”;",
    ) == [
        ("2(1)", "insert", ["4(4)(a)"]),  # "(4) of regulation 4" reads "regulation 4, (4)"
        ("2(2)(A)", "substitute", ["Schedule II, 1(3)"]),  # no clauses inside a table
        ("2(2)(B)", "substitute", ["Annexure 3"]),  # the innermost schedule-like part
    ]


def test_ranges_lists_renumbering_and_words() -> None:
    out = amend.parse(
        "amd",
        text(
            "2. In the said regulations,- (a) in regulation2.3, in sub-regulation 2.3.2, for"
            " clauses (2) to (4), the following clause shall be substituted, namely:- “(2) ...”;"
            " (b) in regulation 2.4, in sub-regulation 2.4.6, clauses 6,7 and 8 shall be omitted;"
            " (c) in regulation 8, sub-regulation (1) (a) shall be renumbered as (1A) and after"
            " sub-regulation (1A) as so renumbered, the following sub-regulation shall be"
            " inserted, namely :- “(1B) The logos ...”; (d) in regulation 14, in sub-regulation"
            " (5), for the words “after issuance of letter”, the words “from the date of receipt”"
            " shall be substituted.",
        ),
    )
    assert [(c.clause, c.action, c.targets) for c in out] == [
        ("2(a)", "substitute", ["2.3.2(2)", "2.3.2(3)", "2.3.2(4)"]),
        ("2(b)", "omit", ["2.4.6(6)", "2.4.6(7)", "2.4.6(8)"]),
        ("2(c)", "insert", ["8(1)(a)"]),  # the clause as the original numbers it
        ("2(d)", "substitute", ["14(5)"]),
    ]
    assert out[3].text == "from the date of receipt" and out[1].text == ""


def test_a_number_after_a_word_isnt_a_label() -> None:
    """fpsfa-amd-84: "in column (3) against the Parameter" once opened a level "(3)"."""
    out = amend.parse(
        "amd",
        text(
            "2. In the said regulations, - (1) in regulation 2.2, in sub-regulation, 2.2.1, - (a)"
            " in clause 19, in the table, in serial number 1, for the entry in column (3) against"
            " the Parameter ‘Refractive Index at 50°C’, the entry “1.454-1.456” shall be"
            " substituted; (b) in clause 20, in the table, for the entry in column (2) against"
            " ‘Refractive Index at 40°C’, the entry “1.458-1.460” shall be substituted;"
        ),
    )
    assert [(c.clause, c.targets, c.serial) for c in out] == [
        ("2(1)(a)", ["2.2.1(19)"], "1"),
        ("2(1)(b)", ["2.2.1(20)"], None),
    ]
    assert out[0].about == ["Refractive Index at 50°C"]


def test_the_page_is_the_instructions() -> None:
    els = [
        Element(3, "text", None, None, "2. In the said regulations,-"),
        Element(4, "text", None, None, "(a) for sub-regulation (5), the following shall be"),
        Element(4, "text", None, None, "substituted, namely:- “(5) New text.”"),
    ]
    assert [(c.clause, c.page, c.targets) for c in amend.parse("amd", els)] == [
        ("2(a)", 4, ["(5)"])
    ]


# Linking.

ORIGINAL = [
    Element(4, "text", "2.1.7", None, "2.1.7 Validity and Renewal of Registration and License"),
    Element(4, "text", "2.1.7(1)", None, "(1) A license shall be valid for 1 to 5 years."),
    Element(5, "text", "2.1.7(2)", None, "(2) Renewal shall be applied for 30 days before."),
    Element(5, "text", "2.1.8", None, "2.1.8 Something else"),
]
NEW = (
    "2.1.7 Validity of Registration and License.- (1) A license and registration certificate"
    " granted under these regulations shall be valid and subsisting, unless otherwise suspended,"
    " cancelled or surrendered."
)
DOCS = {
    "amd": Doc("amendment", "licensing", "Licensing: amendment 4", "https://x/a.pdf",
               date(2026, 3, 10), date(2026, 3, 11)),
    "orig": Doc("regulation", "licensing"),
    "comp-dated": Doc("compendium", "licensing", consolidated_to=date(2026, 6, 1)),
    "comp-new": Doc("compendium", "licensing"),
    "comp-old": Doc("compendium", "licensing"),
}  # fmt: skip


def change(**kw) -> Change:
    base = {"amendment": "amd", "clause": "3(c)", "page": 4, "action": "substitute",
            "targets": ["2.1.7"], "where": "for sub-regulation 2.1.7", "text": NEW}  # fmt: skip
    return Change(**{**base, **kw})


def test_links_say_whether_each_compendium_has_the_change() -> None:
    new = [Element(6, "text", "2.1.7", None, NEW)]
    links = amend.link(
        [change()],
        DOCS,
        {"orig": ORIGINAL, "comp-dated": ORIGINAL, "comp-new": new, "comp-old": ORIGINAL},
    )
    by_doc = {lk.doc_id: lk for lk in links}
    assert by_doc["orig"].status == "amended" and (
        by_doc["orig"].page_start,
        by_doc["orig"].page_end,
    ) == (4, 5)
    assert by_doc["comp-dated"].status == "included"  # consolidated after the amendment
    assert by_doc["comp-dated"].by_text == "not_included"  # (its text alone says otherwise)
    assert by_doc["comp-new"].status == "included"  # no date: it prints the new text
    assert (
        by_doc["comp-old"].status == "not_included"
    )  # no date: it prints no more than the original
    assert all(lk.exact and lk.clause == "2.1.7" for lk in links)  # fmt: skip


def test_a_missing_clause_falls_back_to_its_ancestor_unless_thats_vague() -> None:
    [lk] = amend.link([change(targets=["2.1.7(9)"])], DOCS, {"orig": ORIGINAL})
    assert (lk.clause, lk.exact) == ("2.1.7", False)
    big = [Element(1 + i // 10, "text", f"Schedule IV, {i}", None, f"row {i}") for i in range(60)]
    assert amend.link([change(targets=["Schedule IV, 99(1)"])], DOCS, {"orig": big}) == []
    # a row change inside a whole schedule: only the elements that name the row
    rows = [Element(1, "text", "Schedule IV", None, "| 4. | Ochratoxin A | 20 |")] + big
    [lk] = amend.link(
        [change(targets=["Schedule IV"], serial="4", about=["Ochratoxin A"])], DOCS, {"orig": rows}
    )
    assert (lk.clause, lk.page_start, lk.page_end) == ("Schedule IV", 1, 1)


def test_a_serial_number_is_tried_as_a_clause() -> None:
    els = [Element(14, "heading", "Annexure 3, 8", None, "8. Maintain daily records")]
    [lk] = amend.link([change(targets=["Annexure 3"], serial="8")], DOCS, {"orig": els})
    assert (lk.clause, lk.exact) == ("Annexure 3, 8", True)


def passage(doc: str, clause: str | None, pages=(4, 4), content="text", cid=1) -> Passage:
    return Passage(doc, pages[0], pages[1], content, 0.5, clause, cid)


def link(doc="orig", clause="2.1.7", pages=(4, 5), status="amended", **kw) -> Link:
    return Link(change(**kw), doc, clause, True, *pages, status, None)  # type: ignore[arg-type]


def test_a_passage_is_affected_when_clauses_nest_and_pages_overlap() -> None:
    links = Links([link()], DOCS)
    assert links.affecting(passage("orig", "2.1.7(1)"))  # inside the changed clause
    assert not links.affecting(passage("orig", "2.1"))  # dotted numbers don't nest by prefix
    assert links.affecting(passage("orig", "2.1.7", pages=(5, 6)))
    assert not links.affecting(passage("orig", "2.1.8", pages=(5, 5)))
    assert not links.affecting(passage("orig", "2.1.7(1)", pages=(9, 9)))
    assert not links.affecting(passage("comp-new", "2.1.7"))
    assert not links.affecting(passage("orig", None))
    row = Links([link(serial="4", about=["Ochratoxin A"])], DOCS)
    assert row.affecting(passage("orig", "2.1.7", content="| 4. | Ochratoxin A | 5 |"))
    assert not row.affecting(passage("orig", "2.1.7", content="| 1. | Patulin | 50 |"))


def test_superseding_needs_the_change_in_force_and_not_printed() -> None:
    links = Links([link(), link("comp-dated", status="included")], DOCS)
    assert links.superseding(passage("orig", "2.1.7"), date(2026, 11, 19))
    assert not links.superseding(passage("orig", "2.1.7"), date(2026, 3, 1))  # not yet in force
    assert not links.superseding(passage("comp-dated", "2.1.7"), date(2026, 11, 19))


def test_notes_say_what_changed_and_from_when() -> None:
    links = Links([link()], DOCS)
    [note] = links.notes(2, passage("orig", "2.1.7"), date(2026, 11, 19))
    assert note.line() == (
        "[2] changed by Licensing: amendment 4 (notified 2026-03-10, in force 2026-03-11):"
        " substituted 2.1.7 (for sub-regulation 2.1.7)"
    )
    assert note.link == "https://x/a.pdf#page=4" and note.text.startswith("2.1.7 Validity")
    [early] = links.notes(2, passage("orig", "2.1.7"), date(2026, 3, 1))
    assert early.line().endswith(
        "Not in force until 2026-03-11: until then the earlier text applies"
    )


class FakeSearch:
    name, config = "idx-hybrid", {"index": "idx"}

    def __init__(self, passages: list[Passage]) -> None:
        self.passages = passages

    async def search(self, question: str, k: int) -> list[Passage]:
        return self.passages[:k]


async def test_amending_puts_the_newer_passage_after_the_old_one() -> None:
    old = passage("orig", "2.1.7", cid=1)
    other = [passage("x", None, cid=i) for i in (2, 3, 4)]
    newer = Passage("amd", 4, 4, f"3. ... (c) for sub-regulation 2.1.7 ... {NEW}", 0.1, "3(c)", 9)
    preamble = Passage("amd", 1, 4, "Whereas the draft ...", 0.1, None, 8)
    chunks = {p.chunk_id: p for p in [old, *other, newer, preamble]}
    am = amend.Amending(
        FakeSearch([old, *other, newer]), Links([link()], DOCS), chunks, date(2026, 11, 19)
    )
    out = await am.search("how long is a licence valid?", 4)
    assert [p.chunk_id for p in out] == [1, 9, 2, 3]  # right after it; cut back to 4
    assert out[1].score == old.score
    assert am.added == [1] and am.config["as_of"] == "2026-11-19" and am.name == "idx-hybrid-am"
    assert out[1].newer_of == 1
    am.displace = False  # the answer step: on top of the 4
    assert [p.chunk_id for p in await am.search("q", 4)] == [1, 9, 2, 3, 4]


def test_the_answer_step_counts_only_chosen_passages() -> None:
    p = [passage("x", None, cid=i) for i in (1, 2, 3)]
    newer = Passage("amd", 4, 4, "new", 0.5, "3(c)", 9, newer_of=1)
    assert [q.chunk_id for q in answer.take([p[0], newer, p[1], p[2]], 2)] == [1, 9, 2]
    assert [q.chunk_id for q in answer.take([p[0], p[1], newer, p[2]], 2)] == [1, 2, 9]
    assert [q.chunk_id for q in answer.take(p, 5)] == [1, 2, 3]


def test_gold_scoring_accepts_a_deeper_clause_not_a_shallower_one() -> None:
    read = [
        change(clause="2", targets=["Schedule II, 1(3)(iv)"]),
        change(clause="3", targets=["5"]),
        change(clause="4", action="omit", targets=["Annexure 3"], serial="8"),
    ]
    gold = {"amd": [
        {"at": "2", "action": "substitute", "target": "Schedule II, 1(3)"},
        {"at": "3", "action": "substitute", "target": "5(3)"},
        {"at": "4", "action": "omit", "target": "Annexure 3, 8"},
    ]}  # fmt: skip
    result = amend.check(read, gold)
    assert result["recall"] == pytest.approx(2 / 3) and result["precision"] == pytest.approx(2 / 3)
    assert result["missed"] == ["amd 3: substitute 5(3)"]
    assert result["extra"] == ["amd: substitute 5"]


def test_the_gold_file_loads() -> None:
    gold = amend.load_gold()
    assert len(gold) == 19 and gold["labelling-amd-4"][0]["target"] == "Schedule II, 2.2"


# Real amendments, parsed as `regrag parse` does, scored against the gold file.


def _real(doc_id: str) -> list[Element]:
    path = PDFS / f"{doc_id}.pdf"
    if not path.exists():
        pytest.skip(f"{path} isn't downloaded (corpus/download.py)")
    with parse.pymupdf.open(path) as doc:
        count = doc.page_count
    pages = parse.parse_pages(str(path), 1, count)
    clean.finish(pages)
    return structure.build("amendment", [(p.number, p.blocks) for p in pages]).elements


@pytest.mark.parametrize("doc_id", ["labelling-amd-5", "claims-amd-1"])
def test_real_amendments_match_the_gold_file(doc_id: str) -> None:
    read = amend.parse(doc_id, _real(doc_id))
    result = amend.check(read, {doc_id: amend.load_gold()[doc_id]})
    assert (result["recall"], result["precision"]) == (1.0, 1.0), result
