"""Хендлеры платежей: выбор провайдера, создание инвойса, обработка Stars."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.handlers.subscription import TARIFF_INFO
from bot.services import payment_service
from bot.services.alerts import alert
from bot.services.payments import cryptobot, lava, telegram_stars
from bot.services.proxy_service import sync_after_commit
from bot.texts import ru
from db.models.payment import PaymentProvider
from db.models.user import User

logger = logging.getLogger(__name__)

router = Router()


def _pay_url_keyboard(url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💳 Оплатить", url=url)],
        ]
    )


@router.callback_query(F.data.startswith("pay:cryptobot:"))
async def on_pay_cryptobot(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    tariff_key = callback.data.split(":")[2]  # type: ignore[union-attr]
    info = TARIFF_INFO.get(tariff_key)
    if info is None:
        await callback.answer("Неизвестный тариф", show_alert=True)
        return
    tariff, _, _ = info

    try:
        payment = await payment_service.create_payment(
            session=session,
            user_id=db_user.id,
            provider=PaymentProvider.CRYPTOBOT,
            tariff=tariff,
            amount=cryptobot.get_amount(tariff),
        )
        pay_url, invoice_id = await cryptobot.create_invoice(
            user_id=db_user.id,
            payment_id=payment.id,
            tariff=tariff,
        )
        payment.external_id = str(invoice_id)
        await session.flush()
    except Exception:
        logger.exception("Ошибка создания CryptoBot-инвойса")
        await callback.answer(
            "Не удалось создать инвойс. Попробуйте позже или выберите другой способ.",
            show_alert=True,
        )
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        ru.PAYMENT_INVOICE_CREATED,
        reply_markup=_pay_url_keyboard(pay_url),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pay:stars:"))
async def on_pay_stars(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    tariff_key = callback.data.split(":")[2]  # type: ignore[union-attr]
    info = TARIFF_INFO.get(tariff_key)
    if info is None:
        await callback.answer("Неизвестный тариф", show_alert=True)
        return
    tariff, _, _ = info

    payment = await payment_service.create_payment(
        session=session,
        user_id=db_user.id,
        provider=PaymentProvider.TELEGRAM_STARS,
        tariff=tariff,
        amount=telegram_stars.get_amount(tariff),
        currency="XTR",
    )

    # payload передаём в send_invoice — придёт обратно в successful_payment
    payload = f"stars:{payment.id}"

    await callback.message.answer_invoice(  # type: ignore[union-attr]
        title=ru.PAYMENT_STARS_TITLE,
        description=telegram_stars.get_description(tariff),
        payload=payload,
        provider_token="",  # для Stars пусто
        currency="XTR",
        prices=telegram_stars.get_prices(tariff),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("pay:lava:"))
async def on_pay_lava(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    tariff_key = callback.data.split(":")[2]  # type: ignore[union-attr]
    info = TARIFF_INFO.get(tariff_key)
    if info is None:
        await callback.answer("Неизвестный тариф", show_alert=True)
        return
    tariff, _, _ = info

    # shop_id должен быть настроен в .env (не хардкодим)
    from bot.config import settings
    shop_id = getattr(settings, "lava_shop_id", "") or ""
    if not shop_id or not settings.lava_api_key:
        await callback.answer(
            "Lava.ru пока не настроена. Выберите другой способ.",
            show_alert=True,
        )
        return

    try:
        payment = await payment_service.create_payment(
            session=session,
            user_id=db_user.id,
            provider=PaymentProvider.LAVA,
            tariff=tariff,
            amount=lava.get_amount(tariff),
        )
        pay_url, order_id = await lava.create_invoice(
            user_id=db_user.id,
            payment_id=payment.id,
            tariff=tariff,
            shop_id=shop_id,
        )
        payment.external_id = order_id
        await session.flush()
    except Exception:
        logger.exception("Ошибка создания Lava-инвойса")
        await callback.answer(
            "Не удалось создать инвойс. Попробуйте позже или выберите другой способ.",
            show_alert=True,
        )
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        ru.PAYMENT_INVOICE_CREATED,
        reply_markup=_pay_url_keyboard(pay_url),
    )
    await callback.answer()


# --- Telegram Stars: pre_checkout + successful_payment ---


@router.pre_checkout_query()
async def on_pre_checkout(pre_checkout: PreCheckoutQuery) -> None:
    """Проверяем формат payload перед подтверждением — защита от мусора.

    Реальная БД-валидация невозможна в pre_checkout (нет session), но формат
    проверяем: payload должен быть "stars:<int>".
    """
    payload = pre_checkout.invoice_payload or ""
    if not payload.startswith("stars:"):
        await pre_checkout.answer(ok=False, error_message="Invalid payload")
        return
    try:
        int(payload.split(":", 1)[1])
    except (IndexError, ValueError):
        await pre_checkout.answer(ok=False, error_message="Invalid payload")
        return
    await pre_checkout.answer(ok=True)


_STARS_SUPPORT_FALLBACK = (
    "✅ Оплата получена, но возникла проблема с активацией подписки.\n"
    "\n"
    "Напишите в поддержку — мы разберёмся вручную. Деньги не потеряны."
)


@router.message(F.successful_payment)
async def on_successful_payment(
    message: Message, session: AsyncSession, db_user: User
) -> None:
    """Обработка Stars-платежа.

    Крит: Stars НЕ ретраят successful_payment. Деньги уже списаны. Поэтому:
    1) любой путь обязан дать юзеру понятный ответ (не молчать);
    2) charge_id обязан попасть в логи для ручного разбора;
    3) фиксация платежа в БД — через явный commit + sync до отправки сообщения,
       чтобы падение на I/O после confirm не откатило подписку.
    """
    sp = message.successful_payment
    if sp is None:
        return

    charge_id = sp.telegram_payment_charge_id
    payload = sp.invoice_payload or ""

    if not payload.startswith("stars:"):
        logger.error(
            "Stars: неизвестный payload=%r, charge_id=%s, user=%d",
            payload, charge_id, db_user.id,
        )
        await message.answer(_STARS_SUPPORT_FALLBACK)
        return

    try:
        payment_id = int(payload.split(":", 1)[1])
    except ValueError:
        logger.error(
            "Stars: неверный payment_id в payload=%r, charge_id=%s, user=%d",
            payload, charge_id, db_user.id,
        )
        await message.answer(_STARS_SUPPORT_FALLBACK)
        return

    payment = await payment_service.get_pending_payment(session, payment_id)
    if payment is None:
        # Платёж уже не pending (повторная доставка / уже обработан через другой путь).
        # Пытаемся показать юзеру актуальные ссылки — но никогда не молчим.
        logger.warning(
            "Stars: pending-платёж не найден id=%d, charge_id=%s, user=%d — "
            "показываю актуальный статус подписки",
            payment_id, charge_id, db_user.id,
        )
        text, parse_mode = await payment_service.prepare_payment_success_message(
            session, db_user.id,
        )
        await message.answer(text, parse_mode=parse_mode)
        return

    try:
        await payment_service.confirm_payment(
            session=session,
            payment_id=payment_id,
            external_id=charge_id,
            bot=message.bot,
        )
        text, parse_mode = await payment_service.prepare_payment_success_message(
            session, db_user.id,
        )
        # Критично: фиксируем успех до любых внешних I/O (send_message),
        # чтобы отказ Telegram API не откатил оплату.
        await session.commit()
        await sync_after_commit(session, bot=message.bot)  # type: ignore[arg-type]
    except Exception as e:
        logger.exception(
            "Stars: confirm_payment failed, charge_id=%s, payment_id=%d, user=%d",
            charge_id, payment_id, db_user.id,
        )
        await alert(
            message.bot,  # type: ignore[arg-type]
            "PAYMENT",
            "Stars confirm failed",
            f"payment_id={payment_id} charge={charge_id} user={db_user.id} "
            f"err={type(e).__name__}: {e}",
        )
        await message.answer(_STARS_SUPPORT_FALLBACK)
        return

    await message.answer(text, parse_mode=parse_mode)
