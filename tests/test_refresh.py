"""The refresh's rules: when a new index may replace the live one, names, what's dropped, and
when nothing needs building. The whole run (parse, embed, eval) was checked live."""

from datetime import datetime, timedelta

from regrag import chunk, index, refresh
from regrag.chunk import Chunker
from regrag.evals import Result


def result(id: str, rank: int | None, outdated: int | None = None) -> Result:
    return Result(
        id, "answerable", [], "lab", [rank], rank, outdated, outdated is not None, 1, 8, 0, 0.0
    )


def test_a_net_loss_of_one_question_is_noise_two_is_a_drop() -> None:
    live = [result("a", 1), result("b", 3), result("c", 7), result("d", 20)]
    assert refresh.compare(
        live, [result("a", 1), result("b", 3), result("c", 9), result("d", 20)]
    ).ok
    worse = refresh.compare(live, [result("a", 1), result("b", 9), result("c", 9), result("d", 2)])
    assert worse.lost == ["b", "c"] and worse.gained == ["d"] and worse.ok  # net 1
    drop = refresh.compare(live, [result("a", 9), result("b", 9), result("c", 7), result("d", 20)])
    assert not drop.ok


def test_replaced_text_in_place_of_the_current_text_holds_it_back() -> None:
    live = [result("a", 1, outdated=5), result("b", 2)]
    new = [result("a", None, outdated=2), result("b", 2), result("c", 1)]
    assert not refresh.compare(live, new).ok


def test_names_and_what_is_dropped() -> None:
    now = datetime(2026, 11, 19, 3, 30)
    assert refresh.stamped_name("clause-300-nomic", now) == "clause-300-nomic-20261119-0330"
    assert refresh.stamped_name("clause-300-nomic-20261112-0330", now) == (
        "clause-300-nomic-20261119-0330"
    )

    def info(name: str, days: int, active: bool = False) -> index.Info:
        return index.Info(0, name, {}, "m", True, "ready", active, 1, None, now - timedelta(days))

    indexes = [
        info("clause-300-nomic", 30),  # built by hand: never dropped
        info("clause-300-nomic-20261029-0330", 21),
        info("clause-300-nomic-20261105-0330", 14),
        info("clause-300-nomic-20261112-0330", 7),
        info("clause-300-nomic-20261119-0330", 0, active=True),
    ]
    assert refresh.to_drop(indexes) == ["clause-300-nomic-20261029-0330"]


def test_the_fingerprint_moves_with_the_text_not_with_a_reparse() -> None:
    chunker: Chunker = chunk.CHUNKERS["clause-300"]

    class C:
        doc_id, seq, page_start, page_end, clause = "lab", 0, 3, 3, "5(1)"

    same = index.fingerprint(chunker, "nomic-embed-text", True, [C()], ["Title\nSalt 2 g"])
    assert same == index.fingerprint(chunker, "nomic-embed-text", True, [C()], ["Title\nSalt 2 g"])
    assert same != index.fingerprint(chunker, "nomic-embed-text", True, [C()], ["Title\nSalt 3 g"])
    assert same != index.fingerprint(chunker, "nomic-embed-text", False, [C()], ["Title\nSalt 2 g"])
