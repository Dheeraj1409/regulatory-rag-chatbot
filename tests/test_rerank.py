import pytest

from regrag import rerank
from regrag.evals import Passage

pytestmark = pytest.mark.anyio


def passage(cid: int, score: float = 0.0) -> Passage:
    return Passage("doc", 1, 1, f"text {cid}", score, None, cid)


class FakeEncoder:
    """Scores a text by the number in it: chunk 3 beats chunk 1."""

    name, model_id = "fake", "fake/model"

    def __init__(self) -> None:
        self.calls: list[tuple[str, list[str]]] = []

    async def score(self, query: str, texts: list[str]) -> list[float]:
        self.calls.append((query, list(texts)))
        return [float(t.split()[-1]) for t in texts]


class FakeSearch:
    name, config = "idx-hybrid", {"index": "idx"}

    def __init__(self, n: int) -> None:
        self.n = n

    async def search(self, question: str, k: int) -> list[Passage]:
        return [passage(i) for i in range(1, self.n + 1)][:k]


class FakeRewriting(FakeSearch):
    async def search_turn(self, question, history, k):
        return await self.search(question, k), [question, "the rewrite"]


def test_reorder_sorts_the_head_and_keeps_the_tail():
    out = rerank.reorder([passage(i) for i in (1, 2, 3, 4)], [0.1, 0.9, 0.5], 3)
    assert [p.chunk_id for p in out] == [2, 3, 1, 4]
    assert [p.score for p in out[:3]] == [0.9, 0.5, 0.1]


def test_reorder_ties_keep_search_order():
    out = rerank.reorder([passage(i) for i in (1, 2, 3)], [0.5, 0.5, 0.5], 3)
    assert [p.chunk_id for p in out] == [1, 2, 3]


async def test_reranking_rescores_only_the_candidates():
    encoder = FakeEncoder()
    texts = {i: f"title\nchunk {i}" for i in range(1, 7)}
    rr = rerank.Reranking(FakeSearch(6), encoder, texts, candidates=4)  # type: ignore[arg-type]
    out = await rr.search("q", 6)
    assert [p.chunk_id for p in out] == [4, 3, 2, 1, 5, 6]
    assert encoder.calls == [("q", [texts[i] for i in (1, 2, 3, 4)])]
    assert rr.name == "idx-hybrid-rr-fake"
    assert rr.config == {"index": "idx", "rerank": "fake/model", "candidates": 4}
    assert len(rr.timings["rerank"]) == 1


async def test_reranking_scores_against_the_rewrite():
    encoder = FakeEncoder()
    rr = rerank.Reranking(FakeRewriting(3), encoder, {i: str(i) for i in (1, 2, 3)})  # type: ignore[arg-type]
    passages, queries = await rr.search_turn("and for milk?", ["what is the limit?"], 2)
    assert queries == ["and for milk?", "the rewrite"]
    assert encoder.calls[0][0] == "the rewrite"
    assert [p.chunk_id for p in passages] == [3, 2]
