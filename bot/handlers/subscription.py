"""Хендлеры выбора тарифа и способа оплаты."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from bot.keyboards.main import buy_subscription_keyboard
from bot.keyboards.payment import payment_method_keyboard
from bot.texts import ru
from db.models.payment import Tariff

router = Router()

TARIFF_INFO: dict[str, tuple[Tariff, str, str]] = {
    # callback suffix → (Tariff enum, название, цена строкой)
    "month_1": (Tariff.MONTH_1, "1 месяц", "149 ₽"),
    "month_3": (Tariff.MONTH_3, "3 месяца", "399 ₽"),
    "month_12": (Tariff.MONTH_12, "12 месяцев", "1290 ₽"),
}


@router.callback_query(F.data.startswith("buy:"))
async def on_tariff_selected(callback: CallbackQuery) -> None:
    """Пользователь выбрал тариф → показываем способы оплаты."""
    tariff_key = callback.data.split(":")[1]  # type: ignore[union-attr]
    info = TARIFF_INFO.get(tariff_key)
    if info is None:
        await callback.answer("Неизвестный тариф", show_alert=True)
        return

    _, name, price = info

    await callback.message.edit_text(  # type: ignore[union-attr]
        ru.CHOOSE_PAYMENT_METHOD.format(tariff_name=name, amount=price),
        reply_markup=payment_method_keyboard(tariff_key),
        parse_mode="HTML",
    )
    await callback.answer()


@router.callback_query(F.data == "pay:back")
async def on_back_to_tariffs(callback: CallbackQuery) -> None:
    """Кнопка «Назад» → возврат к выбору тарифов."""
    await callback.message.edit_text(  # type: ignore[union-attr]
        ru.CHOOSE_TARIFF,
        reply_markup=buy_subscription_keyboard(),
    )
    await callback.answer()
