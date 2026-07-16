"""Webhook-обработчик Lava.ru."""

from __future__ import annotations

import json
import logging

from aiogram import Bot
from aiohttp import web
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.config import settings
from bot.services import payment_service
from bot.services.alerts import alert
from bot.services.payments import lava as lava_service
from bot.services.proxy_service import sync_after_commit
from db.models.payment import Payment, PaymentProvider, PaymentStatus

logger = logging.getLogger(__name__)


async def handle_lava(request: web.Request) -> web.Response:
    """POST /lava/webhook.

    Lava.ru шлёт JSON: invoice_id, order_id, status, amount, pay_time, sign.
    Идемпотентно: повторный webhook по тому же order_id — no-op.
    """
    bot: Bot = request.app["bot"]
    try:
        return await _handle_lava_inner(request, bot)
    except Exception as e:
        logger.exception("Lava webhook: unhandled error")
        await alert(
            bot, "WEBHOOK", "Lava webhook failed",
            f"err={type(e).__name__}: {e}",
        )
        return web.Response(status=500, text="internal error")


async def _handle_lava_inner(request: web.Request, bot: Bot) -> web.Response:
    if not settings.lava_webhook_secret:
        return web.Response(status=503, text="lava not configured")

    try:
        body = await request.read()
        data = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        logger.warning("Lava webhook: invalid JSON: %s", e)
        # 200, чтобы Lava не ретраила бесконечно.
        return web.Response(status=200, text="ok")

    invoice_id = data.get("invoice_id", "")
    amount = data.get("amount")
    pay_time = data.get("pay_time", 0)
    status_str = data.get("status", "")
    order_id = data.get("order_id", "")
    received_sign = data.get("sign", "")

    try:
        amount_f = float(amount or 0)
        pay_time_i = int(pay_time)
    except (TypeError, ValueError) as e:
        logger.warning("Lava webhook: bad numeric fields: %s", e)
        return web.Response(status=200, text="ok")

    if not lava_service.verify_webhook_signature(
        invoice_id, amount_f, pay_time_i, received_sign,
        settings.lava_webhook_secret,
    ):
        logger.warning("Lava webhook: invalid signature, order_id=%s", order_id)
        return web.Response(status=401, text="invalid signature")

    if status_str != "success":
        logger.info("Lava webhook: status=%s, order_id=%s", status_str, order_id)
        return web.Response(status=200, text="ok")

    session_factory: async_sessionmaker = request.app["session_factory"]

    notify_text: str | None = None
    notify_parse_mode: str | None = None
    notify_user_id: int | None = None
    payment_id: int | None = None

    async with session_factory() as session:
        stmt = (
            select(Payment)
            .where(
                Payment.provider == PaymentProvider.LAVA,
                Payment.external_id == order_id,
                Payment.status == PaymentStatus.PENDING,
            )
            .with_for_update(skip_locked=True)
        )
        result = await session.execute(stmt)
        payment = result.scalar_one_or_none()
        if payment is None:
            logger.info("Lava webhook: pending-платёж не найден, order_id=%s", order_id)
            return web.Response(status=200, text="ok")

        payment_id = payment.id
        await payment_service.confirm_payment(
            session, payment.id, external_id=invoice_id, bot=bot,
        )
        notify_text, notify_parse_mode = (
            await payment_service.prepare_payment_success_message(
                session, payment.user_id,
            )
        )
        notify_user_id = payment.user_id
        await session.commit()
        # mtg.toml + rolling restart — строго после commit.
        await sync_after_commit(session, bot=bot)

    if notify_user_id is not None and notify_text is not None:
        await payment_service.send_payment_success(
            bot, notify_user_id, notify_text, notify_parse_mode,
        )

    logger.info("Lava webhook: платёж %d подтверждён", payment_id)
    return web.Response(status=200, text="ok")
