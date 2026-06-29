"""Telegram client with optional python-telegram-bot integration.

Prefer the official `telegram.Bot` when available; otherwise use a
lightweight HTTP fallback implemented with `httpx`.
"""
from typing import Any, Dict, Optional
import inspect
import logging
import httpx
from .config import settings

try:
    from telegram import Bot as PTBot
    from telegram.error import TelegramError as PTTelegramError
    HAS_PTB = True
except Exception:
    PTBot = None
    PTTelegramError = Exception
    HAS_PTB = False

BASE_URL = "https://api.telegram.org"


class TelegramClient:
    def __init__(self, token: Optional[str] = None):
        self.logger = logging.getLogger(__name__)
        self.token = token or settings.telegram_bot_token
        # If no token is configured, use a noop client so the app can start
        # and tests can run without requiring a real Telegram token.
        if not self.token:
            self.logger.warning("TELEGRAM_BOT_TOKEN not set: TelegramClient will be a noop client")
            self._noop = True
            self._using_ptb = False
            self._bot = None
            self.base = None
            self._http_client = None
            return

        self._noop = False
        self._using_ptb = HAS_PTB
        if self._using_ptb:
            self._bot = PTBot(self.token)
            self._http_client = None
            self.base = None
        else:
            self._bot = None
            self.base = f"{BASE_URL}/bot{self.token}"
            self._http_client = httpx.AsyncClient(timeout=10.0)

    async def send_message(self, chat_id: int, text: str, parse_mode: Optional[str] = None) -> Dict[str, Any]:
        if getattr(self, "_noop", False):
            self.logger.debug("noop send_message called; skipping actual send")
            return {"ok": False, "description": "TELEGRAM_BOT_TOKEN not configured"}

        if self._using_ptb:
            try:
                send = self._bot.send_message
                # PTB may expose sync or async methods depending on version
                res = send(chat_id=chat_id, text=text, parse_mode=parse_mode) if parse_mode is not None else send(chat_id=chat_id, text=text)
                if inspect.isawaitable(res):
                    msg = await res
                else:
                    msg = res
                try:
                    return {"ok": True, "result": msg.to_dict() if hasattr(msg, "to_dict") else msg}
                except Exception:
                    return {"ok": True, "result": msg}
            except PTTelegramError:
                raise
        else:
            payload: Dict[str, Any] = {"chat_id": chat_id, "text": text}
            if parse_mode:
                payload["parse_mode"] = parse_mode
            r = await self._http_client.post(f"{self.base}/sendMessage", json=payload)
            r.raise_for_status()
            return r.json()

    async def send_chat_action(self, chat_id: int, action: str = "typing") -> Dict[str, Any]:
        """Send a chat action (e.g., typing) to a chat.

        This mirrors the behavior of `send_message` using PTB when available
        or the HTTP API fallback.
        """
        if getattr(self, "_noop", False):
            self.logger.debug("noop send_chat_action called; skipping")
            return {"ok": False, "description": "TELEGRAM_BOT_TOKEN not configured"}

        if self._using_ptb:
            try:
                send_action = getattr(self._bot, "send_chat_action", None) or getattr(self._bot, "sendChatAction", None)
                if send_action is None:
                    return {"ok": False, "description": "send_chat_action not supported by installed python-telegram-bot"}
                res = send_action(chat_id=chat_id, action=action)
                if inspect.isawaitable(res):
                    res = await res
                try:
                    return {"ok": True, "result": res.to_dict() if hasattr(res, "to_dict") else res}
                except Exception:
                    return {"ok": True, "result": res}
            except PTTelegramError:
                raise
        else:
            r = await self._http_client.post(f"{self.base}/sendChatAction", json={"chat_id": chat_id, "action": action})
            r.raise_for_status()
            return r.json()

    async def delete_message(self, chat_id: int, message_id: int) -> Dict[str, Any]:
        """Delete a message in a chat by message_id."""
        if getattr(self, "_noop", False):
            self.logger.debug("noop delete_message called; skipping")
            return {"ok": False, "description": "TELEGRAM_BOT_TOKEN not configured"}

        if self._using_ptb:
            try:
                delete_fn = getattr(self._bot, "delete_message", None)
                if delete_fn is None:
                    return {"ok": False, "description": "delete_message not supported by installed python-telegram-bot"}
                res = delete_fn(chat_id=chat_id, message_id=message_id)
                if inspect.isawaitable(res):
                    res = await res
                try:
                    return {"ok": True, "result": res.to_dict() if hasattr(res, "to_dict") else res}
                except Exception:
                    return {"ok": True, "result": res}
            except PTTelegramError:
                raise
        else:
            r = await self._http_client.post(f"{self.base}/deleteMessage", json={"chat_id": chat_id, "message_id": message_id})
            r.raise_for_status()
            return r.json()

    async def get_updates(self, offset: Optional[int] = None, timeout: int = 20) -> Dict[str, Any]:
        if getattr(self, "_noop", False):
            self.logger.debug("noop get_updates called; returning empty result")
            return {"ok": True, "result": []}

        if self._using_ptb:
            get_updates = getattr(self._bot, "get_updates", None)
            if get_updates is None:
                return {"ok": False, "result": []}
            res = get_updates(offset=offset, timeout=timeout)
            if inspect.isawaitable(res):
                updates = await res
            else:
                updates = res
            result = []
            for u in updates:
                try:
                    result.append(u.to_dict() if hasattr(u, "to_dict") else u)
                except Exception:
                    result.append(u)
            return {"ok": True, "result": result}
        else:
            params: Dict[str, Any] = {"timeout": timeout}
            if offset is not None:
                params["offset"] = offset
            r = await self._http_client.get(f"{self.base}/getUpdates", params=params)
            r.raise_for_status()
            return r.json()

    async def set_webhook(self, url: str) -> Dict[str, Any]:
        """Set the webhook URL for this bot.

        Returns the parsed API response or a descriptive dict when noop.
        """
        if getattr(self, "_noop", False):
            self.logger.debug("noop set_webhook called; skipping")
            return {"ok": False, "description": "TELEGRAM_BOT_TOKEN not configured"}

        if self._using_ptb:
            set_hook = getattr(self._bot, "set_webhook", None)
            if set_hook is None:
                return {"ok": False, "description": "set_webhook not supported by installed python-telegram-bot"}
            res = set_hook(url=url)
            if inspect.isawaitable(res):
                res = await res
            try:
                return {"ok": True, "result": res.to_dict() if hasattr(res, "to_dict") else res}
            except Exception:
                return {"ok": True, "result": res}
        else:
            r = await self._http_client.post(f"{self.base}/setWebhook", json={"url": url})
            r.raise_for_status()
            return r.json()

    async def delete_webhook(self) -> Dict[str, Any]:
        """Remove the webhook for this bot."""
        if getattr(self, "_noop", False):
            self.logger.debug("noop delete_webhook called; skipping")
            return {"ok": False, "description": "TELEGRAM_BOT_TOKEN not configured"}

        if self._using_ptb:
            del_hook = getattr(self._bot, "delete_webhook", None)
            if del_hook is None:
                return {"ok": False, "description": "delete_webhook not supported by installed python-telegram-bot"}
            res = del_hook()
            if inspect.isawaitable(res):
                res = await res
            try:
                return {"ok": True, "result": res.to_dict() if hasattr(res, "to_dict") else res}
            except Exception:
                return {"ok": True, "result": res}
        else:
            r = await self._http_client.post(f"{self.base}/deleteWebhook")
            r.raise_for_status()
            return r.json()

    async def close(self) -> None:
        if getattr(self, "_noop", False):
            return None

        if self._using_ptb:
            close_fn = getattr(self._bot, "close", None)
            if close_fn:
                res = close_fn()
                if inspect.isawaitable(res):
                    await res
            sess = getattr(self._bot, "session", None)
            if sess:
                close_fn2 = getattr(sess, "close", None)
                if close_fn2:
                    res2 = close_fn2()
                    if inspect.isawaitable(res2):
                        await res2
        else:
            await self._http_client.aclose()


__all__ = ["TelegramClient"]
