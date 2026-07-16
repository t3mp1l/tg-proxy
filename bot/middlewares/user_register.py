"""Middleware that ensures the user exists in DB (auto-register on first message)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TgUser
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from bot.config import settings
from db.models.user import User


class UserRegisterMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        session: AsyncSession = data["session"]
        tg_user: TgUser | None = data.get("event_from_user")

        if tg_user is not None:
            result = await session.execute(
                select(User)
                .where(User.id == tg_user.id)
                .options(selectinload(User.subscription), selectinload(User.secret))
            )
            db_user = result.scalar_one_or_none()

            if db_user is None:
                db_user = User(
                    id=tg_user.id,
                    username=tg_user.username,
                    first_name=tg_user.first_name,
                )
                session.add(db_user)
                await session.flush()
            else:
                if db_user.username != tg_user.username:
                    db_user.username = tg_user.username
                if db_user.first_name != tg_user.first_name:
                    db_user.first_name = tg_user.first_name

            # Таймстамп активности — используется для DAU-метрики.
            db_user.last_seen_at = datetime.now(timezone.utc)

            # Забаненные юзеры: бот молча игнорирует их сообщения.
            # Исключение: админы не блокируются, чтобы не отрезать себе доступ случайно.
            if db_user.is_banned and tg_user.id not in settings.admin_id_list:
                return None

            data["db_user"] = db_user

        return await handler(event, data)
