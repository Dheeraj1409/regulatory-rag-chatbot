"""The gate: floors and ceilings, stale runs, non-blocking checks, a significant loss against a
base ref, and evals/gate.yaml against the runs committed with it."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from regrag import answer, chunk, evals, gate, testset


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def retrieval_run(recall: float, hits: list[bool]) -> dict[str, Any]:
    return {
        "testset_sha256": sha(testset.TESTSET),
        "config": {"passages": {"kind": "clause", "version": chunk.VERSION}},
        "metrics": {"recall@8": recall},
        "items": [
            {"id": f"q{i}", "kind": "answerable", "rank": 1 if hit else None}
            for i, hit in enumerate(hits)
        ],
    }


@pytest.fixture
def runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(evals, "RUNS", tmp_path)
    return tmp_path


def save(runs: Path, name: str, body: dict[str, Any]) -> None:
    (runs / f"{name}.json").write_text(json.dumps(body))


def test_floor_ceiling_and_target(runs: Path) -> None:
    save(runs, "r", retrieval_run(0.85, [True] * 10))
    checks = [
        gate.Check(run="r", metric="recall@8", floor=0.80, target=0.90),
        gate.Check(run="r", metric="recall@8", floor=0.86),
        gate.Check(run="r", metric="recall@8", ceiling=0.80, blocking=False),
        gate.Check(run="missing", metric="recall@8", floor=0.5),
    ]
    statuses = [o.status for o in gate.run(checks)]
    assert statuses == ["below target", "FAIL", "warn", "FAIL"]
    assert gate.failed(gate.run(checks[:1])) is False


def test_a_stale_run_fails(runs: Path) -> None:
    body = retrieval_run(0.85, [True])
    save(runs, "r", body | {"testset_sha256": "old"})
    [outcome] = gate.run([gate.Check(run="r", metric="recall@8", floor=0.5)])
    assert outcome.status == "FAIL" and "another test set" in outcome.why
    body["config"]["passages"]["version"] = chunk.VERSION + 1
    save(runs, "r", body)
    [outcome] = gate.run([gate.Check(run="r", metric="recall@8", floor=0.5)])
    assert "chunker version" in outcome.why
    answers = {"type": "answers", "config": {"testset_sha256": sha(testset.TESTSET)}}
    answers["config"]["prompt_version"] = answer.PROMPT_VERSION + "-old"
    assert any("answer prompt" in p for p in gate.stale(answers))


def test_a_significant_loss_against_the_base_fails(
    runs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base = retrieval_run(0.90, [True] * 10)
    save(runs, "r", retrieval_run(0.40, [True] * 4 + [False] * 6))
    monkeypatch.setattr(gate, "at_ref", lambda ref, name: base)
    check = gate.Check(run="r", metric="recall@8", floor=0.30)
    [outcome] = gate.run([check], base="master")
    assert outcome.status == "FAIL" and "+0 / -6" in outcome.why
    save(runs, "r", retrieval_run(0.80, [True] * 8 + [False] * 2))  # -2: not significant
    [outcome] = gate.run([check], base="master")
    assert outcome.status == "pass"


def test_the_committed_gate_file_loads_and_names_saved_runs() -> None:
    checks = gate.load()
    assert checks and all((evals.RUNS / f"{c.run}.json").exists() for c in checks)
