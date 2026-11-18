"""Settings, from the environment and .env (see .env.example)."""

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


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]  # the key comes from the environment
