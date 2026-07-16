"""T15–T16: integration-тесты планировщика."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from aiogram import Bot
from sqlalchemy import select

from bot.scheduler.notifications import notify_pre_expire, revoke_expired
from bot.services.proxy_service import grant_access
from db.models.secret import Secret
from tests.conftest import make_subscription, make_user


async def test_t15_pre_expire_not_duplicated(session_factory):
    """T15. notify_pre_expire не дублирует уведомления (NotificationSent guard)."""
    async with session_factory() as s:
        await make_user(s, user_id=1)
        exp = datetime.now(timezone.utc) + timedelta(days=2, hours=12)
        await make_subscription(s, 1, expires_at=exp, is_trial=False)
        await s.commit()

    bot = AsyncMock(spec=Bot)
    bot.send_message = AsyncMock()

    await notify_pre_expire(bot, session_factory)
    assert bot.send_message.call_count == 1

    bot.send_message.reset_mock()
    await notify_pre_expire(bot, session_factory)
    assert bot.send_message.call_count == 0


async def test_t16_revoke_expired_batch_syncs_once(session_factory, mock_mtg):
    """T16. revoke_expired: отзывает доступ у всех, SIGHUP вызывается ровно раз на батч."""
    async with session_factory() as s:
        for uid in (1, 2, 3):
            await make_user(s, user_id=uid)
            await make_subscription(
                s, uid,
                expires_at=datetime.now(timezone.utc) - timedelta(hours=2),
            )
            await grant_access(s, uid)
        await s.commit()

    mock_mtg["regen"].reset_mock()
    mock_mtg["reload"].reset_mock()

    bot = AsyncMock(spec=Bot)
    bot.send_message = AsyncMock()

    await revoke_expired(bot, session_factory)

    async with session_factory() as s:
        result = await s.execute(select(Secret).where(Secret.is_active.is_(True)))
        assert result.scalars().all() == []

    # Один SIGHUP на батч.
    assert mock_mtg["reload"].call_count == 1
    assert mock_mtg["regen"].call_count == 1
