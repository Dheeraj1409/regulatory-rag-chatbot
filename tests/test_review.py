"""The hand check: the sample, the labels file kept across re-runs, kappa, and agreement counting
only the judge's own verdicts."""

import json
from pathlib import Path

import pytest

from regrag import review
from regrag.testset import Evidence, Item

ITEMS = [
    Item(
        id=f"q{n}",
        kind="answerable",
        question=f"Question {n}?",
        answer="Yes.",
        evidence=(Evidence(doc="d", page=1, quote="quoted words here"),),
    )
    for n in range(6)
]


def answers_file(tmp_path: Path) -> Path:
    lines = [{"type": "config", "counts": [3]}]
    for n, item in enumerate(ITEMS):
        status = "refused" if n == 0 else "answered"
        sentences = [{"text": "Yes.", "sources": [1]}] if status == "answered" else []
        a = {"status": status, "given": 3, "sentences": sentences}
        passage = {"doc": "d", "pages": [1, 1], "clause": "1", "heading": None, "content": "x"}
        lines.append(
            {"id": item.id, "query": item.question, "passages": [passage] * 3, "answers": {"3": a}}
        )
    path = tmp_path / "answers.jsonl"
    path.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    return path


def test_sample_takes_answers_only_and_is_seeded(tmp_path: Path) -> None:
    path = answers_file(tmp_path)
    ids = review.sample(path, 3, size=3)
    assert len(ids) == 3 and "q0" not in ids  # q0 was refused
    assert ids == review.sample(path, 3, size=3)


def test_write_keeps_labels_and_load_checks_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(review, "REVIEW", tmp_path / "review")
    path = answers_file(tmp_path)
    md, labels = review.write(["q1", "q2"], path, 3, ITEMS)
    assert "## 1. q1" in md.read_text() and '<passage n="3">' in md.read_text()
    text = labels.read_text().replace("correct: null", "correct: partial", 1)
    labels.write_text(text)
    review.write(["q1", "q2"], path, 3, ITEMS)  # again: the label stays
    entries = review.load(labels)
    assert [e["correct"] for e in entries] == ["partial", None]
    labels.write_text(labels.read_text().replace("partial", "maybe"))
    with pytest.raises(ValueError):
        review.load(labels)


def test_kappa() -> None:
    assert review.kappa([(True, True), (False, False)]) == 1.0
    # agreeing only as often as the two rates give by chance: 0
    assert review.kappa([(True, True), (True, False), (False, True), (False, False)]) == 0.0
    assert review.kappa([(True, True)]) is None  # one class only: undefined


def test_agreement_counts_only_the_judges_verdicts() -> None:
    labels = [
        {
            "id": "q1",
            "correct": "correct",
            "sentences": ["supported", "unsupported"],
            "relevant": [True, False, True],
        },
    ]
    judged = {
        "q1": {
            "correct": {"by": "judge", "verdict": "partial"},
            "support": [
                {"by": "judge", "verdict": "supported"},
                {"by": "code", "verdict": "unsupported"},
            ],
            "relevant": [
                {"by": "labels", "verdict": "relevant"},
                {"by": "judge", "verdict": "relevant"},
                {"by": "judge", "verdict": None},  # a failed call
            ],
        }
    }
    result = review.agreement(labels, judged)
    assert result["correct"]["n"] == 1 and result["correct"]["agree"] == 0.0
    assert result["supported"]["n"] == 1 and result["supported"]["agree"] == 1.0
    assert result["relevant"]["n"] == 1 and result["relevant"]["agree"] == 0.0
    measured = review.measured(labels, judged)
    assert measured["correct"]["labels"] == 1.0 and measured["correct"]["judge"] == 0.0
    assert measured["precision@3"]["labels"] == pytest.approx(2 / 3)
