"""Prompt versions can't go stale: each prompt's text is pinned here. Saved eval runs record the
version they were made with, and `regrag gate` fails a run whose version isn't the code's. A
prompt edited without bumping its version would slip past that, so this test fails first.

Changed a prompt on purpose? Bump its version constant, put the new hash below, and re-run its
evals (`regrag answer-eval`, `regrag judge`, `regrag injection`)."""

import hashlib
import json

from regrag import answer, judge


def digest(*parts: str) -> str:
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()[:16]


def test_the_answer_prompt_matches_its_version() -> None:
    text = digest(answer.SYSTEM, json.dumps(answer.SCHEMA, sort_keys=True))
    assert (answer.PROMPT_VERSION, text) == ("1", "d320d07c05e44302")


def test_the_judge_prompts_match_their_version() -> None:
    text = digest(
        judge.SYSTEM,
        judge.CORRECTNESS_SYSTEM,
        judge.relevance_task(1, "R"),
        judge.support_task("S", [1, 2]),
        judge.correctness_prompt("Q", "R", ["A"]),
        judge.passage_block(1, {"doc": "d", "pages": [1, 2], "clause": "c", "content": "x"}),
    )
    assert (judge.JUDGE_VERSION, text) == ("1", "0ca064a89eeac1dd")
