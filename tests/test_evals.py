"""Retrieval evals: scoring a question's passages against its labels, the metrics, BM25 and the
comparison table. No database: passages are made up."""

import pytest

from regrag import evals, testset
from regrag.evals import Passage

pytestmark = pytest.mark.anyio

REGULATIONS = {"claims-compendium": "claims", "labelling-compendium": "labelling"}


def _item(*evidence: dict[str, object]) -> testset.Item:
    return testset.Item(
        id="q", kind="answerable", question="Can I say high protein?", answer="Yes.",
        evidence=tuple(testset.Evidence.model_validate(e) for e in evidence),
    )  # fmt: skip


PROTEIN = {"doc": "claims-compendium", "page": 9, "quote": "Rich / High | 20 per cent."}
PANEL = {"doc": "labelling-compendium", "page": 10, "quote": "(A) Protein (g);"}


def _passage(doc: str, page: int, content: str, score: float = 1.0) -> Passage:
    return Passage(doc, page, page, content, score)


def test_a_question_is_found_at_the_rank_of_its_last_piece_of_evidence():
    passages = [
        _passage("claims-2018", 25, "Protein | Source | 10 per cent."),
        _passage("labelling-compendium", 10, "(A) Protein (g); (B) Carbohydrate (g)"),
        _passage("claims-compendium", 9, "11. Protein | Rich / High | 20 per cent. of RDA"),
    ]
    result = evals.score(_item(PROTEIN, PANEL), passages, 0.01, REGULATIONS)
    assert result.found == [3, 2]
    assert result.rank == 3
    assert result.relevant_top3 == 2
    assert result.regulation == "claims"
    assert [t["holds"] for t in result.top] == [[], [1], [0]]


def test_a_missing_piece_means_the_question_isnt_found():
    passages = [_passage("claims-compendium", 9, "Rich / High | 20 per cent.")]
    result = evals.score(_item(PROTEIN, PANEL), passages, 0.01, REGULATIONS)
    assert result.found == [1, None]
    assert result.rank is None


def test_another_place_for_the_same_evidence_counts_and_outdated_text_is_noted():
    evidence = {
        **PROTEIN,
        "also": [{"doc": "claims-amd-3", "page": 12}],
        "outdated": [{"doc": "claims-2018", "page": 25, "quote": "10 per cent. of RDA"}],
    }
    passages = [
        _passage("claims-2018", 25, "Protein | Rich | 10 per cent. of RDA"),
        _passage("claims-amd-3", 12, "Protein | Rich / High | 20 per cent. of"),
    ]
    result = evals.score(_item(evidence), passages, 0.01, REGULATIONS)
    assert (result.rank, result.outdated, result.has_outdated) == (2, 1, True)


def test_metrics():
    def result(rank: int | None, found: list[int | None], top3: int, fits: int) -> evals.Result:
        return evals.Result(
            "q", "answerable", [], "claims", found, rank, None, False, top3, fits, 900, 0.0
        )

    results = [result(1, [1], 1, 3), result(5, [2, 5], 2, 4), result(None, [None, 3], 0, 9)]
    m = evals.metrics(results)
    assert m["recall@1"] == pytest.approx(1 / 3)
    assert m["recall@5"] == m["recall@8"] == pytest.approx(2 / 3)
    # The second question's last piece is 5th, but only 4 passages fit in the word budget.
    assert m["recall@2400 words"] == pytest.approx(1 / 3)
    assert m["evidence recall@8"] == pytest.approx(4 / 5)
    assert m["mrr"] == pytest.approx((1 + 1 / 5) / 3)
    assert m["precision@3"] == pytest.approx(3 / 9)
    assert m["words in top 8"] == 900
    assert "outdated in top 8" not in m  # no question has outdated places


def test_the_word_budget_counts_passages_from_the_top_until_it_is_spent():
    passages = [_passage("act-2006", n, "word " * 1000) for n in (1, 2, 3)]
    result = evals.score(_item(PROTEIN), passages, 0.01, REGULATIONS)
    assert (result.fits, result.words_top8) == (2, 3000)


async def test_bm25_ranks_the_passage_with_the_question_words_first():
    passages = [
        _passage("claims-compendium", 9, "Protein: rich or high, 20 per cent of the RDA per 100 g"),
        _passage("labelling-compendium", 18, "Cereals containing gluten: wheat, rye, barley"),
        _passage("act-2006", 45, "Penalty for misbranded food: three lakh rupees"),
    ]
    retriever = evals.BM25("test", {}, passages, [p.content for p in passages])
    found = await retriever.search("Is barley a gluten allergen?", 2)
    assert found[0].doc_id == "labelling-compendium"
    assert found[0].content == passages[1].content  # the passage, with its score
    assert all(p.score > 0 for p in found)
    assert await retriever.search("the of and", 5) == []  # only stopwords


async def test_bm25_searches_its_texts_and_returns_the_passages():
    """A table row that doesn't name its subject is found by the heading searched with it."""
    passages = [
        _passage("claims-compendium", 9, "| 11. | Protein | Rich / High | 20 per cent. |"),
        _passage("act-2006", 45, "Penalty for misbranded food: three lakh rupees"),
        _passage("labelling-compendium", 18, "Cereals containing gluten: wheat, rye, barley"),
    ]
    texts = ["Advertising and Claims\nNutrient Content Claim\n" + passages[0].content]
    texts += [p.content for p in passages[1:]]
    found = await evals.BM25("test", {}, passages, texts).search("nutrient content claim", 3)
    assert [p.doc_id for p in found] == ["claims-compendium"]
    assert found[0].content == passages[0].content  # without the heading


def test_compare_prints_runs_side_by_side():
    def run(name: str, recall: float) -> dict[str, object]:
        return {
            "name": name,
            "metrics": {"recall@8": recall, "mrr": 0.5},
            "seconds": {"p50": 0.001, "p95": 0.002},
            "groups": {"kind: hinglish": {"n": 20, "recall@8": recall / 2}},
        }

    table = evals.compare([run("pages-bm25", 0.66), run("hybrid", 0.9)])
    assert "| recall@8 | 66% | 90% |" in table
    assert "| mrr | 0.50 | 0.50 |" in table
    assert "| kind: hinglish (20) | 33% | 45% |" in table
    assert "| recall@8 | +0 / -0 (p = 1.00) |" in table  # no items saved in these runs


def test_paired_counts_questions_each_run_finds_that_the_other_doesnt():
    def run(*ranks: int | None) -> dict[str, object]:
        items = [
            {"id": f"q{n}", "kind": "answerable", "rank": r, "fits": 10}
            for n, r in enumerate(ranks)
        ]
        return {"items": [*items, {"id": "u", "kind": "unanswerable", "rank": None}]}

    base, new = run(1, 9, None, 3, 12), run(1, 2, 4, None, 9)
    assert evals.paired(base, new, 8) == (2, 1)  # q1 and q2 gained, q3 lost
    assert evals.paired(base, new, None) == (2, 1)  # within 10 passages: q2, q4 gained, q3 lost
    assert evals.sign_test(0, 0) == 1.0
    assert evals.sign_test(2, 1) == 1.0
    assert evals.sign_test(10, 0) == pytest.approx(2 / 1024)
