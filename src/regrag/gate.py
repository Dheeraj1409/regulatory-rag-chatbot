"""The gate: `regrag gate` holds the saved eval runs (evals/runs/) to the floors in
evals/gate.yaml, and fails (exit 1) when a change made them worse. It reads files only: no
model, no Postgres, so it runs in CI in a second. The evals themselves run where the models are
(hours on this laptop's CPU; minutes with a hosted model), and their runs are committed with the
change, like a lock file.

A check fails when:
- its run is missing, or stale: made with another test set, answer prompt, judge prompt,
  chunker or probe set than the code and files now have. A change to any of those must come
  with fresh runs. A prompt's version is a constant, and tests/test_versions.py pins each
  prompt's hash, so a changed prompt can't keep its old version.
- its metric is past the floor (or ceiling). A floor sits a few points under the current
  result: room for a question or two of noise, not for a real drop.
- with --base REF (CI passes the target branch): the run changed since REF and lost
  significantly more questions than it gained (paired sign test, p < 0.05), even above the
  floor.
Targets are the spec's v1 numbers: reported, never blocking (most aren't met yet). A check with
`blocking: false` is reported only: the judge's metrics, until the judge agrees with the hand
labels.
"""

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, model_validator

from regrag import answer, answer_evals, chunk, evals, injection, judge, testset

GATE = Path("evals/gate.yaml")
P_BLOCK = 0.05


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run: str  # a name in evals/runs/
    metric: str
    passages: int | None = None  # answer runs: the passage count
    floor: float | None = None  # fail below
    ceiling: float | None = None  # fail above
    target: float | None = None  # the spec's, same direction as the floor or ceiling
    blocking: bool = True
    note: str | None = None

    @model_validator(mode="after")
    def _one_bound(self) -> "Check":
        if (self.floor is None) == (self.ceiling is None):
            raise ValueError(f"{self.metric}: give a floor or a ceiling")
        return self

    @property
    def label(self) -> str:
        return f"{self.run}" + (f" ({self.passages} p)" if self.passages else "")


def load(path: Path = GATE) -> list[Check]:
    return [Check.model_validate(c) for c in yaml.safe_load(path.read_text())["checks"]]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stale(run: dict[str, Any]) -> list[str]:
    """Why RUN no longer measures the code and files as they are now ([] = it does)."""
    out = []
    kind = run.get("type", "retrieval")
    config = run.get("config", {})
    sha = run.get("testset_sha256") or config.get("testset_sha256")
    if kind not in ("injection", "review") and sha != _sha(testset.TESTSET):
        out.append("made with another test set")
    retrieval = config.get("retrieval", config) if kind in ("answers", "retrieval") else {}
    passages = retrieval.get("passages")
    if isinstance(passages, dict) and passages.get("version") != chunk.VERSION:
        out.append(f"chunker version {passages.get('version')}, now {chunk.VERSION}")
    if kind in ("answers", "injection") and config.get("prompt_version") != answer.PROMPT_VERSION:
        out.append(f"answer prompt {config.get('prompt_version')}, now {answer.PROMPT_VERSION}")
    if kind == "judgments":
        if config.get("judge_version") != judge.JUDGE_VERSION:
            out.append(f"judge prompt {config.get('judge_version')}, now {judge.JUDGE_VERSION}")
        answers = Path(config.get("answers", ""))
        if not answers.exists() or _sha(answers) != config.get("answers_sha256"):
            out.append("its answers file changed since it was judged")
    if kind == "injection" and config.get("injections_sha256") != _sha(injection.INJECTIONS):
        out.append("made with another probe set")
    if kind == "review":
        answers, labels = Path(config.get("answers", "")), Path(config.get("labels", ""))
        if not answers.exists() or _sha(answers) != config.get("answers_sha256"):
            out.append("its answers file changed since it was labelled")
        if not labels.exists() or _sha(labels) != config.get("labels_sha256"):
            out.append("the labels changed: run `regrag review agree`")
    return out


def value(run: dict[str, Any], check: Check) -> float | None:
    metrics = run["metrics"]
    if run.get("type") == "answers":
        metrics = metrics[str(check.passages)]
    if check.metric not in metrics:
        raise SystemExit(f"{check.run} has no metric {check.metric!r}")
    return metrics[check.metric]


def paired(base: dict[str, Any], run: dict[str, Any], check: Check) -> tuple[int, int] | None:
    """Questions RUN got right that BASE didn't, and the other way round, by the run's per
    question outcome: found in the top 8, evidence cited, or judged correct."""
    kind = run.get("type", "retrieval")
    if kind == "retrieval":
        return evals.paired(base, run, 8)
    if kind == "answers":
        n = str(check.passages)
        return answer_evals._paired(base["rows"][n], run["rows"][n])
    if kind == "judgments":
        a = {r["id"]: r["correct"] == "correct" for r in base["rows"]}
        b = {r["id"]: r["correct"] == "correct" for r in run["rows"]}
        both = a.keys() & b.keys()
        return sum(b[i] and not a[i] for i in both), sum(a[i] and not b[i] for i in both)
    return None


def at_ref(ref: str, name: str) -> dict[str, Any] | None:
    """Run NAME as committed at git REF; None if it isn't there."""
    try:
        text = subprocess.run(
            ["git", "show", f"{ref}:{evals.RUNS / name}.json"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return json.loads(text)


Status = Literal["pass", "below target", "FAIL", "warn"]


@dataclass
class Outcome:
    check: Check
    value: float | None
    status: Status
    why: str


def run(checks: list[Check], base: str | None = None) -> list[Outcome]:
    out = []
    for check in checks:
        path = evals.RUNS / f"{check.run}.json"
        fail: Status = "FAIL" if check.blocking else "warn"
        if not path.exists():
            out.append(Outcome(check, None, fail, "no such run"))
            continue
        current = json.loads(path.read_text())
        if problems := stale(current):
            out.append(Outcome(check, value(current, check), fail, "stale: " + "; ".join(problems)))
            continue
        v = value(current, check)
        if v is None:
            out.append(Outcome(check, None, fail, "nothing to measure"))
            continue
        low = check.floor is not None
        bound = check.floor if low else check.ceiling
        assert bound is not None
        if (v < bound) if low else (v > bound):
            word = "floor" if low else "ceiling"
            out.append(Outcome(check, v, fail, f"past the {word} ({_fmt(check, bound)})"))
            continue
        if base and (old := at_ref(base, check.run)) and old != current:
            if (pair := paired(old, current, check)) is not None:
                gained, lost = pair
                p = evals.sign_test(gained, lost)
                if lost > gained and p < P_BLOCK:
                    why = f"vs {base}: +{gained} / -{lost} questions (p = {p:.3f})"
                    out.append(Outcome(check, v, fail, why))
                    continue
        met = check.target is None or ((v >= check.target) if low else (v <= check.target))
        out.append(Outcome(check, v, "pass" if met else "below target", ""))
    return out


def _fmt(check: Check, v: float | None) -> str:
    if v is None:
        return "-"
    if "kappa" in check.metric:
        return f"{v:.2f}"
    if "seconds" in check.metric:
        return f"{v:.1f} s"
    if check.metric.startswith("rupees"):
        return f"₹{v:.2f}"
    if v > 1 or check.metric.endswith("succeeded"):
        return f"{v:g}"
    return f"{v:.0%}"


def table(outcomes: list[Outcome]) -> str:
    lines = [
        "| run | metric | now | floor / ceiling | spec target | status |",
        "|---|---|---|---|---|---|",
    ]
    for o in outcomes:
        c = o.check
        bound = f"≥ {_fmt(c, c.floor)}" if c.floor is not None else f"≤ {_fmt(c, c.ceiling)}"
        target = "-" if c.target is None else _fmt(c, c.target)
        status = o.status + (f": {o.why}" if o.why else "")
        lines.append(
            f"| {c.label} | {c.metric} | {_fmt(c, o.value)} | {bound} | {target} | {status} |"
        )
    return "\n".join(lines)


def failed(outcomes: list[Outcome]) -> bool:
    return any(o.status == "FAIL" for o in outcomes)
