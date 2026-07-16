"""
Subscription service — activate/extend subscriptions after payment.

Shared logic called by all payment providers after successful payment.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.texts import ru
from bot.services.vpn_service import ensure_vpn_access, sync_vpn_expiry
from db.models.notification import NotificationSent
from db.models.payment import Tariff
from db.models.referral import Referral
from db.models.subscription import Subscription
from db.models.user import User

logger = logging.getLogger(__name__)

TARIFF_DAYS: dict[Tariff, int] = {
    Tariff.MONTH_1: 30,
    Tariff.MONTH_3: 90,
    Tariff.MONTH_12: 365,
}

TARIFF_PRICE_RUB: dict[Tariff, int] = {
    Tariff.MONTH_1: 149,
    Tariff.MONTH_3: 399,
    Tariff.MONTH_12: 1290,
}

# Stars prices (approximate RUB equivalent, adjusted for ~30% Telegram commission)
TARIFF_PRICE_STARS: dict[Tariff, int] = {
    Tariff.MONTH_1: 150,
    Tariff.MONTH_3: 400,
    Tariff.MONTH_12: 1300,
}

# Бонус рефу в момент клика нового юзера по реф-ссылке (без оплаты).
REFERRAL_JOIN_BONUS_DAYS = 3
# Потолок на число успешно выданных join-бонусов одному рефу за всё время.
# Защищает от примитивного абьюза фейковыми аккаунтами.
MAX_JOIN_BONUS_REFERRALS = 20


async def activate_subscription(
    session: AsyncSession,
    user_id: int,
    tariff: Tariff,
) -> Subscription:
    """Activate or extend a subscription after successful payment.

    - If no subscription exists, create one.
    - If subscription exists, stack: expires_at = max(now, expires_at) + tariff_days.
    - If secret was revoked (expired sub), restore proxy access.
    - If no secret at all, grant new access.
    - Платная подписка автоматически открывает relay (`relay_unlocked=True`).

    Returns the updated Subscription.
    """
    now = datetime.now(timezone.utc)
    days = TARIFF_DAYS[tariff]

    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == user_id)
    )
    sub = sub_result.scalar_one_or_none()

    if sub is None:
        sub = Subscription(
            user_id=user_id,
            expires_at=now + timedelta(days=days),
            is_trial=False,
            trial_unlocked=True,
            relay_unlocked=True,
        )
        session.add(sub)
    elif sub.is_trial:
        # Переход с триала на платную — expires_at = now + tariff_days.
        # Не суммируем остаток триала (unfair accounting), платная начинается
        # с чистого листа на полный срок.
        sub.expires_at = now + timedelta(days=days)
        sub.is_trial = False
        sub.trial_unlocked = True
        sub.relay_unlocked = True
    else:
        # Обычное продление/апгрейд — суммируем.
        base = max(now, sub.expires_at)
        sub.expires_at = base + timedelta(days=days)
        sub.trial_unlocked = True
        sub.relay_unlocked = True

    await session.flush()

    # После продления — сбросить старые уведомления, чтобы новые уведомления
    # о скором истечении пришли по новому expires_at.
    await session.execute(
        delete(NotificationSent).where(NotificationSent.subscription_id == sub.id)
    )
    await session.flush()

    # Ensure proxy access
    await sync_vpn_expiry(session, user_id)

    logger.info(
        "Activated subscription for user %d: tariff=%s, expires_at=%s",
        user_id, tariff, sub.expires_at,
    )
    return sub


async def _safe_send(bot: Bot | None, user_id: int, text: str) -> None:
    if bot is None:
        return
    try:
        await bot.send_message(user_id, text, parse_mode="HTML")
    except TelegramAPIError as e:
        logger.warning("Не удалось отправить уведомление user=%d: %s", user_id, e)


async def grant_referral_join_bonus(
    session: AsyncSession,
    referrer_id: int,
    referral: Referral,
    bot: Bot | None = None,
) -> bool:
    """Начислить рефу +3 дня в момент клика реферала по ссылке.

    Идемпотентно в пределах одного Referral: если у referral уже
    join_bonus_granted=True, ничего не делаем.

    При достижении лимита `MAX_JOIN_BONUS_REFERRALS`:
      - бонус не начисляется
      - реф уведомляется **один раз** (User.referral_limit_notified
        гарантирует отсутствие повторов)

    Returns True если бонус начислен.
    """
    if referral.join_bonus_granted:
        return False

    count_result = await session.execute(
        select(func.count()).where(
            Referral.referrer_id == referrer_id,
            Referral.join_bonus_granted.is_(True),
        )
    )
    granted_count = count_result.scalar() or 0

    if granted_count >= MAX_JOIN_BONUS_REFERRALS:
        referrer_result = await session.execute(
            select(User).where(User.id == referrer_id)
        )
        referrer = referrer_result.scalar_one_or_none()
        if referrer is not None and not referrer.referral_limit_notified:
            referrer.referral_limit_notified = True
            await session.flush()
            await _safe_send(bot, referrer_id, ru.NOTIFY_REFERRAL_LIMIT_REACHED)
        return False

    now = datetime.now(timezone.utc)
    referrer_sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == referrer_id)
    )
    referrer_sub = referrer_sub_result.scalar_one_or_none()
    if referrer_sub is not None:
        base = max(now, referrer_sub.expires_at)
        referrer_sub.expires_at = base + timedelta(days=REFERRAL_JOIN_BONUS_DAYS)
    else:
        referrer_sub = Subscription(
            user_id=referrer_id,
            expires_at=now + timedelta(days=REFERRAL_JOIN_BONUS_DAYS),
            is_trial=False,
            trial_unlocked=True,
            relay_unlocked=False,
        )
        session.add(referrer_sub)

    referral.join_bonus_granted = True
    await session.flush()

    # У реферера могла быть отозванная ссылка (истёк триал) — восстановим.
    await ensure_vpn_access(session, referrer_id)

    logger.info(
        "Referral join bonus granted: referrer=%d (+%d days), referred=%d",
        referrer_id, REFERRAL_JOIN_BONUS_DAYS, referral.referred_id,
    )

    await _safe_send(
        bot, referrer_id,
        ru.NOTIFY_REFERRAL_JOINED_WITH_BONUS.format(days=REFERRAL_JOIN_BONUS_DAYS),
    )
    return True


async def grant_channel_bonus(
    session: AsyncSession,
    user_id: int,
    days: int,
    bot: Bot | None = None,
) -> bool:
    """Начислить +N дней за подписку на канал. Одноразово.

    Предполагается что вызывающий код уже:
    1. Проверил `User.channel_bonus_claimed=False`
    2. Проверил что юзер действительно подписан на канал (getChatMember)

    Начисление:
      - если подписка есть → expires_at = max(now, expires_at) + days
      - если подписки нет → создаём триал на N дней
      - channel_bonus_claimed=True (флаг одноразовости)

    Returns True если бонус начислен.
    """
    user_result = await session.execute(
        select(User).where(User.id == user_id)
    )
    user = user_result.scalar_one_or_none()
    if user is None or user.channel_bonus_claimed:
        return False

    now = datetime.now(timezone.utc)
    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == user_id)
    )
    sub = sub_result.scalar_one_or_none()
    if sub is not None:
        base = max(now, sub.expires_at)
        sub.expires_at = base + timedelta(days=days)
    else:
        sub = Subscription(
            user_id=user_id,
            expires_at=now + timedelta(days=days),
            is_trial=True,
            trial_unlocked=True,
            relay_unlocked=False,
        )
        session.add(sub)

    user.channel_bonus_claimed = True
    await session.flush()

    # Сбросить уведомления об истечении — новые пришлют по свежему expires_at.
    if sub.id:
        await session.execute(
            delete(NotificationSent).where(NotificationSent.subscription_id == sub.id)
        )
        await session.flush()

    # Секрет мог быть revoked (истёк ранее) — восстанавливаем / выдаём.
    await ensure_vpn_access(session, user_id)

    logger.info("Channel bonus granted: user=%d, +%d days", user_id, days)
    return True
