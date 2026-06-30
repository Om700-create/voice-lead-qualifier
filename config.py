"""
config.py
---------
Centralized application configuration using Pydantic Settings.
Loads values from environment variables / .env file, with sane,
fully-offline defaults so the app runs with zero configuration.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    """Application-wide settings, all overridable via environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- General ---
    APP_NAME: str = "Voice Lead Qualifier"
    APP_ENV: str = Field(default="development")
    DEBUG: bool = Field(default=True)

    # --- Paths ---
    BASE_DIR: Path = BASE_DIR
    LOG_DIR: Path = BASE_DIR / "logs"
    EXPORT_DIR: Path = BASE_DIR / "exports"
    ASSETS_DIR: Path = BASE_DIR / "assets"

    # --- Speech-to-Text (Whisper, offline) ---
    WHISPER_MODEL_SIZE: str = Field(default="base")  # tiny, base, small, medium, large
    WHISPER_LANGUAGE: str = Field(default="en")
    SAMPLE_RATE: int = Field(default=16000)
    RECORD_SECONDS: int = Field(default=5)

    # --- Text-to-Speech (pyttsx3, offline) ---
    TTS_RATE: int = Field(default=175)
    TTS_VOLUME: float = Field(default=1.0)
    TTS_VOICE_INDEX: int = Field(default=0)

    # --- Logging ---
    LOG_LEVEL: str = Field(default="INFO")
    LOG_ROTATION: str = Field(default="5 MB")
    LOG_RETENTION: str = Field(default="14 days")

    # --- Business Logic ---
    BUDGET_THRESHOLD_USD: int = Field(default=10_000)
    TIMELINE_MONTHS: int = Field(default=3)

    YES_WORDS: List[str] = Field(
        default=[
            "yes", "yeah", "yep", "yup", "sure", "absolutely", "correct",
            "of course", "definitely", "indeed", "affirmative", "certainly",
            "right", "true", "ya", "totally",
        ]
    )
    NO_WORDS: List[str] = Field(
        default=[
            "no", "nope", "never", "not really", "dont think so",
            "don't think so", "maybe later", "negative", "nah", "not yet",
            "not at all", "no way",
        ]
    )

    FUZZY_MATCH_THRESHOLD: int = Field(default=80)  # 0-100, rapidfuzz score cutoff


settings = Settings()

# Ensure runtime directories exist on import.
for _dir in (settings.LOG_DIR, settings.EXPORT_DIR):
    _dir.mkdir(parents=True, exist_ok=True)
