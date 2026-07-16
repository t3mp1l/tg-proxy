"""
Telegram Stars (XTR) — встроенные платежи через Bot API.

Используют LabeledPrice с валютой XTR.
Pre-checkout и successful_payment обрабатываются в хендлере.
"""

from __future__ import annotations

import logging
from decimal import Decimal

from aiogram.types import LabeledPrice

from bot.services.subscription_service import TARIFF_PRICE_STARS
from bot.texts import ru
from db.models.payment import Tariff

logger = logging.getLogger(__name__)


def get_amount(tariff: Tariff) -> Decimal:
    """Сумма в Stars для тарифа."""
    return Decimal(TARIFF_PRICE_STARS[tariff])


def get_prices(tariff: Tariff) -> list[LabeledPrice]:
    """LabeledPrice для send_invoice."""
    amount = TARIFF_PRICE_STARS[tariff]
    tariff_name = ru.TARIFF_NAMES.get(tariff.value, tariff.value)
    return [LabeledPrice(label=f"Подписка {tariff_name}", amount=amount)]


def get_description(tariff: Tariff) -> str:
    """Описание для инвойса."""
    tariff_name = ru.TARIFF_NAMES.get(tariff.value, tariff.value)
    return ru.PAYMENT_STARS_DESCRIPTION.format(tariff_name=tariff_name)
