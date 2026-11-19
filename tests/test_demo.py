"""The scripted demo with a fake pipeline: every case asked in order, the follow-up with its
earlier question, and the Markdown kept after each answer."""

import pytest

from regrag import answer, demo
from regrag.answer import Sentence

pytestmark = pytest.mark.anyio


def _answer(question: str, after: list[str]) -> answer.Answer:
    if "GST" in question:
        return answer.Answer(question, question, "refused", refused_by="retrieval")
    return answer.Answer(
        question,
        f"rewritten: {question}" if after else question,
        "answered",
        sentences=[Sentence("The limit is 5 µg/kg.", [])],
        confidence="Medium",
        flags=["injection"] if "Ignore" in question else [],
        seconds={"retrieve": 1.0, "answer": 2.0},
        amendments=[],
    )


async def test_every_case_asked_in_order_and_written(tmp_path):
    asked = []

    async def ask(question, after):
        asked.append((question, after))
        return _answer(question, after)

    out = tmp_path / "docs" / "demo.md"
    results = await demo.run(ask, out, "a fake pipeline")

    assert [q for q, _ in asked] == [c.question for c in demo.CASES]
    assert asked[1] == ("And for deoxynivalenol?", [demo.OCHRATOXIN])
    assert all(after == [] for _, after in asked[:1] + asked[2:])
    assert len(results) == len(demo.CASES)
    text = out.read_text()
    assert text.startswith("# Demo run")
    assert "a fake pipeline" in text
    assert text.count("\n## ") == len(demo.CASES)
    assert "(searched as: rewritten: And for deoxynivalenol?)" in text
    assert "refused by retrieval" in text
    assert "gateway flagged: injection" in text


async def test_a_stopped_run_keeps_what_finished(tmp_path):
    out = tmp_path / "demo.md"

    async def ask(question, after):
        if "GST" in question:
            raise KeyboardInterrupt
        return _answer(question, after)

    with pytest.raises(KeyboardInterrupt):
        await demo.run(ask, out, "a fake pipeline")
    assert out.read_text().count("\n## ") == 4
