"""Application configuration loaded from environment variables and optional .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Resolve the project root directory (local-ai-crud-api/)
BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from .env if the file exists (does not override already-set env vars)
load_dotenv(BASE_DIR / ".env")


def _get_float_env(name: str, default: float) -> float:
    """Safely parse a floating-point environment variable."""
    raw_value = os.getenv(name)
    if raw_value is None or raw_value.strip() == "":
        return default
    try:
        return float(raw_value)
    except ValueError:
        return default


def _get_int_env(name: str, default: int) -> int:
    """Safely parse an integer environment variable."""
    raw_value = os.getenv(name)
    if raw_value is None or raw_value.strip() == "":
        return default
    try:
        return int(raw_value)
    except ValueError:
        return default


class Settings:
    """Central settings object used across the application."""

    APP_NAME: str = os.getenv("APP_NAME", "Local AI-Powered CRUD API")
    APP_VERSION: str = os.getenv("APP_VERSION", "1.0.0")
    APP_HOST: str = os.getenv("APP_HOST", "127.0.0.1")
    APP_PORT: int = _get_int_env("APP_PORT", 8000)

    # SQLite database stored inside the project root as database.db by default
    DEFAULT_DB_PATH: Path = BASE_DIR / "database.db"
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")

    # Local Ollama server settings (no external cloud APIs or API keys required)
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
    OLLAMA_TIMEOUT_SECONDS: float = _get_float_env("OLLAMA_TIMEOUT_SECONDS", 120.0)


settings = Settings()
