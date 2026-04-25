"""Example handlers for incoming Telegram updates.

Keep these small and replaceable in downstream projects.
"""
from typing import Dict
from app.telegram_client import TelegramClient


async def handle_update(update: Dict, client: TelegramClient) -> None:
    """Very small, opinionated handler: echoes text messages back.

    Downstream projects should replace this with their own routing.
    """
    message = update.get("message") or update.get("edited_message")
    if not message:
        return

    chat = message.get("chat")
    if not chat:
        return

    chat_id = chat.get("id")
    text = message.get("text")
    if text and chat_id:
        # echo back
        await client.send_message(chat_id, f"Echo: {text}")
