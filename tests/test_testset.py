"""The test set: its file format, the quote match, and the check against parsed documents (a
real Postgres in a throwaway database; skipped without one)."""

from collections import Counter
from collections.abc import AsyncIterator
from pathlib import Path

import psycopg
import pytest
from pydantic import ValidationError

from regrag import db, testset

ANSWERABLE = """
- id: claims-high-protein
  kind: answerable
  question: Can I write "high protein" on my pack?
  answer: Yes, at 20% of the RDA per 100 g.
  tags: [table]
  evidence:
    - doc: claims-compendium
      page: 9
      clause: Schedule I
      quote: "Protein | Rich / High | 20 per cent. of"
      also:
        - {doc: claims-amd-3, page: 12, clause: "6"}
        - {doc: claims-2018, page: 25}
"""


def _write(tmp_path: Path, entries: str) -> Path:
    path = tmp_path / "testset.yaml"
    path.write_text("items:\n" + entries)
    return path


def test_the_real_test_set_loads_with_the_spec_counts():
    items = testset.load()
    kinds = Counter(i.kind for i in items)
    assert dict(kinds) == testset.TARGETS


def test_hinglish_takes_answer_evidence_and_tags(tmp_path: Path):
    hinglish = """
- {id: hi-high-protein, kind: hinglish, of: claims-high-protein, tags: [short-form],
   question: "Kya main pack pe 'high protein' likh sakta hoon?"}
"""
    items = testset.load(_write(tmp_path, ANSWERABLE + hinglish))
    english, hindi = items
    assert hindi.answer == english.answer
    assert hindi.evidence == english.evidence
    assert hindi.tags == ("table", "short-form")


def test_followup_takes_its_item_and_has_a_history(tmp_path: Path):
    followup = """
- {id: fu-protein, kind: followup, of: claims-high-protein, after: [claims-high-protein],
   question: "And for fibre?"}
"""
    items = testset.load(_write(tmp_path, ANSWERABLE + followup))
    english, later = items
    assert later.evidence == english.evidence and later.answer == english.answer
    assert testset.history(later, items) == [english.question]
    assert testset.history(english, items) == []


def test_also_places_take_the_main_clause_and_quote_unless_given(tmp_path: Path):
    [item] = testset.load(_write(tmp_path, ANSWERABLE))
    main, amendment, original = item.evidence[0].places()
    assert (amendment.clause, amendment.quote) == ("6", main.quote)
    assert (original.clause, original.quote) == ("Schedule I", main.quote)


@pytest.mark.parametrize(
    ("entry", "error"),
    [
        (ANSWERABLE + ANSWERABLE, "duplicate id"),
        (ANSWERABLE.replace("[table]", "[tables]"), "unknown tags"),
        ("- {id: a, kind: answerable, question: 'What is it?', answer: x}", "needs evidence"),
        ("- {id: a, kind: unanswerable, question: 'What is GST?'}", "needs an answer"),
        (
            "- {id: a, kind: hinglish, of: x, question: 'Kya ye hai?', answer: x}",
            "takes its answer",
        ),
        ("- {id: a, kind: hinglish, of: nothing, question: 'Kya ye hai?'}", "must name"),
        ("- {id: a, kind: followup, of: x, question: 'And for fibre?'}", "has `after`"),
        (
            ANSWERABLE + "- {id: a, kind: followup, of: claims-high-protein, after: [gone],"
            " question: 'And for fibre?'}",
            "missing items",
        ),
        ("- {id: A_1, kind: unanswerable, question: 'What is GST?', answer: x}", "pattern"),
    ],
)
def test_broken_items_are_rejected(tmp_path: Path, entry: str, error: str):
    with pytest.raises((ValueError, ValidationError), match=error):
        testset.load(_write(tmp_path, entry))


def test_normalize_ignores_punctuation_case_and_table_pipes():
    assert testset.normalize("| (A) Protein | 10.8 g |") == "a protein 10 8 g"
    assert testset.normalize("“NOT FOR\nMEDICINAL  USE”") == "not for medicinal use"
    assert testset.normalize("≥10^8 CFU") == "10 8 cfu"


def test_a_passage_holds_evidence_from_its_document_on_its_pages_with_the_quote():
    place = testset.Place(doc="claims-compendium", page=9, quote="Rich / High | 20 per cent.")
    content = testset.normalize("| 11. | Protein | Rich / High | 20 per cent. of RDA |")
    assert testset.holds(place, "claims-compendium", 8, 9, content)
    assert not testset.holds(place, "claims-2018", 8, 9, content)  # another document
    assert not testset.holds(place, "claims-compendium", 10, 11, content)  # other pages
    assert not testset.holds(place, "claims-compendium", 9, 9, "protein source 10 per cent")


@pytest.fixture
async def conn(url: str) -> AsyncIterator[psycopg.AsyncConnection]:
    """Two documents: a compendium page with a clause, the original printing the same words, and
    a failed (scanned) notice page."""
    await db.migrate(url)
    conn = await db.connect(url)
    async with conn:
        for doc_id, doc_type in [
            ("lab-comp", "compendium"),
            ("lab-2020", "regulation"),
            ("notice", "notice"),
        ]:
            await conn.execute(
                "INSERT INTO documents (doc_id, doc_type, regulation, title, url, sha256, pages)"
                " VALUES (%s, %s, 'labelling', 't', 'u', 's', 2)",
                (doc_id, doc_type),
            )
        text = "(c) Size of the logo:\n| Upto 100 | 3 | 2.5 | 6 |"
        for doc_id, page, status, body in [
            ("lab-comp", 14, "ok", text),
            ("lab-2020", 34, "ok", text),
            ("notice", 1, "failed", ""),
        ]:
            await conn.execute(
                "INSERT INTO pages (doc_id, page, method, status, text, blocks, error)"
                " VALUES (%s, %s, 'text', %s, %s, '[]', %s)",
                (doc_id, page, status, body, "needs OCR" if status == "failed" else None),
            )
        for doc_id, page in [("lab-comp", 14), ("lab-2020", 34)]:
            await conn.execute(
                "INSERT INTO elements (doc_id, seq, page, kind, clause, text)"
                " VALUES (%s, 1, %s, 'text', '5(4)(c)', '(c) Size of the logo:'),"
                " (%s, 2, %s, 'table', '5(4)(c)', '| Upto 100 | 3 | 2.5 | 6 |')",
                (doc_id, page, doc_id, page),
            )
        yield conn


def _item(**place: object) -> testset.Item:
    evidence = {"doc": "lab-comp", "page": 14, "quote": "| Upto 100 | 3 | 2.5 | 6 |", **place}
    return testset.Item(
        id="logo", kind="answerable", question="How big is the logo?", answer="3 mm.",
        evidence=(testset.Evidence.model_validate(evidence),),
    )  # fmt: skip


async def _messages(conn: psycopg.AsyncConnection, item: testset.Item) -> list[tuple[str, str]]:
    return [(p.level, p.message) for p in await testset.check(conn, [item])]


@pytest.mark.anyio
async def test_check_passes_a_right_label_with_its_other_place(conn: psycopg.AsyncConnection):
    item = _item(clause="5(4)(c)", also=[{"doc": "lab-2020", "page": 34}])
    assert await _messages(conn, item) == []


@pytest.mark.anyio
async def test_check_warns_of_an_unlisted_page_with_the_same_words(conn: psycopg.AsyncConnection):
    [(level, message)] = await _messages(conn, _item(clause="5(4)(c)"))
    assert level == "warning" and "also on lab-2020 p34" in message
    item = _item(clause="5(4)(c)", outdated=[{"doc": "lab-2020", "page": 34}])
    assert await _messages(conn, item) == []  # listed as outdated: no warning


@pytest.mark.anyio
async def test_check_reports_wrong_labels(conn: psycopg.AsyncConnection):
    also = [{"doc": "lab-2020", "page": 34}]
    assert ("error", "no document lab-x") in await _messages(conn, _item(doc="lab-x", also=also))
    assert ("error", "no page lab-comp p2") in await _messages(conn, _item(page=2, also=also))
    wrong = await _messages(conn, _item(quote="| Upto 200 | 4 |", also=also))
    assert [level for level, _ in wrong] == ["error", "error"]  # neither page prints it
    assert "isn't on lab-comp p14" in wrong[0][1]
    clause = await _messages(conn, _item(clause="5(4)(d)", also=also))
    assert ("warning", "lab-comp p14: clause '5(4)(d)', structure '5(4)(c)'") in clause


@pytest.mark.anyio
async def test_a_page_waiting_for_ocr_leaves_its_item_pending(conn: psycopg.AsyncConnection):
    item = _item(doc="notice", page=1, quote="discontinue the usage")
    problems = await testset.check(conn, [item])
    assert [(p.level, p.item) for p in problems] == [("pending", "logo")]
    hinglish = testset.Item(id="hi-logo", kind="hinglish", of="logo", question="Logo kitna bada?")
    assert testset.pending_items([item, hinglish], problems) == {"logo", "hi-logo"}
