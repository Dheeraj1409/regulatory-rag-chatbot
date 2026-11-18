"""Query rewriting: the gate, the prompt, cleaning the output, falling back, and the modes."""

from collections.abc import Sequence
from types import SimpleNamespace
from typing import Any

import pytest

from regrag import rewrite
from regrag.evals import Conversational, Passage
from regrag.rewrite import Rewrite, Rewriter, Rewriting

pytestmark = pytest.mark.anyio


def test_hinglish_gate() -> None:
    assert rewrite.is_hinglish("Chana sattu mein maximum kitni moisture allowed hai?")
    assert rewrite.is_hinglish("Kya label pe 'doctors dwara recommended' likhna allowed hai?")
    assert not rewrite.is_hinglish("Can you tell me what the moisture limit is for sattu?")
    assert not rewrite.is_hinglish("Is a single-ingredient product exempt from the table?")


def test_reason() -> None:
    assert rewrite.reason("And for deoxynivalenol?", ["What is the DON limit?"]) == "followup"
    assert rewrite.reason("Sattu mein kitna protein hona chahiye?", []) == "hinglish"
    assert rewrite.reason("What is the protein limit for sattu?", []) is None


def test_prompt_keeps_the_last_turns_and_never_a_test_question() -> None:
    history = [f"question {n}" for n in range(1, 6)]
    messages = rewrite.prompt("and that?", history)
    last = messages[-1]["content"]
    assert "question 3" in last and "question 5" in last and "question 2" not in last
    assert last.endswith("Message: and that?")
    assert len(messages) == 1 + 2 * len(rewrite.EXAMPLES) + 1
    from regrag import testset

    questions = {i.question for i in testset.load()}
    assert not {said for _, said, _ in rewrite.EXAMPLES} & questions


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ('"What is the DON limit for wheat?"', "What is the DON limit for wheat?"),
        ("Query: DON limit for wheat\nThis asks about...", "DON limit for wheat"),
        ("   \n", None),
        ("x" * 500, None),  # a runaway: an answer, not a query
    ],
)
def test_clean(output: str, expected: str | None) -> None:
    assert rewrite.clean(output, "And for DON?") == expected


def _rewriter(monkeypatch: pytest.MonkeyPatch, reply: str | Exception) -> Rewriter:
    async def chat(*args: Any, **kwargs: Any) -> Any:
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])

    monkeypatch.setattr(rewrite.gateway, "chat", chat)
    return Rewriter(None, model="standard", user_id="eval", timeout_s=5)  # type: ignore[arg-type]


async def test_rewriter_skips_english_first_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    result = await _rewriter(monkeypatch, "unused").rewrite("What is the DON limit for wheat?")
    assert result == Rewrite("What is the DON limit for wheat?", None)


async def test_rewriter_rewrites_a_followup(monkeypatch: pytest.MonkeyPatch) -> None:
    result = await _rewriter(monkeypatch, "DON limit for wheat").rewrite(
        "And for DON?", ["What is the ochratoxin A limit for wheat?"]
    )
    assert (result.query, result.reason, result.error) == ("DON limit for wheat", "followup", None)


@pytest.mark.parametrize("reply", [TimeoutError("slow"), ""])
async def test_rewriter_falls_back_to_the_message(
    monkeypatch: pytest.MonkeyPatch, reply: str | Exception
) -> None:
    result = await _rewriter(monkeypatch, reply).rewrite("And for DON?", ["earlier"])
    assert result.query == "And for DON?" and result.error


class Inner:
    name, config = "fake", {}

    def __init__(self) -> None:
        self.searched: list[str] = []

    async def search(self, question: str, k: int) -> list[Passage]:
        self.searched.append(question)
        return [Passage("doc", 1, 1, question, 1.0, None, hash(question))]


class Fixed:
    """A rewriter that always answers QUERY."""

    model = "standard"

    def __init__(self, query: str) -> None:
        self.query = query

    async def rewrite(self, message: str, history: Sequence[str] = ()) -> Rewrite:
        return Rewrite(self.query, "followup", 0.1)


@pytest.mark.parametrize(
    ("mode", "searched"),
    [
        ("none", ["and DON?"]),
        ("concat", ["ochratoxin in wheat? and DON?"]),
        ("llm", ["DON in wheat"]),
        ("fuse", ["and DON?", "DON in wheat"]),
    ],
)
async def test_modes(mode: rewrite.Mode, searched: list[str]) -> None:
    inner = Inner()
    retriever = Rewriting(inner, Fixed("DON in wheat"), mode)  # type: ignore[arg-type]
    assert isinstance(retriever, Conversational)
    passages, queries = await retriever.search_turn("and DON?", ["ochratoxin in wheat?"], 5)
    assert inner.searched == queries == searched
    assert {p.content for p in passages} == set(searched)
    assert retriever.name == f"fake-rw-{mode}"
