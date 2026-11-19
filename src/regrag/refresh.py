"""The scheduled refresh (Topic 14): `regrag refresh`, run weekly by a systemd timer (deploy/).

1. parse new or changed PDFs from the manifest (unchanged ones are skipped by sha256: Topic 3);
2. hash what an index would be built from (every chunk, the chunker, the model). Same as the
   live index's hash: stop, nothing to do (most runs);
3. rebuild the amendment links (Topic 12) and build a new index beside the live one, named
   after it with a time stamp;
4. run the retrieval test set through both (hybrid search + amendments, no LLM rewriting: no
   model noise, a minute instead of an hour);
5. make the new index active only if it lost at most MAX_NET_LOST questions net (found in the
   top 8 by the live index, not by the new one, minus the reverse) and shows no more replaced
   text in place of the current text. Else it is held back and the run fails (exit 1), so the
   timer's failure shows in `systemctl --user status`. The live index keeps serving.

The chat API notices the new active index within INDEX_POLL_S and loads it (api.py): no
restart. One refresh at a time (a Postgres advisory lock). Older stamped indexes are dropped,
KEEP kept for a rollback (`regrag index activate NAME`).

Not built: discovering new FSSAI notifications. The site has no feed; a person adds a row to
corpus/sources.csv and the timer's `download.py --force` fetches it (and re-fetches the rest,
so a PDF replaced in place shows up as a changed sha256).
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime

import psycopg
from openai import AsyncOpenAI

from regrag import amend, chunk, evals, index, ingest, testset
from regrag.config import Settings
from regrag.evals import Result

LOCK = 0x5265_6672  # pg advisory lock key ("Refr")
STAMP = re.compile(r"-\d{8}-\d{4}$")
KEEP = 2  # stamped indexes kept besides the active one
MAX_NET_LOST = 1  # questions: 1 of 117 is noise (ties, a chunk boundary moving)
HARM = "outdated in top 8, current not"


@dataclass
class Verdict:
    lost: list[str]  # found in the top 8 by the live index, not the new one
    gained: list[str]
    live: dict[str, float]
    new: dict[str, float]

    @property
    def ok(self) -> bool:
        net = len(self.lost) - len(self.gained)
        return net <= MAX_NET_LOST and self.new.get(HARM, 0.0) <= self.live.get(HARM, 0.0)


def compare(live: Sequence[Result], new: Sequence[Result]) -> Verdict:
    def hits(results: Sequence[Result]) -> set[str]:
        return {r.id for r in results if r.rank is not None and r.rank <= 8}

    before, after = hits(live), hits(new)
    return Verdict(
        sorted(before - after),
        sorted(after - before),
        evals.metrics(list(live)),
        evals.metrics(list(new)),
    )


def stamped_name(live: str, now: datetime) -> str:
    return f"{STAMP.sub('', live)}-{now:%Y%m%d-%H%M}"


def to_drop(indexes: Sequence[index.Info]) -> list[str]:
    """Stamped, inactive indexes past the newest KEEP."""
    old = [i for i in indexes if STAMP.search(i.name) and not i.active]
    old.sort(key=lambda i: i.created_at, reverse=True)
    return [i.name for i in old[KEEP:]]


async def _search(
    conn: psycopg.AsyncConnection, client: AsyncOpenAI, name: str, links: amend.Links, as_of: date
) -> evals.Retriever:
    searcher = await index.load(conn, client, name, "hybrid")
    return amend.Amending(searcher, links, searcher.by_id, as_of)


async def refresh(
    conn: psycopg.AsyncConnection,
    client: AsyncOpenAI,
    settings: Settings,
    *,
    say: Callable[[str], None] = print,
    now: datetime | None = None,
) -> int:
    """The steps above; returns the exit code."""
    cur = await conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,))
    if not (await cur.fetchone() or [False])[0]:
        say("another refresh is running")
        return 1
    try:
        return await _refresh(conn, client, settings, say, now or datetime.now())
    finally:
        await conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))


async def _refresh(
    conn: psycopg.AsyncConnection,
    client: AsyncOpenAI,
    settings: Settings,
    say: Callable[[str], None],
    now: datetime,
) -> int:
    r = await ingest.ingest(conn, settings.corpus_dir)
    say(
        f"parse: {len(r.added)} added, {len(r.changed)} changed, {len(r.reparsed)} parsed again,"
        f" {len(r.skipped)} skipped, {len(r.unreadable)} unreadable, {len(r.failed)} failed"
        f" pages ({r.seconds:.0f} s)"
    )
    live = next((i for i in await index.list_all(conn) if i.active), None)
    if live is None:
        say("no active index: build and activate one first (`regrag index`)")
        return 1
    chunker = next(c for c in chunk.CHUNKERS.values() if c.config() == live.chunker)
    chunks, texts = await index.inputs(conn, chunker)
    digest = index.fingerprint(chunker, live.embed_model, live.prefix, chunks, texts)
    if digest == live.input_sha256:
        say(f"{live.name} is up to date ({len(chunks):,} chunks): nothing to build")
        await _tidy(conn, say)
        return 0

    _, links = await amend.build(conn)
    say(f"amendment links rebuilt: {len(links)}")
    name = stamped_name(live.name, now)
    built = await index.build(
        conn, client, name=name, chunker=chunker, model=live.embed_model, prefix=live.prefix
    )
    say(f"built {name}: {built.chunks:,} chunks (live: {live.chunks:,})")

    items = testset.load()
    problems = await testset.check(conn, items)
    if errors := [p for p in problems if p.level == "error"]:
        say(f"held back: the test set no longer matches the documents ({len(errors)} errors):")
        for p in errors[:10]:
            say(f"  {p.item}: {p.message}")
        return 1
    pending = testset.pending_items(items, problems)
    ready = [i for i in items if i.id not in pending]
    cur = await conn.execute("SELECT doc_id, regulation FROM documents")
    regulations = dict(await cur.fetchall())
    loaded = await amend.load(conn)
    as_of = settings.as_of or date.today()
    results = []
    for n in (live.name, name):
        scored, _ = await evals.run(
            await _search(conn, client, n, loaded, as_of), ready, regulations
        )
        results.append(scored)
    v = compare(*results)
    say(
        f"recall@8 {v.live['recall@8']:.1%} -> {v.new['recall@8']:.1%};"
        f" {HARM} {v.live.get(HARM, 0):.0%} -> {v.new.get(HARM, 0):.0%};"
        f" lost {len(v.lost)} {v.lost}, gained {len(v.gained)} {v.gained}"
    )
    if not v.ok:
        say(f"held back: {name} stays inactive, {live.name} keeps serving")
        return 1
    await index.activate(conn, name)
    say(f"active: {name} (the API loads it within its poll; rollback: activate {live.name})")
    await _tidy(conn, say)
    return 0


async def _tidy(conn: psycopg.AsyncConnection, say: Callable[[str], None]) -> None:
    for name in to_drop(await index.list_all(conn)):
        await index.drop(conn, name)
        say(f"dropped {name}")
