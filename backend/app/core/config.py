"""App settings from environment variables / backend/.env."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # extra="ignore": .env may hold keys this code doesn't use.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    max_frame_width: int = 640
    max_frame_height: int = 480
    max_frame_bytes: int = 640 * 480 * 2

    # Google Gemini. SecretStr keeps the key out of reprs/logs.
    ai_api_key: SecretStr | None = None
    # Tried in order; next one used when a model is overloaded or times out.
    # Order from live runs on 2026-11-12: 3.8-flash failed 8/8 (503/504), 3.5-flash mostly OK.
    ai_models: str = "gemini-3.5-flash,gemini-3.6-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.7-flash"  # 2026-12-13: quota is per model; 2.5-* are retired (404)
    # Anthropic Claude: used FIRST when ANTHROPIC_API_KEY is set (better Egyptian Arabic);
    # Gemini above is then the backup. Put the key in backend/.env only.
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-opus-5-5"
    anthropic_effort: str = "low"  # low | medium | high: higher = slower, more careful
    ai_timeout_s: float = 25.0  # per model attempt (3.5-flash measured up to ~20 s on 2026-12-13)

    # Speech. "edge" = Microsoft neural voice via edge-tts (online, unofficial, free);
    # Piper (offline) is always the fallback. "piper" = offline only.
    tts_en_engine: Literal["edge", "piper"] = "edge"
    tts_en_edge_voice: str = "en-US-AvaNeural"
    tts_ar_engine: Literal["edge", "piper"] = "edge"
    tts_ar_edge_voice: str = "ar-EG-SalmaNeural"  # Egyptian
    tts_online_timeout_s: float = 5.0  # slower than this -> Piper
    # Offline Piper voices (fallback). Voice files live outside the repo.
    tts_voice_dir: str = "~/.cache/veo/piper"
    tts_voice_en: str = "en_US-lessac-medium"
    tts_voice_ar: str = "ar_JO-kareem-medium"
    tts_max_chars: int = 3000

    # VEO's own translator (Milestone 2 model folder). Empty = off (the AI provider translates).
    mt_model_dir: str = ""
    mt_model_id: str = "Yousuf-Idrees-135/veo-marian-en-arz"

    # Last-capture conversation context (memory only).
    context_ttl_s: int = 600
    context_max_turns: int = 6


@lru_cache
def get_settings() -> Settings:
    return Settings()
