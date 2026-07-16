"""
Lava.ru — приём платежей по картам и СБП.

Прямой HTTP API через aiohttp (официального async SDK нет).
Документация: https://dev.lava.ru/api-invoice-create
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import uuid
from decimal import Decimal

import aiohttp

from bot.config import settings
from bot.services.subscription_service import TARIFF_PRICE_RUB
from db.models.payment import Tariff

logger = logging.getLogger(__name__)

LAVA_API_URL = "https://api.lava.ru/business/invoice/create"


def _make_signature(body: dict, secret_key: str) -> str:
    """HMAC-SHA256 подпись тела запроса."""
    body_str = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    return hmac.new(
        secret_key.encode(),
        body_str.encode(),
        hashlib.sha256,
    ).hexdigest()


async def create_invoice(
    user_id: int,
    payment_id: int,
    tariff: Tariff,
    shop_id: str,
    hook_url: str | None = None,
) -> tuple[str, str]:
    """Создать инвойс Lava.ru.

    Args:
        user_id: ID пользователя.
        payment_id: ID платежа в нашей БД.
        tariff: Выбранный тариф.
        shop_id: UUID магазина из ЛК Lava.
        hook_url: URL для webhook-уведомления.

    Returns:
        (pay_url, order_id) — URL оплаты и наш orderId.
    """
    if not settings.lava_api_key:
        raise RuntimeError("LAVA_API_KEY не задан в .env")

    amount = float(TARIFF_PRICE_RUB[tariff])
    order_id = f"p{payment_id}_u{user_id}_{uuid.uuid4().hex[:8]}"

    body: dict = {
        "sum": amount,
        "orderId": order_id,
        "shopId": shop_id,
        "expire": 60,
        "comment": f"Подписка MTProto Proxy — {tariff.value}",
        "includeService": ["card", "sbp"],
    }
    if hook_url:
        body["hookUrl"] = hook_url

    signature = _make_signature(body, settings.lava_api_key)

    async with aiohttp.ClientSession() as session:
        async with session.post(
            LAVA_API_URL,
            json=body,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Signature": signature,
            },
        ) as resp:
            data = await resp.json()

    if resp.status != 200 or data.get("status") != 1:
        error_msg = data.get("message", "Неизвестная ошибка")
        logger.error("Lava.ru ошибка: %s (status=%d)", error_msg, resp.status)
        raise RuntimeError(f"Lava.ru: {error_msg}")

    pay_url = data["data"]["url"]
    invoice_id = data["data"]["id"]

    logger.info(
        "Lava.ru инвойс создан: invoice_id=%s, order_id=%s, user=%d",
        invoice_id, order_id, user_id,
    )
    return pay_url, order_id


def verify_webhook_signature(
    invoice_id: str,
    amount: float,
    pay_time: int,
    received_sign: str,
    secret_key: str,
) -> bool:
    """Проверить MD5-подпись webhook от Lava.ru."""
    expected = hashlib.md5(
        f"{invoice_id}:{amount}:{pay_time}:{secret_key}".encode()
    ).hexdigest()
    return hmac.compare_digest(expected, received_sign)


def get_amount(tariff: Tariff) -> Decimal:
    """Сумма в RUB для тарифа."""
    return Decimal(TARIFF_PRICE_RUB[tariff])
