"""
Polling pending CryptoBot-платежей.

Раз в минуту запрашивает статус всех pending CryptoBot-инвойсов младше 24 часов.
Если оплачен — confirm_payment + уведомление юзеру.
Если истёк — fail_payment.

Гонка с webhook: оба могут увидеть один и тот же pending-платёж.
Защита: get_pending_payment использует SELECT ... FOR UPDATE SKIP LOCKED —
вторая транзакция получит None и выйдет идемпотентно.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.services import payment_service
from bot.services.payments import cryptobot
from bot.services.proxy_service import sync_after_commit
from db.models.payment import Payment, PaymentProvider, PaymentStatus

logger = logging.getLogger(__name__)


async def poll_cryptobot(bot: Bot, session_factory: async_sessionmaker) -> None:
    """Проверить статус всех pending CryptoBot-платежей."""
    now = datetime.now(timezone.utc)
    threshold = now - timedelta(hours=24)

    # Сначала одной сессией соберём кандидатов — без блокировок.
    async with session_factory() as session:
        stmt = select(Payment).where(
            Payment.provider == PaymentProvider.CRYPTOBOT,
            Payment.status == PaymentStatus.PENDING,
            Payment.created_at > threshold,
            Payment.external_id.is_not(None),
        )
        result = await session.execute(stmt)
        payments = list(result.scalars().all())

    if not payments:
        return

    try:
        client = cryptobot.get_client()
    except RuntimeError:
        return

    invoice_ids = [int(p.external_id) for p in payments if p.external_id]
    try:
        invoices = await client.get_invoices(invoice_ids=invoice_ids)
    except Exception as e:
        logger.warning("CryptoBot get_invoices failed: %s", e)
        return

    if not isinstance(invoices, list):
        invoices = [invoices]

    by_id = {str(inv.invoice_id): inv for inv in invoices}

    # Обрабатываем каждый платёж в отдельной транзакции — короткие блокировки.
    for p in payments:
        inv = by_id.get(str(p.external_id))
        if inv is None:
            continue

        if inv.status == "paid":
            await _handle_paid(session_factory, bot, p.id)
        elif inv.status == "expired":
            await _handle_expired(session_factory, p.id)


async def _handle_paid(
    session_factory: async_sessionmaker,
    bot: Bot,
    payment_id: int,
) -> None:
    notify_text: str | None = None
    notify_parse_mode: str | None = None
    notify_user_id: int | None = None

    async with session_factory() as session:
        pending = await payment_service.get_pending_payment(session, payment_id)
        if pending is None:
            # Webhook уже успел обработать — нормальный путь.
            return

        await payment_service.confirm_payment(session, payment_id, bot=bot)
        notify_text, notify_parse_mode = (
            await payment_service.prepare_payment_success_message(
                session, pending.user_id,
            )
        )
        notify_user_id = pending.user_id
        await session.commit()
        # mtg.toml + rolling restart — строго после commit.
        await sync_after_commit(session, bot=bot)

    if notify_user_id is not None and notify_text is not None:
        await payment_service.send_payment_success(
            bot, notify_user_id, notify_text, notify_parse_mode,
        )
    logger.info("CryptoBot polling: платёж %d оплачен", payment_id)


async def _handle_expired(session_factory: async_sessionmaker, payment_id: int) -> None:
    async with session_factory() as session:
        pending = await payment_service.get_pending_payment(session, payment_id)
        if pending is None:
            return
        await payment_service.fail_payment(session, payment_id)
        await session.commit()
    logger.info("CryptoBot polling: платёж %d истёк", payment_id)
