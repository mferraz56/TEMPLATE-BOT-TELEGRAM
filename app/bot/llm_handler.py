"""Handlers for LLM-related commands routed from the main handler."""
from typing import Dict
from app.telegram_client import TelegramClient
from app.services.llm import LLMService

llm_service = LLMService()


async def handle_ask(update: Dict, client: TelegramClient) -> None:
    """Handle a `/ask` command delivered as a standard update dict.

    Expected shape: `update["message"]["text"]` contains the command.
    """
    message = update.get("message") or update.get("edited_message")
    if not message:
        return

    chat = message.get("chat")
    if not chat:
        return

    chat_id = chat.get("id")
    text = message.get("text", "")
    query = text[len("/ask"):].strip() if text.startswith("/ask") else text.strip()

    if not query:
        await client.send_message(
            chat_id,
            "Por favor, envie uma pergunta junto com o comando.\nExemplo: /ask O que é Python?",
        )
        return

    user_id = message.get("from", {}).get("id")

    # UX: show typing action while generating
    try:
        await client.send_chat_action(chat_id)
    except Exception:
        pass

    response_text = await llm_service.generate_response(user_id, query)

    # Telegram limits messages to ~4096 chars — split if necessary
    for i in range(0, len(response_text), 4096):
        chunk = response_text[i : i + 4096]
        await client.send_message(chat_id, chunk)


async def handle_clear(update: Dict, client: TelegramClient) -> None:
    message = update.get("message") or update.get("edited_message")
    if not message:
        return

    chat = message.get("chat")
    if not chat:
        return

    chat_id = chat.get("id")
    user_id = message.get("from", {}).get("id")
    llm_service.clear_history(user_id)
    await client.send_message(chat_id, "🗑️ Memória de conversa limpa! Vamos recomeçar.")
