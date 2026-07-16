"""
Payment service — создание и подтверждение платежей.

Провайдер-агностичная логика: создать запись Payment в БД,
после подтверждения — вызвать subscription_service для активации.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.subscription_service import activate_subscription
from bot.texts import ru
from bot.services.vpn_service import get_subscription_url
from db.models.payment import Payment, PaymentProvider, PaymentStatus, Tariff
from db.models.subscription import Subscription

logger = logging.getLogger(__name__)


async def create_payment(
    session: AsyncSession,
    user_id: int,
    provider: PaymentProvider,
    tariff: Tariff,
    amount: Decimal,
    currency: str = "RUB",
    external_id: str | None = None,
) -> Payment:
    """Создать запись о платеже в статусе pending."""
    payment = Payment(
        user_id=user_id,
        provider=provider,
        tariff=tariff,
        amount=amount,
        currency=currency,
        external_id=external_id,
        status=PaymentStatus.PENDING,
    )
    session.add(payment)
    await session.flush()
    logger.info(
        "Платёж создан: id=%d, user=%d, provider=%s, tariff=%s, amount=%s %s",
        payment.id, user_id, provider, tariff, amount, currency,
    )
    return payment


async def confirm_payment(
    session: AsyncSession,
    payment_id: int,
    external_id: str | None = None,
    bot: Bot | None = None,
) -> Payment:
    """Подтвердить платёж: статус → paid, активировать подписку.

    Реферальные бонусы при оплате отменены (2026-04-24 рефакторинг):
    +3 дня рефереру теперь даются сразу при /start реферала.
    """
    result = await session.execute(
        select(Payment).where(Payment.id == payment_id)
    )
    payment = result.scalar_one()

    payment.status = PaymentStatus.PAID
    payment.paid_at = datetime.now(timezone.utc)
    if external_id is not None:
        payment.external_id = external_id

    await session.flush()

    # Активировать/продлить подписку (включая relay_unlocked=True)
    await activate_subscription(session, payment.user_id, payment.tariff)

    logger.info("Платёж подтверждён: id=%d, user=%d", payment.id, payment.user_id)
    return payment


async def fail_payment(
    session: AsyncSession,
    payment_id: int,
) -> Payment:
    """Пометить платёж как неудачный."""
    result = await session.execute(
        select(Payment).where(Payment.id == payment_id)
    )
    payment = result.scalar_one()
    payment.status = PaymentStatus.FAILED
    await session.flush()
    logger.info("Платёж отклонён: id=%d", payment.id)
    return payment


async def prepare_payment_success_message(
    session: AsyncSession,
    user_id: int,
) -> tuple[str, str | None]:
    """Подготовить текст уведомления об успешной оплате (до закрытия сессии).

    Returns (text, parse_mode). parse_mode=None если это fallback-сообщение.
    """
    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == user_id)
    )
    sub = sub_result.scalar_one_or_none()
    subscription_url = await get_subscription_url(session, user_id)

    if sub is None or subscription_url is None:
        return "✅ Оплата прошла успешно!", None

    expires_str = sub.expires_at.strftime("%d.%m.%Y %H:%M")
    text = ru.PAYMENT_SUCCESS.format(
        expires_at=expires_str,
        subscription_url=subscription_url,
    )
    return text, "HTML"


async def send_payment_success(bot: Bot, user_id: int, text: str, parse_mode: str | None) -> None:
    """Отправить уже готовое сообщение — вызывать ПОСЛЕ закрытия сессии БД."""
    try:
        await bot.send_message(user_id, text, parse_mode=parse_mode)
    except TelegramAPIError as e:
        logger.warning("Не удалось отправить PAYMENT_SUCCESS user=%d: %s", user_id, e)


async def get_pending_payment(
    session: AsyncSession,
    payment_id: int,
) -> Payment | None:
    """Получить pending-платёж по ID с блокировкой строки.

    SELECT ... FOR UPDATE SKIP LOCKED защищает от гонки между
    CryptoBot webhook и polling-джобом: если вторая транзакция уже
    держит блокировку, мы получим None и выйдем идемпотентно.
    """
    result = await session.execute(
        select(Payment)
        .where(
            Payment.id == payment_id,
            Payment.status == PaymentStatus.PENDING,
        )
        .with_for_update(skip_locked=True)
    )
    return result.scalar_one_or_none()
