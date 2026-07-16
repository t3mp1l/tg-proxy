"""
CryptoBot (@CryptoBot) — интеграция через aiocryptopay.

Создаёт fiat RUB инвойс, возвращает URL для оплаты.
Webhook обрабатывается через встроенный pay_handler.
"""

from __future__ import annotations

import logging
from decimal import Decimal

from aiocryptopay import AioCryptoPay, Networks

from bot.config import settings
from bot.services.subscription_service import TARIFF_PRICE_RUB
from db.models.payment import Tariff

logger = logging.getLogger(__name__)

_client: AioCryptoPay | None = None


def get_client() -> AioCryptoPay:
    """Получить (или создать) клиент CryptoBot."""
    global _client
    if _client is None:
        if not settings.cryptobot_token:
            raise RuntimeError("CRYPTOBOT_TOKEN не задан в .env")
        network = Networks.TEST_NET if settings.cryptobot_is_testnet else Networks.MAIN_NET
        _client = AioCryptoPay(token=settings.cryptobot_token, network=network)
    return _client


async def create_invoice(
    user_id: int,
    payment_id: int,
    tariff: Tariff,
) -> tuple[str, int]:
    """Создать инвойс CryptoBot.

    Returns:
        (pay_url, invoice_id) — URL для оплаты и внешний ID инвойса.
    """
    client = get_client()
    amount = float(TARIFF_PRICE_RUB[tariff])

    invoice = await client.create_invoice(
        currency_type="fiat",
        fiat="RUB",
        amount=amount,
        description=f"Подписка MTProto Proxy — {tariff.value}",
        payload=f"{payment_id}:{user_id}",
        expires_in=3600,
    )

    logger.info(
        "CryptoBot инвойс создан: invoice_id=%s, user=%d, amount=%s RUB",
        invoice.invoice_id, user_id, amount,
    )
    return invoice.bot_invoice_url, invoice.invoice_id


def get_amount(tariff: Tariff) -> Decimal:
    """Сумма в RUB для тарифа."""
    return Decimal(TARIFF_PRICE_RUB[tariff])
