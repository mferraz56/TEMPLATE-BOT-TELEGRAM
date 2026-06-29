"""FastAPI application exposing a webhook endpoint for Telegram.

This file provides a minimal webhook receiver that delegates
processing to the template handlers in `app.bot`.
"""
from fastapi import FastAPI, Request
import logging
from app.config import settings
from app.telegram_client import TelegramClient
from app.bot.handlers import handle_update

app = FastAPI()
logger = logging.getLogger(__name__)
# Ensure a TelegramClient is present on app.state even when startup events
# are not executed (tests may instantiate TestClient without running startup).
try:
    app.state.telegram_client = TelegramClient()
except Exception:
    # If client creation fails at import time, leave creation to startup handler
    logger.debug("TelegramClient not created at import time; will be created on startup")


@app.on_event("startup")
async def startup():
    app.state.telegram_client = TelegramClient()
    # If webhook mode is configured and a webhook base URL is provided,
    # register the webhook with Telegram on startup.
    try:
        if settings.telegram_mode and settings.telegram_mode.lower() == "webhook":
            base = getattr(settings, "telegram_webhook_base", "")
            if base:
                path = settings.telegram_webhook_path or "/telegram/webhook"
                # build full webhook URL robustly
                if path.startswith("/"):
                    webhook_url = base.rstrip("/") + path
                else:
                    webhook_url = base.rstrip("/") + "/" + path
                client: TelegramClient = app.state.telegram_client
                if not getattr(client, "_noop", False):
                    res = await client.set_webhook(webhook_url)
                    logger.info("set_webhook result: %s", res)
                else:
                    logger.info("Skipping set_webhook because TelegramClient is noop")
    except Exception as exc:  # pragma: no cover - network/permission errors are environmental
        logger.exception("Error while setting Telegram webhook: %s", exc)


@app.on_event("shutdown")
async def shutdown():
    await app.state.telegram_client.close()


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post(settings.telegram_webhook_path)
async def telegram_webhook(request: Request):
    update = await request.json()
    client: TelegramClient = app.state.telegram_client
    # run handlers in background to avoid blocking webhook response
    import asyncio

    asyncio.create_task(handle_update(update, client))
    return {"ok": True}
