import uuid
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime

import httpx
import pytest
import yaml

from regrag import answer, chat, db, gateway, testset
from regrag.answer import Answer, Sentence, Source
from regrag.api import Service, create_app, forgetter, stale

pytestmark = pytest.mark.anyio


def source(n: int, link: str = "https://fssai.gov.in/x.pdf#page=3") -> Source:
    return Source(
        n, "lab", "Labelling Regulations", "5(14)", "Ch 2 > Allergens", 3, 3, None, link, 0.5
    )


def answered(question: str = "Is barley an allergen?", **kw) -> Answer:
    return Answer(
        question,
        kw.pop("query", question),
        "answered",
        sentences=[Sentence("Yes, barley must be declared.", [2])],
        sources=[source(1), source(2)],
        confidence=kw.pop("confidence", "Medium"),
        reasons=["fair match"],
        amendments=[],
        **kw,
    )


def test_view_shows_only_cited_sources_and_the_heading_tail() -> None:
    shown = chat.view(answered())
    assert [s["n"] for s in shown["sources"]] == [2]
    assert shown["sources"][0]["heading"] == "Allergens"
    assert shown["sources"][0]["cite"] == "Labelling Regulations, clause 5(14), page 3"
    assert shown["query"] is None and shown["text"] is None
    assert shown["no_amendments"] == answer.NO_AMENDMENTS
    assert shown["note"] == answer.NOTE


def test_view_low_confidence_says_check_with_an_expert() -> None:
    assert chat.view(answered(confidence="Low"))["note"].endswith(answer.EXPERT)


def test_view_hides_a_failures_error() -> None:
    failed = Answer("q?", "q?", "failed", sources=[source(1)], error="APITimeoutError: secret")
    shown = chat.view(failed)
    assert shown["text"] == chat.FAILED
    assert "secret" not in str(shown)
    refused = chat.view(Answer("q?", "q? rewritten", "refused", sources=[source(1)]))
    assert refused["text"] == answer.REFUSAL and refused["query"] == "q? rewritten"
    assert [s["n"] for s in refused["sources"]] == [1]


def test_gateway_user_is_a_stable_hash() -> None:
    cid = uuid.uuid4()
    assert chat.gateway_user(cid) == chat.gateway_user(cid)
    assert str(cid) not in chat.gateway_user(cid) and cid.hex not in chat.gateway_user(cid)


def test_a_draft_is_a_test_set_item_once_filled_in() -> None:
    review = chat.Review(
        7,
        datetime(2026, 11, 19, tzinfo=UTC),
        "down",
        "wrong\nlimit",
        "and for oats?",
        "Is oats an allergen?",
        "answered",
        "Medium",
        chat.view(answered()),
        False,
    )
    text = chat.draft(review)
    assert "# comment: wrong limit" in text and "# asked as: and for oats?" in text
    [item] = yaml.safe_load(text)
    assert item["question"] == "Is oats an allergen?"  # the rewrite stands alone
    testset.Item.model_validate(item)


class Fake:
    """The pipeline: records what it was asked and which gateway user was set."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, list[str], str | None]] = []

    async def ask(self, question: str, history: Sequence[str] = ()) -> Answer:
        self.calls.append((question, list(history), gateway.USER.get()))
        if question == "boom":
            raise RuntimeError("embed 502")
        return answered(question)


@pytest.fixture
async def api(url: str) -> AsyncIterator[tuple[httpx.AsyncClient, Fake]]:
    await db.migrate(url)
    fake = Fake()
    async with await db.connect(url) as store:
        app = create_app(Service(fake, store, "clause-300", None))
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client, fake


async def test_a_conversation_keeps_its_history_and_reloads(api) -> None:
    client, fake = api
    first = (await client.post("/api/chat", json={"message": " Is barley an allergen? "})).json()
    cid = first["conversation_id"]
    assert first["answer"]["sentences"][0]["sources"] == [2]
    second = await client.post("/api/chat", json={"conversation_id": cid, "message": "And oats?"})
    assert second.status_code == 200
    assert fake.calls[0] == ("Is barley an allergen?", [], chat.gateway_user(uuid.UUID(cid)))
    assert fake.calls[1][:2] == ("And oats?", ["Is barley an allergen?"])
    assert gateway.USER.get() is None  # reset after the turn
    turns = (await client.get(f"/api/conversations/{cid}")).json()["turns"]
    assert [t["answer"]["question"] for t in turns] == ["Is barley an allergen?", "And oats?"]
    assert turns[0]["rating"] is None


async def test_bad_requests(api) -> None:
    client, _ = api
    assert (await client.post("/api/chat", json={"message": "   "})).status_code == 422
    assert (await client.post("/api/chat", json={"message": "x" * 1001})).status_code == 422
    unknown = {"conversation_id": str(uuid.uuid4()), "message": "hi there"}
    assert (await client.post("/api/chat", json=unknown)).status_code == 404
    assert (await client.get(f"/api/conversations/{uuid.uuid4()}")).status_code == 404
    response = await client.post("/api/chat", json={"message": "boom"})
    assert response.status_code == 503 and "embed" not in response.text


async def test_feedback_is_replaced_and_needs_the_turns_conversation(api, url: str) -> None:
    client, _ = api
    first = (await client.post("/api/chat", json={"message": "Is barley an allergen?"})).json()
    cid, turn = first["conversation_id"], first["turn_id"]
    rate = {"conversation_id": cid, "turn_id": turn, "rating": "up"}
    assert (await client.post("/api/feedback", json=rate)).status_code == 200
    down = rate | {"rating": "down", "comment": "  says yes, but oats aren't listed  "}
    assert (await client.post("/api/feedback", json=down)).status_code == 200
    other = down | {"conversation_id": str(uuid.uuid4())}
    assert (await client.post("/api/feedback", json=other)).status_code == 404
    [t] = (await client.get(f"/api/conversations/{cid}")).json()["turns"]
    assert (t["rating"], t["comment"]) == ("down", "says yes, but oats aren't listed")
    async with await db.connect(url) as conn:
        [review] = await chat.reviews(conn)
        assert review.turn_id == turn and not review.drafted
        await chat.mark_drafted(conn, [turn])
        assert (await chat.reviews(conn))[0].drafted


async def test_the_page_is_served_with_a_strict_policy(api) -> None:
    client, _ = api
    page = await client.get("/")
    assert page.status_code == 200 and "chat.js" in page.text
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert (await client.get("/chat.js")).status_code == 200
    assert (await client.get("/healthz")).json() == {"status": "ok", "index": "clause-300"}


async def test_each_turn_stores_its_steps_seconds(url: str) -> None:
    await db.migrate(url)
    async with await db.connect(url) as store:
        timings = {"rewrite": [1.0, 0.5], "embed": [0.2], "rerank": []}
        app = create_app(Service(Fake(), store, "clause-300", None, forgetter(Timed(timings))))
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            turn = (await client.post("/api/chat", json={"message": "Salt?"})).json()["turn_id"]
        cur = await store.execute("SELECT answer -> 'seconds' FROM turns WHERE id = %s", (turn,))
        [seconds] = await cur.fetchone()  # type: ignore[misc]
    assert seconds == {"rewrite": 1.5, "embed": 0.2}
    assert timings == {"rewrite": [], "embed": [], "rerank": []}  # cleared for the next turn


class Timed:
    def __init__(self, timings: dict[str, list[float]]) -> None:
        self.timings = timings


class Conn:
    def __init__(self, broken: bool = False, closed: bool = False) -> None:
        self.broken, self.closed = broken, closed


def test_the_pipeline_is_rebuilt_on_a_new_index_or_a_broken_connection() -> None:
    svc = Service(Fake(), None, "clause-300", None, closing=[Conn(), Conn()])  # type: ignore[arg-type]
    assert stale(svc, "clause-300") is None
    assert stale(svc, None) is None  # no active index: keep serving the loaded one
    assert "is now clause-300-20261119-0330" in (stale(svc, "clause-300-20261119-0330") or "")
    svc.closing[1] = Conn(broken=True)  # type: ignore[call-overload]
    assert "broke" in (stale(svc, "clause-300") or "")


async def test_a_dead_database_is_a_503_not_a_500(url: str) -> None:
    await db.migrate(url)
    store = await db.connect(url)
    await store.close()
    app = create_app(Service(Fake(), store, "clause-300", None))
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/chat", json={"message": "Salt?"})
    assert response.status_code == 503 and "database" in response.text
