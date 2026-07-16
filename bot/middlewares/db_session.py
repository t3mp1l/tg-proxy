"""Middleware that injects an async DB session into each handler."""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from bot.services.proxy_service import sync_after_commit
from db.session import async_session


class DbSessionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with async_session() as session:
            data["session"] = session
            try:
                result = await handler(event, data)
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            # mtg.toml + rolling restart — строго после успешного commit,
            # чтобы rollback транзакции не оставил рассинхрон.
            await sync_after_commit(session, bot=data.get("bot"))
            return result
