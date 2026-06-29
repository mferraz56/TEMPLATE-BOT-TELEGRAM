"""Lightweight config for the template (env-driven).

This module will attempt to load a local `.env` (project root) if present
so developers can run the template without exporting variables manually.
It also strips inline `# comments` when reading values so common mistakes
in `.env` files (like `KEY=value  # comment`) don't leak into runtime.
"""
import os
import logging
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None


def _load_dotenv_if_present() -> None:
    root = Path(__file__).resolve().parent.parent
    env_path = root / ".env"
    if load_dotenv and env_path.exists():
        load_dotenv(env_path)
        logging.getLogger(__name__).info("Loaded environment from %s", env_path)


def _getenv(key: str, default: str | None = None) -> str | None:
    v = os.getenv(key, default)
    if isinstance(v, str) and "#" in v:
        v = v.split("#", 1)[0].strip()
    return v


_load_dotenv_if_present()


class Settings:
    telegram_bot_token: str = _getenv("TELEGRAM_BOT_TOKEN", "") or ""
    telegram_mode: str = _getenv("TELEGRAM_MODE", "polling") or "polling"
    telegram_poll_interval: float = float(_getenv("TELEGRAM_POLL_INTERVAL", "2") or 2)
    telegram_webhook_path: str = _getenv("TELEGRAM_WEBHOOK_PATH", "/telegram/webhook") or "/telegram/webhook"
    telegram_webhook_base: str = _getenv("TELEGRAM_WEBHOOK_BASE", "") or ""
    app_host: str = _getenv("APP_HOST", "0.0.0.0") or "0.0.0.0"
    app_port: int = int(_getenv("APP_PORT", "8000") or 8000)
    redis_url: str = _getenv("REDIS_URL", "redis://redis:6379/0") or "redis://redis:6379/0"
    celery_broker_url: str = _getenv("CELERY_BROKER_URL", "redis://redis:6379/1") or "redis://redis:6379/1"
    # LLM configuration
    llm_provider: str = _getenv("LLM_PROVIDER", "openai") or "openai"
    llm_model: str = _getenv("LLM_MODEL", "gpt-4o-mini") or "gpt-4o-mini"
    llm_api_key: str | None = _getenv("LLM_API_KEY", None)
    llm_fallback_provider: str | None = _getenv("LLM_FALLBACK_PROVIDER", None)
    llm_fallback_model: str | None = _getenv("LLM_FALLBACK_MODEL", None)
    ollama_api_base: str | None = _getenv("OLLAMA_API_BASE", None)
    llm_api_base: str | None = _getenv("LLM_API_BASE", None)
    llm_system_prompt: str = _getenv("LLM_SYSTEM_PROMPT", "You are a helpful assistant.") or "You are a helpful assistant."


settings = Settings()
