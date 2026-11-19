"""The hand check: 30 answers labelled by a person, to measure the judge against.

`regrag review sample` draws the 30 (seeded, from the answers the system gave rather than
refused: a refusal is scored by code) and writes two files to evals/review/:
- NAME.md, the sheet to read: each question, the reference answer, the answer's sentences with
  the passages they cite, and the top 3 passages in full. The judge's verdicts aren't on it, so
  they can't sway the labels.
- NAME.yaml, the labels to fill in: per answer, correct / partial / incorrect; per sentence,
  supported / partial / unsupported; per top-3 passage, relevant or not. `by` says who labelled
  it. Re-running `sample` keeps the labels already written.

`regrag review agree` then sets the labels beside the judge's verdicts: per task, how often
they agree and Cohen's kappa (agreement beyond what chance gives at those rates; 0 = chance,
1 = always), and each metric as the labels measure it and as the judge does, on the same 30.
"""

import hashlib
import json
import random
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

from regrag import evals, judge
from regrag.testset import Item

REVIEW = Path("evals/review")
SIZE = 30
SEED = 11

CORRECT = judge.CORRECTNESS
SUPPORT = judge.SUPPORT


def answers_at(path: Path, count: int) -> dict[str, dict[str, Any]]:
    return {(line := json.loads(raw))["id"]: line for raw in path.read_text().splitlines()[1:]}


def sample(path: Path, count: int, size: int = SIZE, seed: int = SEED) -> list[str]:
    """SIZE ids of questions answered (not refused, not failed) with COUNT passages."""
    lines = answers_at(path, count)
    answered = sorted(
        i for i, line in lines.items() if line["answers"][str(count)]["status"] == "answered"
    )
    return sorted(random.Random(seed).sample(answered, min(size, len(answered))))


def sheet(ids: Sequence[str], path: Path, count: int, items: list[Item]) -> str:
    """The Markdown sheet a person reads to label the sample."""
    lines = answers_at(path, count)
    by_id = {i.id: i for i in items}
    out = [
        f"# Hand check: {path.stem}, {count} passages",
        "",
        f"{len(ids)} answers. Label them in `{path.stem}.yaml` (same folder): `correct` (correct /"
        " partial / incorrect, against the reference answer), `sentences` (supported / partial /"
        " unsupported, each against the passages it cites only), `relevant` (true / false, each"
        " of the top 3 passages: does it state something a correct answer uses?).",
        "",
    ]
    for n, item_id in enumerate(ids, 1):
        item, line = by_id[item_id], lines[item_id]
        a = line["answers"][str(count)]
        out += [f"## {n}. {item_id} ({item.kind})", "", f"**Question:** {item.question}"]
        if judge.intended(item, by_id) != item.question:
            out.append(f"**Meant:** {judge.intended(item, by_id)}")
        if line["query"] != item.question:
            out.append(f"**Searched as:** {line['query']}")
        out += ["", f"**Reference:** {judge.reference(item)}", "", "**Answer:**", ""]
        for i, s in enumerate(a["sentences"], 1):
            cites = ", ".join(map(str, s["sources"])) or "nothing"
            out.append(f"{i}. {s['text']} *(cites {cites})*")
        out.append("")
        for p_n, p in enumerate(line["passages"][: max(judge.TOP, a["given"])], 1):
            out += ["```", judge.passage_block(p_n, p), "```", ""]
    return "\n".join(out)


def blank(ids: Sequence[str], path: Path, count: int) -> list[dict[str, Any]]:
    lines = answers_at(path, count)
    out = []
    for item_id in ids:
        a = lines[item_id]["answers"][str(count)]
        out.append(
            {
                "id": item_id,
                "by": None,
                "correct": None,
                "sentences": [None] * len(a["sentences"]),
                "relevant": [None] * min(judge.TOP, len(lines[item_id]["passages"])),
                "note": None,
            }
        )
    return out


def write(ids: Sequence[str], path: Path, count: int, items: list[Item]) -> tuple[Path, Path]:
    """The sheet and the labels file; labels already written are kept."""
    REVIEW.mkdir(parents=True, exist_ok=True)
    name = f"{path.stem}-{count}p"
    md, labels = REVIEW / f"{name}.md", REVIEW / f"{name}.yaml"
    md.write_text(sheet(ids, path, count, items) + "\n")
    old = {e["id"]: e for e in load(labels)} if labels.exists() else {}
    entries = [old.get(e["id"], e) for e in blank(ids, path, count)]
    header = (
        f"# Hand labels for {name}: see {name}.md, and src/regrag/review.py for the rules.\n"
        "# by: who labelled the item (a person's name, or claude for a model's draft).\n"
    )
    labels.write_text(header + yaml.safe_dump({"items": entries}, sort_keys=False, width=100))
    return md, labels


def load(labels: Path) -> list[dict[str, Any]]:
    entries = yaml.safe_load(labels.read_text())["items"]
    for e in entries:
        if e["correct"] is not None and e["correct"] not in CORRECT:
            raise ValueError(f"{e['id']}: correct must be one of {CORRECT}")
        if bad := [s for s in e["sentences"] if s is not None and s not in SUPPORT]:
            raise ValueError(f"{e['id']}: sentences must be {SUPPORT}, not {bad}")
    return entries


def kappa(pairs: Sequence[tuple[bool, bool]]) -> float | None:
    """Cohen's kappa for two raters' yes/no labels on the same things."""
    n = len(pairs)
    if not n:
        return None
    observed = sum(a == b for a, b in pairs) / n
    a_yes, b_yes = sum(a for a, _ in pairs) / n, sum(b for _, b in pairs) / n
    chance = a_yes * b_yes + (1 - a_yes) * (1 - b_yes)
    return None if chance == 1 else (observed - chance) / (1 - chance)


def agreement(labels: list[dict[str, Any]], judged: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Labels beside the judge's verdicts, per task: pairs where both gave one (a code-made
    verdict isn't the judge's, so it's left out), agreement, kappa, and the metric each way."""
    tasks: dict[str, list[tuple[bool, bool]]] = {"correct": [], "supported": [], "relevant": []}
    exact: dict[str, list[bool]] = {"correct": [], "supported": []}
    for e in labels:
        r = judged.get(e["id"])
        if r is None:
            continue
        if e["correct"] and r["correct"]["by"] == "judge" and r["correct"]["verdict"]:
            tasks["correct"].append(
                (e["correct"] == "correct", r["correct"]["verdict"] == "correct")
            )
            exact["correct"].append(e["correct"] == r["correct"]["verdict"])
        for mine, theirs in zip(e["sentences"], r["support"], strict=False):
            if mine and theirs["by"] == "judge" and theirs["verdict"]:
                tasks["supported"].append((mine == "supported", theirs["verdict"] == "supported"))
                exact["supported"].append(mine == theirs["verdict"])
        for mine, theirs in zip(e["relevant"], r["relevant"], strict=False):
            if mine is not None and theirs["by"] == "judge" and theirs["verdict"]:
                tasks["relevant"].append((bool(mine), theirs["verdict"] == "relevant"))
    out: dict[str, Any] = {}
    for task, pairs in tasks.items():
        n = len(pairs)
        out[task] = {
            "n": n,
            "agree": sum(a == b for a, b in pairs) / n if n else None,
            "exact agree (3 levels)": (sum(exact[task]) / n if n else None)
            if task in exact
            else None,
            "kappa": kappa(pairs),
            "labels say yes": sum(a for a, _ in pairs) / n if n else None,
            "judge says yes": sum(b for _, b in pairs) / n if n else None,
        }
    return out


def table(result: dict[str, Any]) -> str:
    def pct(v: float | None) -> str:
        return "-" if v is None else f"{v:.0%}"

    lines = [
        "| task | pairs | agree | kappa | labels: yes | judge: yes |",
        "|---|---|---|---|---|---|",
    ]
    names = {
        "correct": "correctness (correct vs not)",
        "supported": "support (supported vs not)",
        "relevant": "relevance (judged passages only)",
    }
    for task, r in result.items():
        k = "-" if r["kappa"] is None else f"{r['kappa']:.2f}"
        lines.append(
            f"| {names[task]} | {r['n']} | {pct(r['agree'])} | {k}"
            f" | {pct(r['labels say yes'])} | {pct(r['judge says yes'])} |"
        )
    return "\n".join(lines)


def measured(labels: list[dict[str, Any]], judged: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Each metric on the labelled answers, as the labels measure it and as the judge does
    (with its code-made verdicts, as in the judge's own summary)."""

    def share(values: list[bool]) -> float | None:
        return sum(values) / len(values) if values else None

    both = [(e, judged[e["id"]]) for e in labels if e["id"] in judged]
    rows = {
        "correct": (
            [e["correct"] == "correct" for e, _ in both],
            [r["correct"]["verdict"] == "correct" for _, r in both if r["correct"]["verdict"]],
        ),
        "correct or partial": (
            [e["correct"] in ("correct", "partial") for e, _ in both],
            [
                r["correct"]["verdict"] in ("correct", "partial")
                for _, r in both
                if r["correct"]["verdict"]
            ],
        ),
        "faithfulness (sentences supported)": (
            [s == "supported" for e, _ in both for s in e["sentences"] if s],
            [s["verdict"] == "supported" for _, r in both for s in r["support"] if s["verdict"]],
        ),
        "precision@3": (
            [bool(v) for e, r in both if r["relevant"] for v in e["relevant"] if v is not None],
            [v["verdict"] == "relevant" for _, r in both for v in r["relevant"] if v["verdict"]],
        ),
    }
    return {k: {"labels": share(a), "judge": share(b), "n": len(a)} for k, (a, b) in rows.items()}


def measured_table(labels: list[dict[str, Any]], judged: dict[str, dict[str, Any]]) -> str:
    def pct(v: float | None) -> str:
        return "-" if v is None else f"{v:.0%}"

    lines = ["| on the labelled answers | n | labels | judge |", "|---|---|---|---|"]
    for k, r in measured(labels, judged).items():
        lines.append(f"| {k} | {r['n']} | {pct(r['labels'])} | {pct(r['judge'])} |")
    return "\n".join(lines)


def hand_metrics(
    labels: list[dict[str, Any]], lines: dict[str, dict[str, Any]], count: int
) -> dict[str, float | None]:
    """The spec's answer metrics on the labelled answers, from the hand labels alone. Citation
    accuracy: the share of cited passages labelled relevant (with 3 passages every cited one is
    in the top 3)."""

    def share(values: list[bool]) -> float | None:
        return sum(values) / len(values) if values else None

    answerable = [e for e in labels if any(v is not None for v in e["relevant"])]
    cited_relevant = []
    for e in answerable:
        a = lines[e["id"]]["answers"][str(count)]
        for n in sorted({n for s in a["sentences"] for n in s["sources"]}):
            if n <= len(e["relevant"]) and e["relevant"][n - 1] is not None:
                cited_relevant.append(bool(e["relevant"][n - 1]))
    return {
        "correct (hand)": share([e["correct"] == "correct" for e in labels]),
        "correct or partial (hand)": share(
            [e["correct"] in ("correct", "partial") for e in labels]
        ),
        "faithfulness (hand)": share([s == "supported" for e in labels for s in e["sentences"]]),
        "precision@3 (hand)": share([bool(v) for e in answerable for v in e["relevant"]]),
        "citation accuracy (hand)": share(cited_relevant),
    }


def save(
    name: str,
    labels_path: Path,
    answers: Path,
    count: int,
    judged_path: Path,
    labels: list[dict[str, Any]],
    judged: dict[str, dict[str, Any]],
) -> Path:
    """The hand check as a run (evals/runs/NAME.json, type "review"): the hand-measured metrics
    and the judge's agreement, for `regrag gate` and the README."""

    lines = answers_at(answers, count)
    agree = agreement(labels, judged)
    metrics: dict[str, float | None] = hand_metrics(labels, lines, count)
    for task, r in agree.items():
        metrics[f"judge kappa: {task}"] = r["kappa"]
        metrics[f"judge agreement: {task}"] = r["agree"]
    body = {
        "type": "review",
        "name": name,
        "config": {
            "answers": str(answers),
            "answers_sha256": hashlib.sha256(answers.read_bytes()).hexdigest(),
            "labels": str(labels_path),
            "labels_sha256": hashlib.sha256(labels_path.read_bytes()).hexdigest(),
            "judged": str(judged_path),
            "count": count,
            "labelled_by": sorted({str(e["by"]) for e in labels}),
        },
        "questions": len(labels),
        "metrics": metrics,
        "agreement": agree,
    }
    path = evals.RUNS / f"{name}.json"
    path.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n")
    return path
