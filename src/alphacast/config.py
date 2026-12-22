"""Configuration, model defaults, and shared validation helpers for AlphaCast."""

from __future__ import annotations

import os
import pathlib
import re

TICKER_PATTERN = re.compile(r"^[A-Z]{1,5}([.\-][A-Z]{1,2})?$")

DEFAULT_ROOT_MODEL = "gemini-4-live"
DEFAULT_PODCAST_MODEL = "gemini-3.8-flash"
DEFAULT_TTS_MODEL = "gemini-3.8-flash-tts"


def validate_ticker(ticker: str) -> str:
    """Normalize and validate a US equity ticker symbol (e.g., NVDA, BRK.B)."""
    cleaned = str(ticker).strip().upper()
    if not TICKER_PATTERN.match(cleaned):
        raise ValueError(
            f"Ticker '{cleaned}' is not a valid US stock ticker format (e.g., NVDA, BRK.B)."
        )
    return cleaned


def get_root_model() -> str:
    """Return the configured root coordinator model ID."""
    return os.getenv("ALPHACAST_ROOT_MODEL", DEFAULT_ROOT_MODEL).strip() or DEFAULT_ROOT_MODEL


def get_podcast_model() -> str:
    """Return the configured podcast producer sub-agent model ID."""
    return (
        os.getenv("ALPHACAST_PODCAST_MODEL", DEFAULT_PODCAST_MODEL).strip() or DEFAULT_PODCAST_MODEL
    )


def get_tts_model() -> str:
    """Return the configured Gemini multi-speaker TTS model ID."""
    return os.getenv("ALPHACAST_TTS_MODEL", DEFAULT_TTS_MODEL).strip() or DEFAULT_TTS_MODEL


def get_mock_data_dir() -> pathlib.Path:
    """Resolve the local mock_data fixtures directory."""
    env_override = os.getenv("ALPHACAST_MOCK_DATA_DIR")
    if env_override:
        return pathlib.Path(env_override).expanduser().resolve()

    # Check repository root relative to src/alphacast/config.py -> ../../..
    repo_candidate = pathlib.Path(__file__).resolve().parents[2] / "mock_data"
    if repo_candidate.exists():
        return repo_candidate

    # Fallback to current working directory
    cwd_candidate = pathlib.Path.cwd() / "mock_data"
    return cwd_candidate
