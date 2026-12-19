"""Application settings, read from environment variables or a .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_DIR = Path(__file__).resolve().parent


class ScoreWeights(BaseSettings):
    """Weights of the combined compatibility score (Section 4.4 of the proposal)."""

    model_config = SettingsConfigDict(env_prefix="WEIGHT_", env_file=".env", extra="ignore")

    semantic: float = 0.30
    keyword: float = 0.15
    coverage: float = 0.30
    gap: float = 0.15
    experience: float = 0.10


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Intelligent Job Matching and Candidate Ranking System"
    environment: str = "development"
    database_url: str = "sqlite:///./jobmatch.db"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"])

    skills_path: Path = APP_DIR / "data" / "skills.json"

    # Semantic matching. Embeddings are optional: when disabled or when
    # sentence-transformers is not installed, TF-IDF similarity is used.
    enable_embeddings: bool = False
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Matching parameters
    max_gap_distance: float = 4.0  # skill graph distance treated as "fully missing"
    default_top_k: int = 10

    # Simulation Lab
    trace_limit: int = 3000

    # Upload limits
    max_upload_bytes: int = 5 * 1024 * 1024

    # Accounts and security
    secret_key: str = "change-me-in-production-this-key-is-for-development-only"
    token_minutes: int = 60
    login_attempts_per_minute: int = 5
    contact_expiry_days: int = 14

    # Admin account created by the seed script (and at startup when none exists)
    admin_email: str = "admin@jobmatch.local"
    admin_password: str = "admin12345"


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_weights() -> ScoreWeights:
    return ScoreWeights()
