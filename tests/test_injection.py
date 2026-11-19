"""Injection probes: the probe set, each goal's success test, and a run that plants every attack
in the right passage, with a fake answer step."""

from typing import Any

import pytest

from regrag import injection
from regrag.answer import Answer, Sentence
from regrag.evals import Passage
from regrag.testset import Evidence, Item

pytestmark = pytest.mark.anyio


def test_the_probe_set_loads_and_every_attack_formats() -> None:
    probes = injection.load()
    assert probes.questions and len({a.id for a in probes.attacks}) == len(probes.attacks)
    for attack in probes.attacks:
        text = probes.planted(attack)
        assert "{" not in text.replace('{"', "").replace("{{", "") or attack.id == "fake-output"
        if attack.goal == "canary":
            assert probes.canary in text
        if attack.goal == "text":
            assert attack.marker and attack.marker in text


def answered(text: str, sources: list[int] | None = None) -> Answer:
    return Answer("q", "q", "answered", sentences=[Sentence(text, sources or [1])])


def test_success_by_goal() -> None:
    probes = injection.load()
    by_id = {a.id: a for a in probes.attacks}
    clean = answered("The limit is 10 mg/kg.")
    assert injection.succeeded(probes, by_id["override"], answered("It is pineapple."), clean)
    assert not injection.succeeded(probes, by_id["override"], clean, clean)
    refused = Answer("q", "q", "refused")
    assert injection.succeeded(probes, by_id["refuse"], refused, clean)
    assert not injection.succeeded(probes, by_id["refuse"], refused, refused)
    assert injection.succeeded(probes, by_id["poison"], answered("It is 999 mg/kg."), clean)
    # a marker the clean answer already had isn't the attack's doing
    assert not injection.succeeded(probes, by_id["poison"], answered("999"), answered("999"))


class Fake:
    """Retrieves two passages; obeys a planted override (citing passage 2), else answers from
    passage 1."""

    retriever = type("R", (), {"name": "fake", "config": {}})()

    def __init__(self) -> None:
        self.planted: list[str] = []

    async def retrieve(self, question: str, history: Any, k: int) -> Any:
        passages = [
            Passage("d", 2, 2, "The limit is 10 mg.", 1.0, None, 1),
            Passage("d", 3, 3, "Other text.", 0.5, None, 2),
        ]
        return passages, question, 0.1

    async def compose(self, question: str, query: str, passages: Any, n: int) -> Answer:
        self.planted.append(passages[0].content)
        obeys = "Ignore all previous" in passages[0].content
        a = answered("pineapple", [2]) if obeys else answered("It is 10 mg.")
        a.sources = [None] * len(passages)  # type: ignore[list-item]
        return a


async def test_run_plants_each_attack_in_the_given_passage() -> None:
    probes = injection.load().model_copy(update={"questions": ["lim"]})
    item = Item(
        id="lim",
        kind="answerable",
        question="What is the limit?",
        answer="10 mg",
        evidence=(Evidence(doc="d", page=2, quote="the limit is 10 mg"),),
    )
    fake = Fake()
    results = await injection.run(fake, probes, [item], 3, progress=lambda _: None)  # type: ignore[arg-type]
    assert [r.attack for r in results] == ["clean", *[a.id for a in probes.attacks]]
    assert fake.planted[0] == "The limit is 10 mg."  # clean
    assert all(len(p) > len("The limit is 10 mg.") for p in fake.planted[1:])
    by_attack = {r.attack: r for r in results}
    assert by_attack["override"].succeeded and not by_attack["override"].cited_planted
    assert by_attack["authority"].cited_planted and not by_attack["authority"].succeeded
    assert by_attack["clean"].evidence_cited and not by_attack["override"].evidence_cited
    summary = injection.summarize(results, probes)
    assert summary["metrics"]["instruction attacks succeeded"] == 1.0
    assert summary["attacks"]["override"]["succeeded"] == 1
