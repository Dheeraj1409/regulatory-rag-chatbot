"""`regrag stats`: how long the chat page's turns took, step by step, and what they cost
(Topic 14). Read from the turns table: each turn stores its steps' seconds and the answer
step's tokens. Cost is the answer step's only, at ANSWER_PRICE_IN/OUT; the gateway's dashboard
has every step's (rewrite and embeddings too), per feature.
"""

import math
from collections import Counter
from collections.abc import Sequence

import psycopg

STEPS = ("rewrite", "embed", "vector", "rerank", "retrieve", "answer")


def percentile(values: Sequence[float], q: float) -> float:
    """Nearest rank: the smallest value with at least Q of the values at or below it."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def table(timings: dict[str, list[float]]) -> list[str]:
    lines = ["| step | turns | p50 s | p95 s | max s |", "|---|---|---|---|---|"]
    for step, values in timings.items():
        if values:
            lines.append(
                f"| {step} | {len(values)} | {percentile(values, 0.5):.2f}"
                f" | {percentile(values, 0.95):.2f} | {max(values):.2f} |"
            )
    return lines


async def report(
    conn: psycopg.AsyncConnection, days: float, price_in: float, price_out: float
) -> list[str]:
    cur = await conn.execute(
        "SELECT t.seconds, t.status, t.answer -> 'seconds', t.answer -> 'prompt_tokens',"
        " t.answer -> 'completion_tokens', f.rating"
        " FROM turns t LEFT JOIN feedback f ON f.turn_id = t.id"
        " WHERE t.created_at > now() - make_interval(secs => %s) ORDER BY t.id",
        (days * 86400,),
    )
    rows = await cur.fetchall()
    if not rows:
        return [f"no turns in the last {days:g} days"]
    status = Counter(r[1] for r in rows)
    ratings = Counter(r[5] for r in rows if r[5] is not None)
    timings: dict[str, list[float]] = {"turn": [r[0] for r in rows]}
    for step in STEPS:
        timings[step] = [r[2][step] for r in rows if r[2] and step in r[2]]
    lines = [
        f"turns in the last {days:g} days: {len(rows)}: "
        + ", ".join(f"{status[s]} {s}" for s in ("answered", "refused", "failed"))
        + f"; rated {ratings[1]} up, {ratings[-1]} down",
        "",
        *table(timings),
    ]
    called = [(r[3], r[4]) for r in rows if r[3] is not None]
    if called:
        tokens_in = sum(t[0] for t in called) / len(called)
        tokens_out = sum(t[1] or 0 for t in called) / len(called)
        cost = (tokens_in * price_in + tokens_out * price_out) / 1e6
        priced = (
            f"${cost * 1000:.2f} per 1,000 answers"
            if price_in or price_out
            else "no price set (ANSWER_PRICE_IN/OUT): a local model"
        )
        lines += [
            "",
            f"answer step, per call ({len(called)} calls): {tokens_in:,.0f} tokens in,"
            f" {tokens_out:,.0f} out; {priced}",
        ]
    return lines
