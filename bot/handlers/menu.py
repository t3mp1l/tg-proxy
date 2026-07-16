"""Главное меню и callback-хендлеры разделов (inline-first UI)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.keyboards.main import (
    buy_subscription_keyboard,
    connect_help_keyboard,
    expired_menu_keyboard,
    free_access_keyboard,
    main_menu_inline_keyboard,
    referral_menu_keyboard,
    referrals_back_keyboard,
    support_keyboard,
)
from bot.services.proxy_service import get_user_links
from bot.services.qr import build_qr_png
from bot.services.subscription_service import grant_channel_bonus
from bot.texts import ru
from db.models.referral import Referral
from db.models.subscription import Subscription
from db.models.user import User

logger = logging.getLogger(__name__)

router = Router()

REFERRALS_PAGE_LIMIT = 20
# Статусы подписки на канал, которые засчитываются как "подписан".
_CHANNEL_MEMBER_STATES = {"member", "administrator", "creator"}


def _format_time_left(expires_at: datetime) -> str:
    """«2 дня 15 часов» / «15 часов» / «0 минут»."""
    now = datetime.now(timezone.utc)
    if expires_at <= now:
        return "истекла"
    delta = expires_at - now
    days = delta.days
    hours = delta.seconds // 3600
    minutes = (delta.seconds % 3600) // 60
    if days > 0:
        return f"{days} дн. {hours} ч."
    if hours > 0:
        return f"{hours} ч. {minutes} мин."
    return f"{minutes} мин."


def _channel_url() -> str | None:
    """URL канала для кнопки / None если канал не настроен."""
    if not settings.channel_username:
        return None
    return f"https://t.me/{settings.channel_username.lstrip('@')}"


def _channel_chat_id() -> str | int | None:
    """Идентификатор канала для API-вызовов. Поддерживает @username и -100...id."""
    if not settings.channel_username:
        return None
    username = settings.channel_username.lstrip("@")
    # Числовой ID (например "-1001234567890") передаём как int.
    if username.lstrip("-").isdigit():
        return int(username)
    return f"@{username}"


async def build_main_screen(
    session: AsyncSession, db_user: User
) -> tuple[str, object]:
    """Собрать текст главного экрана + inline-клавиатуру.

    Возвращает (text, keyboard) — готово к send_message/edit_text.

    Новая модель (2026-04-24): gated-состояния больше нет. Все, у кого
    есть активная подписка, видят main screen; relay-кнопка показывается
    либо как url (если `relay_unlocked=True`), либо как popup-приманка.
    """
    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == db_user.id)
    )
    sub = sub_result.scalar_one_or_none()
    links = await get_user_links(session, db_user.id)

    user_name = db_user.first_name or db_user.username or "—"
    now = datetime.now(timezone.utc)

    # Нет подписки совсем / подписка истекла → expired-экран.
    if sub is None:
        text = ru.MAIN_SCREEN_EXPIRED_PAID.format(
            user_id=db_user.id, user_name=user_name,
        )
        return text, expired_menu_keyboard(is_trial=False)

    if sub.expires_at <= now:
        template = ru.MAIN_SCREEN_EXPIRED_TRIAL if sub.is_trial else ru.MAIN_SCREEN_EXPIRED_PAID
        text = template.format(user_id=db_user.id, user_name=user_name)
        return text, expired_menu_keyboard(is_trial=sub.is_trial)

    # Активная подписка. links может быть None если секрет ещё не выдан
    # (не должно происходить после рефакторинга, но fallback нужен).
    if links is None:
        text = ru.MAIN_SCREEN_EXPIRED_PAID.format(
            user_id=db_user.id, user_name=user_name,
        )
        return text, expired_menu_keyboard(is_trial=sub.is_trial)

    direct_link, _relay_link = links
    sub_title = ru.SUB_TITLE_TRIAL if sub.is_trial else ru.SUB_TITLE_PAID
    sub_icon = ru.SUB_ICON_TRIAL if sub.is_trial else ru.SUB_ICON_PAID
    sub_status = ru.SUBSCRIPTION_TRIAL if sub.is_trial else ru.SUBSCRIPTION_ACTIVE

    base_text = ru.MAIN_SCREEN.format(
        user_id=db_user.id,
        user_name=user_name,
        sub_icon=sub_icon,
        sub_title=sub_title,
        sub_status=sub_status,
        time_left=_format_time_left(sub.expires_at),
    )
    return base_text, main_menu_inline_keyboard(
        direct_link=direct_link,
        relay_link=None,
        relay_unlocked=True,
    )


async def _build_referral_text(
    session: AsyncSession, bot_username: str, db_user: User
) -> str:
    result = await session.execute(
        select(func.count()).where(Referral.referrer_id == db_user.id)
    )
    referral_count = result.scalar() or 0
    return ru.REFERRAL_LINK.format(
        bot_username=bot_username,
        user_id=db_user.id,
        referral_count=referral_count,
    )


# --- callback-хендлеры главного меню ---


@router.callback_query(F.data == "menu:back")
async def on_menu_back(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    text, keyboard = await build_main_screen(session, db_user)
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, parse_mode="HTML", reply_markup=keyboard,
    )
    await callback.answer()


@router.callback_query(F.data == "menu:subscription")
async def on_menu_subscription(callback: CallbackQuery) -> None:
    await callback.message.edit_text(  # type: ignore[union-attr]
        ru.CHOOSE_TARIFF, reply_markup=buy_subscription_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:referral")
async def on_menu_referral(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    bot_info = await callback.bot.me()  # type: ignore[union-attr]
    text = await _build_referral_text(session, bot_info.username, db_user)
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, parse_mode="HTML", reply_markup=referral_menu_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:support")
async def on_menu_support(callback: CallbackQuery) -> None:
    await callback.message.edit_text(  # type: ignore[union-attr]
        ru.SUPPORT_TEXT,
        parse_mode="HTML",
        reply_markup=support_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:connect")
async def on_menu_connect(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    links = await get_user_links(session, db_user.id)
    if links is None:
        await callback.answer(ru.CONNECT_UNAVAILABLE, show_alert=True)
        return

    subscription_url, _ = links
    qr_bytes = build_qr_png(subscription_url)
    photo = BufferedInputFile(qr_bytes, filename=f"vpn-{db_user.id}.png")
    await callback.message.answer_photo(  # type: ignore[union-attr]
        photo=photo,
        caption=ru.CONNECT_SCREEN.format(subscription_url=subscription_url),
        parse_mode="HTML",
        reply_markup=connect_help_keyboard(subscription_url),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:tv")
async def on_menu_tv(callback: CallbackQuery) -> None:
    await callback.answer(ru.TV_SETUP_POPUP, show_alert=True)


# --- Relay-gate: клик по «🛡 Обход глушилок» когда ещё не открыто ---


@router.callback_query(F.data == "relay_gate:popup")
async def on_relay_gate(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    invited = await session.scalar(
        select(func.count()).where(Referral.referrer_id == db_user.id)
    ) or 0
    await callback.answer(
        ru.RELAY_GATE_POPUP.format(invited=invited),
        show_alert=True,
    )


# --- Плашки истечения срока действия ---


@router.callback_query(F.data == "expired:trial")
async def on_expired_trial(callback: CallbackQuery) -> None:
    await callback.answer(ru.EXPIRED_POPUP_TRIAL, show_alert=True)


@router.callback_query(F.data == "expired:paid")
async def on_expired_paid(callback: CallbackQuery) -> None:
    await callback.answer(ru.EXPIRED_POPUP_PAID, show_alert=True)


# --- Бесплатный доступ: подписка на канал = +5 дней ---


@router.callback_query(F.data == "menu:free")
async def on_menu_free(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    channel_url = _channel_url()
    if channel_url is None:
        await callback.answer(ru.CHANNEL_NOT_CONFIGURED, show_alert=True)
        return

    user_result = await session.execute(
        select(User).where(User.id == db_user.id)
    )
    user = user_result.scalar_one()

    text = ru.FREE_ACCESS_SCREEN.format(days=settings.channel_bonus_days)
    if user.channel_bonus_claimed:
        text += "\n\n" + ru.CHANNEL_BONUS_ALREADY_CLAIMED_HINT

    await callback.message.edit_text(  # type: ignore[union-attr]
        text,
        parse_mode="HTML",
        reply_markup=free_access_keyboard(
            channel_url=channel_url,
            already_claimed=user.channel_bonus_claimed,
        ),
    )
    await callback.answer()


@router.callback_query(F.data == "free:claim")
async def on_claim_channel_bonus(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    """Проверить подписку на канал и выдать +N дней (одноразово)."""
    chat_id = _channel_chat_id()
    if chat_id is None:
        await callback.answer(ru.CHANNEL_NOT_CONFIGURED, show_alert=True)
        return

    # Повторная проверка уже забранного бонуса (гонка: юзер мог клацнуть дважды).
    user_result = await session.execute(
        select(User).where(User.id == db_user.id)
    )
    user = user_result.scalar_one()
    if user.channel_bonus_claimed:
        await callback.answer(ru.CHANNEL_BONUS_ALREADY_CLAIMED, show_alert=True)
        return

    # Проверка подписки через Bot API.
    try:
        member = await callback.bot.get_chat_member(  # type: ignore[union-attr]
            chat_id=chat_id, user_id=db_user.id,
        )
    except TelegramBadRequest as e:
        # Типичные причины: бот не админ канала; юзер никогда не заходил в канал
        # (TG иногда возвращает 400 вместо "left" для таких); неверный chat_id.
        logger.warning(
            "get_chat_member failed for user=%d chat=%s: %s",
            db_user.id, chat_id, e,
        )
        await callback.answer(ru.CHANNEL_CHECK_FAILED, show_alert=True)
        return
    except TelegramAPIError as e:
        logger.warning(
            "get_chat_member API error user=%d chat=%s: %s",
            db_user.id, chat_id, e,
        )
        await callback.answer(ru.CHANNEL_CHECK_FAILED, show_alert=True)
        return

    if member.status not in _CHANNEL_MEMBER_STATES:
        await callback.answer(ru.CHANNEL_NOT_SUBSCRIBED, show_alert=True)
        return

    granted = await grant_channel_bonus(
        session, db_user.id, settings.channel_bonus_days, bot=callback.bot,
    )
    if not granted:
        # Теоретически race с другим /free:claim (выиграл тот).
        await callback.answer(ru.CHANNEL_BONUS_ALREADY_CLAIMED, show_alert=True)
        return

    # Обновляем экран: теперь юзер видит "уже забрал" + освежённое expires_at
    # через MAIN_SCREEN при следующем menu:back.
    await callback.answer(
        ru.CHANNEL_BONUS_SUCCESS.format(days=settings.channel_bonus_days),
        show_alert=True,
    )
    text, keyboard = await build_main_screen(session, db_user)
    try:
        await callback.message.edit_text(  # type: ignore[union-attr]
            text, parse_mode="HTML", reply_markup=keyboard,
        )
    except TelegramBadRequest:
        # Новый текст идентичен старому (неожиданно) — игнорим.
        pass


# --- существующие callback-хендлеры рефералов ---


@router.callback_query(F.data == "referrals:list")
async def on_referrals_list(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    """Показать список рефералов с именами и статусами join-бонуса."""
    stmt = (
        select(Referral, User)
        .join(User, User.id == Referral.referred_id)
        .where(Referral.referrer_id == db_user.id)
        .order_by(Referral.created_at.desc())
        .limit(REFERRALS_PAGE_LIMIT)
    )
    result = await session.execute(stmt)
    rows = result.all()

    total_result = await session.execute(
        select(func.count()).where(Referral.referrer_id == db_user.id)
    )
    total = total_result.scalar() or 0

    bonused_result = await session.execute(
        select(func.count()).where(
            Referral.referrer_id == db_user.id,
            Referral.join_bonus_granted.is_(True),
        )
    )
    bonused = bonused_result.scalar() or 0

    if total == 0:
        await callback.message.edit_text(  # type: ignore[union-attr]
            ru.REFERRALS_EMPTY,
            parse_mode="HTML",
            reply_markup=referrals_back_keyboard(),
        )
        await callback.answer()
        return

    lines = [ru.REFERRALS_LIST_TITLE.format(total=total, bonused=bonused)]
    for ref, user in rows:
        name = f"@{user.username}" if user.username else (user.first_name or f"id{user.id}")
        tmpl = ru.REFERRALS_ITEM_BONUSED if ref.join_bonus_granted else ru.REFERRALS_ITEM_PENDING
        lines.append(tmpl.format(name=name))

    await callback.message.edit_text(  # type: ignore[union-attr]
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=referrals_back_keyboard(),
    )
    await callback.answer()


@router.callback_query(F.data == "referrals:back")
async def on_referrals_back(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    bot_info = await callback.bot.me()  # type: ignore[union-attr]
    text = await _build_referral_text(session, bot_info.username, db_user)
    await callback.message.edit_text(  # type: ignore[union-attr]
        text, parse_mode="HTML", reply_markup=referral_menu_keyboard(),
    )
    await callback.answer()
