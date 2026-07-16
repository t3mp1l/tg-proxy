"""
Notification jobs for subscription lifecycle.

- pre_expire: 2-3 days before expiry for paid subscriptions
- expire: around the expiry moment for trial and paid subscriptions
- revoke: 1 hour after expiry, disable user in Marzban
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import and_, exists, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.keyboards.main import renew_keyboard
from bot.services.alerts import alert
from bot.services.vpn_service import disable_vpn_access
from bot.texts import ru
from db.models.notification import NotificationSent, NotificationType
from db.models.subscription import Subscription

logger = logging.getLogger(__name__)


async def _send(bot: Bot, user_id: int, text: str, keyboard=None) -> bool:
    try:
        await bot.send_message(
            user_id, text, parse_mode="HTML", reply_markup=keyboard,
        )
        return True
    except TelegramAPIError as e:
        logger.warning("Не удалось отправить уведомление user=%d: %s", user_id, e)
        return False


async def notify_pre_expire(bot: Bot, session_factory: async_sessionmaker) -> None:
    try:
        await _notify_pre_expire_inner(bot, session_factory)
    except Exception as e:
        logger.exception("notify_pre_expire failed")
        await alert(
            bot, "SCHEDULER", "notify_pre_expire failed",
            f"err={type(e).__name__}: {e}",
        )


async def _notify_pre_expire_inner(bot: Bot, session_factory: async_sessionmaker) -> None:
    now = datetime.now(timezone.utc)
    window_start = now + timedelta(days=2)
    window_end = now + timedelta(days=3)

    async with session_factory() as session:
        already_notified = (
            select(NotificationSent.user_id)
            .where(
                NotificationSent.type == NotificationType.PRE_EXPIRE,
                NotificationSent.subscription_id == Subscription.id,
            )
            .correlate(Subscription)
        )
        stmt = select(Subscription).where(
            and_(
                Subscription.is_trial.is_(False),
                Subscription.expires_at >= window_start,
                Subscription.expires_at <= window_end,
                ~exists(already_notified),
            )
        )
        result = await session.execute(stmt)
        subs = result.scalars().all()

        for sub in subs:
            expires_str = sub.expires_at.strftime("%d.%m.%Y %H:%M")
            sent = await _send(
                bot, sub.user_id,
                ru.NOTIFY_PRE_EXPIRE.format(expires_at=expires_str),
                keyboard=renew_keyboard(),
            )
            if sent:
                session.add(NotificationSent(
                    user_id=sub.user_id,
                    subscription_id=sub.id,
                    type=NotificationType.PRE_EXPIRE,
                ))

        if subs:
            await session.commit()
            logger.info("pre_expire: отправлено %d уведомлений", len(subs))


async def notify_expire(bot: Bot, session_factory: async_sessionmaker) -> None:
    try:
        await _notify_expire_inner(bot, session_factory)
    except Exception as e:
        logger.exception("notify_expire failed")
        await alert(
            bot, "SCHEDULER", "notify_expire failed",
            f"err={type(e).__name__}: {e}",
        )


async def _notify_expire_inner(bot: Bot, session_factory: async_sessionmaker) -> None:
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(hours=1)

    async with session_factory() as session:
        already_notified = (
            select(NotificationSent.user_id)
            .where(
                NotificationSent.type == NotificationType.EXPIRE,
                NotificationSent.subscription_id == Subscription.id,
            )
            .correlate(Subscription)
        )
        stmt = select(Subscription).where(
            and_(
                Subscription.expires_at >= window_start,
                Subscription.expires_at <= now,
                ~exists(already_notified),
            )
        )
        result = await session.execute(stmt)
        subs = result.scalars().all()

        for sub in subs:
            text = ru.NOTIFY_EXPIRE_TRIAL if sub.is_trial else ru.NOTIFY_EXPIRE_PAID
            sent = await _send(bot, sub.user_id, text, keyboard=renew_keyboard())
            if sent:
                session.add(NotificationSent(
                    user_id=sub.user_id,
                    subscription_id=sub.id,
                    type=NotificationType.EXPIRE,
                ))

        if subs:
            await session.commit()
            logger.info("expire: отправлено %d уведомлений", len(subs))


async def revoke_expired(bot: Bot, session_factory: async_sessionmaker) -> None:
    try:
        await _revoke_expired_inner(bot, session_factory)
    except Exception as e:
        logger.exception("revoke_expired failed")
        await alert(
            bot, "SCHEDULER", "revoke_expired failed",
            f"err={type(e).__name__}: {e}",
        )


async def _revoke_expired_inner(bot: Bot, session_factory: async_sessionmaker) -> None:
    now = datetime.now(timezone.utc)
    threshold = now - timedelta(hours=1)

    async with session_factory() as session:
        stmt = select(Subscription.user_id).where(
            Subscription.expires_at < threshold,
        )
        result = await session.execute(stmt)
        user_ids = list(result.scalars().all())

        for user_id in user_ids:
            await disable_vpn_access(user_id)
            await _send(bot, user_id, ru.NOTIFY_REVOKED)

        if user_ids:
            await session.commit()
            logger.info("revoke_expired: отозван доступ у %d пользователей", len(user_ids))
