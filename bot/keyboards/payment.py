"""Клавиатуры для выбора способа оплаты."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def payment_method_keyboard(tariff: str) -> InlineKeyboardMarkup:
    """Inline-клавиатура выбора способа оплаты для указанного тарифа."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="💎 CryptoBot (крипта)",
                callback_data=f"pay:cryptobot:{tariff}",
            )],
            [InlineKeyboardButton(
                text="⭐ Telegram Stars",
                callback_data=f"pay:stars:{tariff}",
            )],
            [InlineKeyboardButton(
                text="💳 Карта / СБП (Lava)",
                callback_data=f"pay:lava:{tariff}",
            )],
            [InlineKeyboardButton(
                text="« Назад",
                callback_data="pay:back",
            )],
        ]
    )
