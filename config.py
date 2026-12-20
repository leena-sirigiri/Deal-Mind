"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Central configuration for DealMind."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-in-production-dealmind")
    DATABASE_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "dealmind.db"))

    # Groq LLM configuration
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
    GROQ_TIMEOUT = int(os.getenv("GROQ_TIMEOUT", "30"))

    # Hindsight by Vectorize configuration
    HINDSIGHT_BASE_URL = os.getenv(
        "HINDSIGHT_BASE_URL", "https://api.hindsight.vectorize.io"
    ).strip()
    HINDSIGHT_API_KEY = os.getenv("HINDSIGHT_API_KEY", "").strip()
    HINDSIGHT_TIMEOUT = int(os.getenv("HINDSIGHT_TIMEOUT", "30"))

    # Flask session security defaults
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = 86400 * 7  # 7 days
