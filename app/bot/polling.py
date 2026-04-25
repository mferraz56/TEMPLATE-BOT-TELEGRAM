"""Simple long-polling runner using the Telegram HTTP API.

This is intentionally minimal — suitable for development and as
an example. Production bots should prefer webhooks or a robust
library + process manager.
"""
import asyncio
import os
from typing import Callable, Optional
from app.telegram_client import TelegramClient


async def polling_loop(token: Optional[str] = None, interval: float = 2.0, handler: Optional[Callable] = None) -> None:
    client = TelegramClient(token)
    offset: Optional[int] = None
    try:
        while True:
            data = await client.get_updates(offset=offset, timeout=max(1, int(interval)))
            if data.get("ok") and data.get("result"):
                for item in data["result"]:
                    offset = item["update_id"] + 1
                    if handler:
                        asyncio.create_task(handler(item, client))
            await asyncio.sleep(interval)
    finally:
        await client.close()


if __name__ == "__main__":
    from app.bot.handlers import handle_update

    interval = float(os.getenv("TELEGRAM_POLL_INTERVAL", "2"))
    asyncio.run(polling_loop(interval=interval, handler=handle_update))
