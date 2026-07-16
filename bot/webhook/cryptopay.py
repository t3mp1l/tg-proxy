"""Webhook-обработчик CryptoBot."""

from __future__ import annotations

import json
import logging

from aiogram import Bot
from aiohttp import web
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.services import payment_service
from bot.services.alerts import alert
from bot.services.payments import cryptobot
from bot.services.proxy_service import sync_after_commit

logger = logging.getLogger(__name__)


async def handle_cryptopay(request: web.Request) -> web.Response:
    """POST /cryptopay/webhook.

    CryptoBot шлёт invoice_paid с payload = "<payment_id>:<user_id>".
    Идемпотентно: повторные webhook по тому же payment_id — no-op.
    """
    bot: Bot = request.app["bot"]
    try:
        return await _handle_cryptopay_inner(request, bot)
    except Exception as e:
        logger.exception("CryptoBot webhook: unhandled error")
        await alert(
            bot, "WEBHOOK", "CryptoBot webhook failed",
            f"err={type(e).__name__}: {e}",
        )
        return web.Response(status=500, text="internal error")


async def _handle_cryptopay_inner(request: web.Request, bot: Bot) -> web.Response:
    try:
        client = cryptobot.get_client()
    except RuntimeError:
        return web.Response(status=503, text="cryptobot not configured")

    # Читаем тело один раз — aiohttp не даёт прочитать повторно.
    body = await request.read()
    signature = request.headers.get("crypto-pay-api-signature", "")

    if not client.check_signature(body.decode("utf-8", errors="replace"), signature):
        logger.warning("CryptoBot webhook: invalid signature")
        return web.Response(status=401, text="invalid signature")

    try:
        data = json.loads(body)
    except json.JSONDecodeError as e:
        logger.warning("CryptoBot webhook: invalid JSON: %s", e)
        # 200 — чтобы CryptoBot не ретраил невалидное тело бесконечно.
        return web.Response(status=200, text="ok")

    update_type = data.get("update_type")
    if update_type != "invoice_paid":
        return web.Response(status=200, text="ok")

    payload = data.get("payload", {})
    user_payload = payload.get("payload", "") if isinstance(payload, dict) else ""
    try:
        payment_id_str, _ = user_payload.split(":", 1)
        payment_id = int(payment_id_str)
    except (ValueError, AttributeError):
        logger.warning("CryptoBot webhook: неверный payload %r", user_payload)
        return web.Response(status=200, text="ok")

    session_factory: async_sessionmaker = request.app["session_factory"]

    notify_text: str | None = None
    notify_parse_mode: str | None = None
    notify_user_id: int | None = None

    async with session_factory() as session:
        # FOR UPDATE SKIP LOCKED внутри: если webhook и polling-джоба
        # наткнулись на один платёж одновременно, второй получит None.
        pending = await payment_service.get_pending_payment(session, payment_id)
        if pending is None:
            logger.info("CryptoBot webhook: платёж %d уже обработан", payment_id)
            return web.Response(status=200, text="ok")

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

    # Отправка вне сессионного контекста (сессия уже закрыта).
    if notify_user_id is not None and notify_text is not None:
        await payment_service.send_payment_success(
            bot, notify_user_id, notify_text, notify_parse_mode,
        )

    logger.info("CryptoBot webhook: платёж %d подтверждён", payment_id)
    return web.Response(status=200, text="ok")
