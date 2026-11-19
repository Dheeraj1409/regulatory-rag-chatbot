"""Settings, from the environment and .env (see .env.example)."""

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://rag:rag@127.0.0.1:5434/rag"
    corpus_dir: Path = Path("corpus")  # manifest.csv and pdfs/, relative to where regrag runs
    gateway_url: str = "http://127.0.0.1:8000/v1"
    gateway_api_key: SecretStr
    gateway_timeout_s: float = 60.0
    embed_model: str = "nomic-embed-text"
    # The local llama3.2 behind "standard" is fine for wiring. The spec's faithfulness target
    # needs a stronger model, which waits on a hosted provider in the gateway.
    chat_model: str = "standard"
    # Rewrites follow-ups and Hinglish before search (Topic 8). A small model is enough; on
    # local CPU llama3.2 a rewrite takes 2-6 s, so the timeout is generous until a hosted one.
    rewrite_model: str = "standard"
    rewrite_timeout_s: float = 15.0
    # Answers (Topic 10), written by chat_model. The prompt and the answer must fit the model's
    # context window: Ollama's is 4096 tokens unless its server sets OLLAMA_CONTEXT_LENGTH (keep
    # this equal to it, and to the gateway's OLLAMA_CONTEXT_WINDOW). Passages that don't fit are
    # left out, lowest ranked first.
    answer_context_tokens: int = 4096
    answer_max_tokens: int = 400  # 6 sentences of JSON take ~250
    # A Hugging Face repo with the answer model's tokenizer.json, to count the prompt's tokens
    # exactly (an ungated copy of llama3.2's). Unset: estimated at 2.5 characters a token.
    answer_tokenizer: str | None = "unsloth/Llama-3.2-3B-Instruct"
    # Given to the answer step. 3 won the 3/5/8 eval with llama3.2 (5 tied on evidence cited and
    # costs 50% more tokens; 8 lost: +8 / -20 questions). Re-run it when the model changes.
    answer_passages: int = 3
    # Grades the answers in answer evals (Topic 11). "pro" is llama3.2 until the gateway has a
    # hosted model: the same model that wrote the answers, so it may favour them. Measured
    # against hand labels before its numbers are trusted (`regrag review`).
    judge_model: str = "pro"
    # The date amendments are judged in force on (Topic 12). Unset: today. Evals record it, so a
    # run can be repeated as of the same day.
    as_of: date | None = None
    # The chat API's reranker (Topic 13), a name in rerank.MODELS. Unset: none, because BGE
    # takes ~15 s on this CPU. Without it answers are never High and the off-topic refusal
    # (BGE score < -5) is off: set it to bge where there's a GPU or a hosted reranker.
    chat_rerank: str | None = None
    index_poll_s: float = 30.0  # the API checks the active index (and its connections) this often
    reload_grace_s: float = 180.0  # a replaced pipeline's turns finish (~50 s each on CPU)
    # The answer model's price per million tokens, for `regrag stats`; 0 for a local model.
    answer_price_in: float = 0.0
    answer_price_out: float = 0.0


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]  # the key comes from the environment
