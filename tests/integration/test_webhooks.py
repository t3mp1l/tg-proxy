"""T17–T18: integration-тесты webhook-эндпойнтов."""

from __future__ import annotations

import hashlib
import json
import os
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot
from sqlalchemy import select

from bot.webhook.server import create_webhook_app
from db.models.payment import Payment, PaymentProvider, PaymentStatus
from tests.conftest import make_payment, make_user


@pytest.fixture
def webhook_app(session_factory):
    """aiohttp app с подменённым session_factory + mock Bot."""
    bot = AsyncMock(spec=Bot)
    return create_webhook_app(bot, session_factory)


async def test_t17_cryptobot_webhook_happy_path(
    aiohttp_client, webhook_app, session_factory, monkeypatch,
):
    """T17. CryptoBot webhook: валидный invoice_paid → 200 + confirm_payment отработал."""
    # Замокан клиент CryptoBot (реального токена нет).
    mock_client = MagicMock()
    mock_client.check_signature = MagicMock(return_value=True)
    monkeypatch.setattr(
        "bot.webhook.cryptopay.cryptobot.get_client", lambda: mock_client
    )

    async with session_factory() as s:
        await make_user(s, user_id=1)
        payment = await make_payment(s, 1)
        payment_id = payment.id
        await s.commit()

    client = await aiohttp_client(webhook_app)
    body = json.dumps({
        "update_type": "invoice_paid",
        "payload": {"payload": f"{payment_id}:1"},
    }).encode()
    resp = await client.post(
        "/cryptopay/webhook",
        data=body,
        headers={"crypto-pay-api-signature": "fake-but-mock-accepts"},
    )
    assert resp.status == 200

    async with session_factory() as s:
        result = await s.execute(select(Payment).where(Payment.id == payment_id))
        p = result.scalar_one()
        assert p.status == PaymentStatus.PAID

    # Retry того же webhook — второй раз get_pending_payment вернёт None,
    # confirm_payment не вызовется → подписка не продлевается повторно.
    resp2 = await client.post(
        "/cryptopay/webhook",
        data=body,
        headers={"crypto-pay-api-signature": "fake-but-mock-accepts"},
    )
    assert resp2.status == 200


@pytest.mark.parametrize("valid_sig", [True, False], ids=["valid", "invalid"])
async def test_t18_lava_webhook_hmac(
    aiohttp_client, webhook_app, session_factory, valid_sig: bool,
):
    """T18. Lava webhook: невалидный HMAC → 401 + платёж остаётся pending."""
    async with session_factory() as s:
        await make_user(s, user_id=1)
        payment = await make_payment(
            s, 1,
            provider=PaymentProvider.LAVA,
            external_id="order_abc",
        )
        payment_id = payment.id
        await s.commit()

    client = await aiohttp_client(webhook_app)

    amount = 149.0
    pay_time = 1_700_000_000
    invoice_id = "lava_inv_xyz"
    secret = os.environ["LAVA_WEBHOOK_SECRET"]

    if valid_sig:
        sign = hashlib.md5(
            f"{invoice_id}:{amount}:{pay_time}:{secret}".encode()
        ).hexdigest()
    else:
        sign = "0" * 32  # корректная длина MD5, но невалидное значение

    body = {
        "invoice_id": invoice_id,
        "amount": amount,
        "pay_time": pay_time,
        "status": "success",
        "order_id": "order_abc",
        "sign": sign,
    }
    resp = await client.post("/lava/webhook", json=body)

    async with session_factory() as s:
        result = await s.execute(select(Payment).where(Payment.id == payment_id))
        p = result.scalar_one()

    if valid_sig:
        assert resp.status == 200
        assert p.status == PaymentStatus.PAID
    else:
        assert resp.status == 401
        assert p.status == PaymentStatus.PENDING
