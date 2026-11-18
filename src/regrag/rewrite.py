"""Query rewriting: turn the user's message into the query that is searched.

Two kinds of message search badly as typed:
- a follow-up ("and the minimum protein?") names nothing: the product is in an earlier turn;
- a Hinglish question shares few words with the English documents (BM25) and the embedder is
  English-only (Topic 7: Hinglish recall@8 55% against 75% for the same questions in English).

An LLM call through the gateway rewrites those two, and only those: an English first turn is
searched as typed, so most questions pay no extra latency. The rewrite never answers and never
adds facts; it keeps numbers and names as typed. A failed, empty or runaway rewrite falls back
to the message itself: rewriting may help search, it must never break it.

Modes, compared on the test set (`regrag eval --rewrite MODE`):
- none: search the message as typed (the baseline).
- concat: prefix the previous question to a follow-up; no LLM (the cheap baseline to beat).
- llm: search the rewrite alone.
- fuse: search the message and the rewrite, and fuse the two lists (RRF), so a bad rewrite
  costs some rank instead of the answer.
"""

import asyncio
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from regrag import gateway, index
from regrag.evals import Passage, Retriever

Mode = Literal["none", "concat", "llm", "fuse"]
MODES: tuple[Mode, ...] = ("none", "concat", "llm", "fuse")

# Turns of history the rewriter sees: a follow-up leans on the last turn or two.
HISTORY = 3

# Hindi function words written in Latin letters. Two of them, making up 15% of the words, mark a
# message as Hinglish: no false positives or misses on the 140 test questions. English words that
# Hinglish also uses ("me", "to", "the") are left out.
HINDI_WORDS = frozenset(
    "kya kyaa hai hain hoon hun mein ke ki ka ko se pe par liye kitna kitni kitne kaun kaunsa"
    " kaunsi kaise kab kahan chahiye padega padegi padenge sakte sakta sakti hum hamare hamara"
    " mera mere meri apne apna aur ya nahi nahin agar wala wali wale uske iske unke hona hota"
    " hogi hoga karna karni likhna lagana dikhana".split()
)

SYSTEM = """\
You turn a user's message into one search query for a library of Indian food regulations \
(FSSAI acts, regulations, compendiums, notices).
Rules:
- Write the query in English. Translate every Hindi or Hinglish word.
- If the message leans on the earlier questions (it, that, those, same, and for..., what \
about...), make it self-contained: name the product, claim, limit or topic it refers to.
- If the message is already a self-contained English question, return it unchanged.
- Keep every number, unit, clause number, product name and quoted word exactly as written.
- Do not answer the question. Do not add facts, sources or words the user did not imply.
- Reply with the query only, on one line."""

# Worked examples, none of them a test question (that would leak the test set into the prompt).
EXAMPLES: list[tuple[list[str], str, str]] = [
    (
        [],
        "Paneer mein kam se kam kitna milk fat hona chahiye?",
        "What is the minimum milk fat content required in paneer?",
    ),
    (
        ["What is the maximum moisture allowed in honey?"],
        "and in ghee?",
        "What is the maximum moisture allowed in ghee?",
    ),
    (
        ["Can my biscuit label say 'high in calcium'?"],
        "Uske liye kitna calcium chahiye per 100 g?",
        "How much calcium per 100 g does a biscuit need to be labelled 'high in calcium'?",
    ),
    (
        ["Do whole spices need a nutrition information table?"],
        "What must the label of a food sold loose show?",
        "What must the label of a food sold loose show?",
    ),
]


def is_hinglish(message: str) -> bool:
    words = re.findall(r"[a-z]+", message.lower())
    hindi = sum(w in HINDI_WORDS for w in words)
    return hindi >= 2 and hindi / len(words) >= 0.15


def reason(message: str, history: Sequence[str]) -> str | None:
    """Why MESSAGE needs a rewrite, or None to search it as typed."""
    if history:
        return "followup"
    if is_hinglish(message):
        return "hinglish"
    return None


def prompt(message: str, history: Sequence[str]) -> list[ChatCompletionMessageParam]:
    messages: list[ChatCompletionMessageParam] = [{"role": "system", "content": SYSTEM}]
    for earlier, said, query in EXAMPLES:
        messages.append({"role": "user", "content": _turn(said, earlier)})
        messages.append({"role": "assistant", "content": query})
    messages.append({"role": "user", "content": _turn(message, history[-HISTORY:])})
    return messages


def _turn(message: str, history: Sequence[str]) -> str:
    earlier = "".join(f"{n}. {q}\n" for n, q in enumerate(history, 1))
    return (f"Earlier questions:\n{earlier}" if earlier else "") + f"Message: {message}"


def clean(output: str, message: str) -> str | None:
    """The query in the model's OUTPUT, or None if there isn't a usable one: the first line,
    without a "Query:" label or quotes. Over 3x the message plus 200 characters is a runaway
    (an answer, an explanation), not a query."""
    lines = [line.strip() for line in output.strip().splitlines() if line.strip()]
    if not lines:
        return None
    query = re.sub(r"^(search )?query\s*:\s*", "", lines[0], flags=re.IGNORECASE)
    query = query.strip().strip("\"'`").strip()
    if len(query) < 3 or len(query) > 3 * len(message) + 200:
        return None
    return query


@dataclass(frozen=True, slots=True)
class Rewrite:
    query: str  # what to search: the rewrite, or the message when there's none
    reason: str | None  # followup, hinglish, or None when the message wasn't sent to the LLM
    seconds: float = 0.0
    error: str | None = None  # why the rewrite fell back to the message


class Rewriter:
    """Rewrites a message with the gateway's chat model, as feature `rewrite`."""

    def __init__(
        self,
        client: AsyncOpenAI,
        *,
        model: str,
        user_id: str,
        timeout_s: float,
        cache: gateway.Cache = "auto",
    ):
        self.client, self.model, self.user_id = client, model, user_id
        self.timeout_s, self.cache = timeout_s, cache

    async def rewrite(self, message: str, history: Sequence[str] = ()) -> Rewrite:
        why = reason(message, history)
        if why is None:
            return Rewrite(message, None)
        start = time.perf_counter()
        try:
            response = await asyncio.wait_for(
                gateway.chat(
                    self.client,
                    prompt(message, history),
                    model=self.model,
                    feature="rewrite",
                    user_id=self.user_id,
                    cache=self.cache,
                    max_tokens=120,
                ),
                self.timeout_s,
            )
            query = clean(response.choices[0].message.content or "", message)
            error = None if query else "no usable query in the output"
        except Exception as e:  # noqa: BLE001  # any failure: search the message as typed
            query, error = None, f"{type(e).__name__}: {e}"[:200]
        seconds = time.perf_counter() - start
        return Rewrite(query or message, why, seconds, error)


class Rewriting:
    """A retriever that rewrites first: wraps another (usually an index.Searcher) and searches
    what MODE says. A Conversational retriever (evals.run passes it each item's history)."""

    def __init__(self, inner: Retriever, rewriter: Rewriter, mode: Mode):
        self.inner, self.rewriter, self.mode = inner, rewriter, mode
        self.name = f"{inner.name}-rw-{mode}"
        self.config: dict[str, Any] = {
            **inner.config,
            "rewrite": mode,
            **({"rewrite_model": rewriter.model} if mode in ("llm", "fuse") else {}),
            **({"history": HISTORY} if mode != "none" else {}),
        }
        inner_timings = getattr(inner, "timings", {})
        self.timings: dict[str, list[float]] = {**inner_timings, "rewrite": []}
        self.errors: list[str] = []

    async def search(self, question: str, k: int) -> list[Passage]:
        passages, _ = await self.search_turn(question, (), k)
        return passages

    async def search_turn(
        self, question: str, history: Sequence[str], k: int
    ) -> tuple[list[Passage], list[str]]:
        """The passages, and the queries searched (for the run's record)."""
        queries = await self.queries(question, history)
        lists = [await self.inner.search(q, k) for q in queries]
        return (lists[0] if len(lists) == 1 else index.fuse(lists)[:k]), queries

    async def queries(self, question: str, history: Sequence[str]) -> list[str]:
        if self.mode == "none":
            return [question]
        if self.mode == "concat":
            return [f"{history[-1]} {question}" if history else question]
        rewrite = await self.rewriter.rewrite(question, history)
        if rewrite.reason is not None:
            self.timings["rewrite"].append(rewrite.seconds)
        if rewrite.error:
            self.errors.append(rewrite.error)
        if self.mode == "llm" or rewrite.query == question:
            return [rewrite.query]
        return [question, rewrite.query]
