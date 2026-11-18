"""Retrieval evals: scoring a question's passages against its labels, the metrics, the page BM25
baseline and the comparison table. No database: passages are made up."""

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
    def result(rank: int | None, found: list[int | None], top3: int) -> evals.Result:
        return evals.Result("q", "answerable", [], "claims", found, rank, None, False, top3, 0.0)

    results = [result(1, [1], 1), result(5, [2, 5], 2), result(None, [None, 3], 0)]
    m = evals.metrics(results)
    assert m["recall@1"] == pytest.approx(1 / 3)
    assert m["recall@5"] == m["recall@8"] == pytest.approx(2 / 3)
    assert m["evidence recall@8"] == pytest.approx(4 / 5)
    assert m["mrr"] == pytest.approx((1 + 1 / 5) / 3)
    assert m["precision@3"] == pytest.approx(3 / 9)
    assert "outdated in top 8" not in m  # no question has outdated places


async def test_page_bm25_ranks_the_page_with_the_question_words_first():
    retriever = evals.PageBM25(
        [
            ("claims-compendium", 9, "Protein: rich or high, 20 per cent of the RDA per 100 g"),
            ("labelling-compendium", 18, "Cereals containing gluten: wheat, rye, barley"),
            ("act-2006", 45, "Penalty for misbranded food: three lakh rupees"),
        ]
    )
    passages = await retriever.search("Is barley a gluten allergen?", 2)
    assert passages[0].doc_id == "labelling-compendium"
    assert all(p.score > 0 for p in passages)
    assert await retriever.search("the of and", 5) == []  # only stopwords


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
