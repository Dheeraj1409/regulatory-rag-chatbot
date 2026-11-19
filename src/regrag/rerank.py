"""Reranking: a cross-encoder rescores the first search's top candidates.

Search (BM25 + vector, fused) is cheap and scores the query and a chunk separately. A
cross-encoder reads the query and the chunk together, so it can tell "the limit for
X" from a chunk that only names X. It is too slow for the whole index, so it rescores
the top CANDIDATES of the first search and leaves the rest in their order.

The gateway has no rerank endpoint, so the model runs here on CPU through ONNX
(fastembed; no torch). Models are downloaded on first use into CACHE (fastembed's
default is the temp directory, which a reboot empties: 1 GB fetched again).
"""

import asyncio
import time
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from regrag.evals import Conversational, Passage, Retriever

# short name -> fastembed model; see `regrag eval --rerank`
MODELS = {
    "minilm": "Xenova/ms-marco-MiniLM-L-6-v2",  # 22M params, English, MS MARCO
    "bge": "BAAI/bge-reranker-base",  # 278M, English + Chinese
    "jina": "jinaai/jina-reranker-v2-base-multilingual",  # 278M, multilingual
}
CANDIDATES = 30  # first-search passages rescored: ~recall@30 is the ceiling
CACHE = Path.home() / ".cache" / "fastembed"


class CrossEncoder:
    """A fastembed cross-encoder, loaded on first use. score() runs in a thread."""

    def __init__(self, name: str, threads: int | None = None):
        self.name, self.model_id, self.threads = name, MODELS[name], threads
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is None:
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            self._model = TextCrossEncoder(
                self.model_id, threads=self.threads, cache_dir=str(CACHE)
            )
        return self._model

    async def score(self, query: str, texts: Sequence[str]) -> list[float]:
        return await asyncio.to_thread(lambda: list(self._load().rerank(query, list(texts))))


def reorder(passages: list[Passage], scores: Sequence[float], n: int) -> list[Passage]:
    """The first N passages sorted by SCORES (ties keep search order), then the rest as
    they were. Each reranked passage carries its cross-encoder score."""
    head = sorted(zip(passages[:n], scores, strict=True), key=lambda ps: -ps[1])
    return [replace(p, score=float(s)) for p, s in head] + passages[n:]


class Reranking:
    """A retriever that reranks: wraps another (an index.Searcher, or a rewrite.Rewriting
    around one) and rescores its top CANDIDATES with a cross-encoder. TEXTS maps a
    chunk id to what the index searched (title + heading + content)."""

    def __init__(
        self,
        inner: Retriever,
        encoder: CrossEncoder,
        texts: dict[int, str],
        candidates: int = CANDIDATES,
    ):
        self.inner, self.encoder, self.texts, self.candidates = inner, encoder, texts, candidates
        self.name = f"{inner.name}-rr-{encoder.name}"
        self.config: dict[str, Any] = {
            **inner.config,
            "rerank": encoder.model_id,
            "candidates": candidates,
        }
        self.timings: dict[str, list[float]] = {**getattr(inner, "timings", {}), "rerank": []}
        self.errors: list[str] = getattr(inner, "errors", [])

    async def search(self, question: str, k: int) -> list[Passage]:
        passages, _ = await self.search_turn(question, (), k)
        return passages

    async def search_turn(
        self, question: str, history: Sequence[str], k: int
    ) -> tuple[list[Passage], list[str]]:
        n = max(k, self.candidates)  # an answer asks for 8, but 30 are rescored
        if isinstance(self.inner, Conversational):
            passages, queries = await self.inner.search_turn(question, history, n)
        else:
            passages, queries = await self.inner.search(question, n), [question]
        # the rewrite, when there is one: it is the standalone English question
        query = queries[-1]
        head = passages[: self.candidates]
        start = time.perf_counter()
        scores = await self.encoder.score(query, [self.texts[p.chunk_id] for p in head])
        self.timings["rerank"].append(time.perf_counter() - start)
        return reorder(passages, scores, len(head))[:k], queries
