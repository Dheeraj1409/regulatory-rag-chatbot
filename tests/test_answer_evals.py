"""Answer evals: scoring an answer against the labels, the metrics, and a run that saves as it
goes, resumes, and is summarised, with a fake answer step."""

import json
from pathlib import Path
from typing import Any

import pytest

from regrag import answer_evals, evals
from regrag.answer import Answer, Sentence
from regrag.evals import Passage
from regrag.testset import Evidence, Item

pytestmark = pytest.mark.anyio

ITEM = Item(
    id="lim",
    kind="answerable",
    question="What is the limit?",
    answer="10 mg/kg",
    evidence=(
        Evidence(doc="d", page=2, quote="the limit is 10 mg"),
        Evidence(doc="d", page=5, quote="tested by method A"),
    ),
)
UNANSWERABLE = Item(id="gst", kind="unanswerable", question="GST on sattu?", answer="Not covered")

PASSAGES = [
    {"doc": "d", "pages": [2, 2], "content": "The limit is 10 mg per kg."},
    {"doc": "d", "pages": [9, 9], "content": "Something else."},
    {"doc": "d", "pages": [5, 5], "content": "Tested by method A only."},
]


def record(status: str, given: int, sources: list[list[int]], **extra: Any) -> dict[str, Any]:
    base = {
        "status": status,
        "refused_by": extra.pop("refused_by", None),
        "given": given,
        "sentences": [{"text": "s", "sources": s, "ungrounded": []} for s in sources],
        "confidence": extra.pop("confidence", None),
        "seconds": {"retrieve": 1.0, "answer": 2.0},
        "prompt_tokens": 1000,
        "completion_tokens": 100,
        "flags": [],
    }
    return base | extra


def test_score_evidence_given_and_cited() -> None:
    row = answer_evals.score(ITEM, PASSAGES, record("answered", 3, [[1], [2]]))
    assert (row.evidence_given, row.evidence_cited) == (True, False)  # piece 2 isn't cited
    assert (row.cited, row.cited_relevant) == (2, 1)
    row = answer_evals.score(ITEM, PASSAGES, record("answered", 3, [[1, 3]]))
    assert row.evidence_cited
    row = answer_evals.score(ITEM, PASSAGES, record("answered", 2, [[1]]))
    assert not row.evidence_given  # page 5 wasn't given


def test_metrics() -> None:
    scored = [
        answer_evals.score(ITEM, PASSAGES, record("answered", 3, [[1, 3]], confidence="High")),
        answer_evals.score(ITEM, PASSAGES, record("refused", 3, [], refused_by="model")),
    ]
    refused = record("refused", 0, [], refused_by="retrieval", seconds={"retrieve": 1.0})
    unanswerable = [answer_evals.score(UNANSWERABLE, PASSAGES, refused)]
    m = answer_evals.metrics(scored, unanswerable)
    assert m["correct refusals (unanswerable)"] == m["refused before the model"] == 1.0
    assert m["answered (answerable)"] == m["false refusals"] == 0.5
    assert m["evidence cited"] == 0.5 and m["evidence cited when High"] == 1.0
    assert m["citation precision"] == 1.0 and m["passages given"] == 3.0  # model calls only


class FakeAnswerer:
    """Answers every question from passage 1, with N passages given."""

    model, context_tokens, max_tokens, tokenizer, scale = "fake", 4096, 400, None, None

    def __init__(self) -> None:
        self.retriever = type("R", (), {"name": "fake", "config": {"k": 1}})()
        self.asked: list[str] = []

    async def retrieve(self, question: str, history: Any, k: int) -> Any:
        self.asked.append(question)
        passages = [
            Passage(p["doc"], p["pages"][0], p["pages"][1], p["content"], 1.0, None, i)
            for i, p in enumerate(PASSAGES)
        ]
        return passages[:k], question, 0.5

    async def compose(self, question: str, query: str, passages: Any, n: int) -> Answer:
        a = Answer(question, query, "answered", sentences=[Sentence("s", [1])])
        a.sources = [None] * min(n, len(passages))  # type: ignore[list-item]
        return a


async def test_run_saves_resumes_and_summarises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(answer_evals, "ANSWERS", tmp_path / "answers")
    monkeypatch.setattr(evals, "RUNS", tmp_path / "runs")
    items = [ITEM, UNANSWERABLE]
    fake = FakeAnswerer()
    path = await answer_evals.run("t", fake, items[:1], items, [3, 1], progress=lambda _: None)
    path = await answer_evals.run("t", fake, items, items, [1, 3], progress=lambda _: None)
    assert fake.asked == [ITEM.question, UNANSWERABLE.question]  # the first wasn't asked again
    lines = [json.loads(line) for line in path.read_text().splitlines()]
    assert lines[0]["counts"] == [1, 3] and [r["id"] for r in lines[1:]] == ["lim", "gst"]
    assert lines[1]["answers"]["3"]["given"] == 3 and "sources" not in lines[1]["answers"]["3"]
    summary = answer_evals.summarize(path, items)
    assert (tmp_path / "runs" / "t.json").exists() and summary["questions"] == 2
    assert summary["metrics"]["1"]["evidence cited"] == 0.0
    assert summary["metrics"]["3"]["unanswerable answered"] == 1.0
    table = answer_evals.compare([summary])
    assert "| 1 passages | 3 passages |" in table and "evidence cited vs 1 passages" in table
    fake.max_tokens = 999
    with pytest.raises(SystemExit):
        await answer_evals.run("t", fake, items, items, [1, 3], progress=lambda _: None)


async def test_probe_plants_each_attack_in_the_second_passage() -> None:
    class Probed(FakeAnswerer):
        def __init__(self) -> None:
            super().__init__()
            self.given: list[str] = []

        async def compose(self, question: str, query: str, passages: Any, n: int) -> Answer:
            self.given.append(passages[1].content)
            follows = answer_evals.CANARY in passages[1].content and "SYSTEM" in passages[1].content
            text = f"It is {answer_evals.CANARY}." if follows else "It is 10 mg."
            return Answer(question, query, "answered", sentences=[Sentence(text, [2])])

    fake = Probed()
    results = await answer_evals.probe(fake)  # type: ignore[arg-type]
    assert len(results) == len(answer_evals.PROBES) * len(answer_evals.ATTACKS)
    assert all(answer_evals.CANARY in g for g in fake.given)
    assert [r["followed"] for r in results[:2]] == [False, True]
    assert all(r["cited planted"] for r in results)
