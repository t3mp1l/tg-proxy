"""Simple in-memory throttle middleware to prevent spam.

Защита от утечки памяти: раз в CLEANUP_INTERVAL чистим записи
старше CLEANUP_AGE_SEC — они всё равно не могут заблокировать юзера.
"""

from __future__ import annotations

import time
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

# Записи живут максимум час — после этого юзер заведомо не "в throttle".
CLEANUP_AGE_SEC = 3600.0
# Каждые N вызовов — прогоняем GC по словарю.
CLEANUP_INTERVAL = 1000


class ThrottleMiddleware(BaseMiddleware):
    def __init__(self, rate_limit: float = 0.5) -> None:
        self._rate_limit = rate_limit
        self._last_call: dict[int, float] = {}
        self._calls_since_cleanup = 0

    def _maybe_cleanup(self, now: float) -> None:
        self._calls_since_cleanup += 1
        if self._calls_since_cleanup < CLEANUP_INTERVAL:
            return
        self._calls_since_cleanup = 0
        cutoff = now - CLEANUP_AGE_SEC
        stale = [uid for uid, ts in self._last_call.items() if ts < cutoff]
        for uid in stale:
            del self._last_call[uid]

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None:
            return await handler(event, data)

        now = time.monotonic()
        self._maybe_cleanup(now)

        last = self._last_call.get(user.id, 0.0)
        if now - last < self._rate_limit:
            return None  # silently drop

        self._last_call[user.id] = now
        return await handler(event, data)
