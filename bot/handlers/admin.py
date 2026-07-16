"""Админ-команды и админ-панель.

- /test_notify — тестовая отправка уведомления
- /admin — главное меню админ-панели
- Все callback-и admin:* — разделы админки.

Роутер подключается в main.py с AdminOnlyMiddleware (доступ только admin_id_list).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from decimal import Decimal

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.config import settings
from bot.keyboards.admin import (
    admin_back,
    admin_cancel,
    admin_main_menu,
    ban_choice,
    broadcast_target_choice,
    confirm_yes_no,
    grant_days_choice,
    payments_filter,
    user_card_actions,
)
from bot.keyboards.main import buy_subscription_keyboard, renew_keyboard
from bot.services import admin_service
from bot.states.admin import AdminStates
from bot.texts import ru
from db.models.payment import PaymentProvider, PaymentStatus
from db.session import async_session

logger = logging.getLogger(__name__)
router = Router()            # админский роутер (навешивается AdminOnlyMiddleware)
public_router = Router()     # публичные хендлеры, которые «живут» в admin.py
                             # (например, кнопка «Продлить» под уведомлением)


# ====== /test_notify (только для админов) ==============================

@router.message(Command("test_notify"))
async def cmd_test_notify(message: Message) -> None:
    """/test_notify <user_id> [pre_expire|expire_paid|expire_trial]"""
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer(ru.TEST_NOTIFY_USAGE)
        return

    try:
        user_id = int(parts[1])
    except ValueError:
        await message.answer(ru.TEST_NOTIFY_USAGE)
        return

    kind = parts[2] if len(parts) >= 3 else "pre_expire"

    texts = {
        "pre_expire": (
            ru.NOTIFY_PRE_EXPIRE.format(
                expires_at=datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M"),
            ),
            renew_keyboard(),
        ),
        "expire_paid": (ru.NOTIFY_EXPIRE_PAID, renew_keyboard()),
        "expire_trial": (ru.NOTIFY_EXPIRE_TRIAL, renew_keyboard()),
    }
    if kind not in texts:
        await message.answer(ru.TEST_NOTIFY_USAGE)
        return

    text, kb = texts[kind]
    try:
        await message.bot.send_message(user_id, text, parse_mode="HTML", reply_markup=kb)  # type: ignore[union-attr]
    except Exception as e:
        await message.answer(ru.TEST_NOTIFY_FAILED.format(error=e))
        return

    await message.answer(ru.TEST_NOTIFY_SENT.format(user_id=user_id))
    logger.info("test_notify: admin=%d → user=%d (%s)", message.from_user.id, user_id, kind)  # type: ignore[union-attr]


@public_router.callback_query(F.data == "renew")
async def on_renew(callback: CallbackQuery) -> None:
    """Кнопка «Продлить» под уведомлением → показываем тарифы. Публичный хендлер."""
    await callback.message.answer(  # type: ignore[union-attr]
        ru.CHOOSE_TARIFF,
        reply_markup=buy_subscription_keyboard(),
    )
    await callback.answer()


# ====== /admin =========================================================

@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(ru.ADMIN_MENU, reply_markup=admin_main_menu(), parse_mode="HTML")


@router.callback_query(F.data == "admin:menu")
async def cb_admin_menu(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await _edit_or_answer(callback, ru.ADMIN_MENU, admin_main_menu())
    await callback.answer()


# ====== Статистика =====================================================

@router.callback_query(F.data == "admin:stats")
async def cb_admin_stats(callback: CallbackQuery, session: AsyncSession) -> None:
    stats = await admin_service.collect_stats(session)

    provider_lines = []
    for prov, (cnt, sm) in stats.by_provider.items():
        provider_lines.append(
            ru.ADMIN_STATS_PROVIDER_LINE.format(
                name=prov.value, count=cnt, sum=_fmt_money(sm),
            )
        )
    provider_block = "\n".join(provider_lines) if provider_lines else "—"

    text = ru.ADMIN_STATS.format(
        total_users=stats.total_users,
        active_paid=stats.active_subs_paid,
        active_trial=stats.active_subs_trial,
        expired=stats.expired_subs,
        banned=await _count_banned(session),
        revenue_30d=_fmt_money(stats.revenue_30d),
        revenue_total=_fmt_money(stats.revenue_total),
        mrr=_fmt_money(stats.mrr_rub),
        avg_order=_fmt_money(stats.avg_order_rub),
        trial_to_paid_conversion=round(stats.trial_to_paid_conversion * 100, 1),
        churn_30d=round(stats.churn_30d * 100, 1),
        by_provider=provider_block,
    )
    await _edit_or_answer(callback, text, admin_back())
    await callback.answer()


async def _count_banned(session: AsyncSession) -> int:
    from sqlalchemy import func, select
    from db.models.user import User
    return (await session.execute(
        select(func.count()).select_from(User).where(User.is_banned.is_(True))
    )).scalar() or 0


# ====== Метрики (daily snapshots) =======================================

@router.callback_query(F.data == "admin:metrics")
async def cb_admin_metrics(callback: CallbackQuery, session: AsyncSession) -> None:
    from bot.services.metrics_service import get_last_n_days
    rows = await get_last_n_days(session, n=7)
    if not rows:
        await _edit_or_answer(callback, ru.ADMIN_METRICS_EMPTY, admin_back())
        await callback.answer()
        return

    header = f"{'Дата':<11}{'DAU':>5}{'New':>5}{'Pay':>5}{'₽':>8}"
    lines = [header, "-" * len(header)]
    for m in rows:
        lines.append(
            f"{m.day.isoformat():<11}"
            f"{m.dau:>5}"
            f"{m.new_users:>5}"
            f"{m.payments_count:>5}"
            f"{int(m.revenue_rub):>8}"
        )
    text = ru.ADMIN_METRICS_HEADER.format(n=len(rows), table="\n".join(lines))
    await _edit_or_answer(callback, text, admin_back())
    await callback.answer()


# ====== Поиск юзера ====================================================

@router.callback_query(F.data == "admin:search")
async def cb_admin_search(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.searching_user)
    await _edit_or_answer(callback, ru.ADMIN_SEARCH_PROMPT, admin_cancel())
    await callback.answer()


@router.message(AdminStates.searching_user)
async def on_search_query(message: Message, state: FSMContext, session: AsyncSession) -> None:
    query = (message.text or "").strip()
    user = await admin_service.find_user(session, query)
    if user is None:
        await message.answer(ru.ADMIN_USER_NOT_FOUND, reply_markup=admin_back())
        await state.clear()
        return

    await state.clear()
    await _send_user_card(message, session, user.id)


async def _send_user_card(
    target: Message | CallbackQuery, session: AsyncSession, user_id: int,
) -> None:
    card = await admin_service.get_user_card(session, user_id)
    if card is None:
        text = ru.ADMIN_USER_NOT_FOUND
        kb = admin_back()
    else:
        text = _format_user_card(card)
        kb = user_card_actions(user_id, card.user.is_banned)

    if isinstance(target, CallbackQuery):
        await _edit_or_answer(target, text, kb)
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


def _format_user_card(card: admin_service.UserCard) -> str:
    sub = card.subscription
    now = datetime.now(timezone.utc)
    if sub is None:
        sub_type = "—"
        sub_status = "нет подписки"
        sub_expires = "—"
    else:
        sub_type = "🆓 триал" if sub.is_trial else "💳 платная"
        sub_status = "✅ активна" if sub.expires_at > now else "❌ истекла"
        sub_expires = sub.expires_at.strftime("%d.%m.%Y %H:%M")

    return ru.ADMIN_USER_CARD.format(
        user_id=card.user.id,
        first_name=card.user.first_name or "—",
        username=f"@{card.user.username}" if card.user.username else "—",
        is_banned="🚫 да" if card.user.is_banned else "нет",
        sub_type=sub_type,
        sub_status=sub_status,
        sub_expires=sub_expires,
        secret_status=card.vpn_username,
        referrals_total=card.referrals_total,
        referrals_paid=card.referrals_paid,
        payments_count=card.payments_count,
        payments_sum=_fmt_money(card.payments_sum_rub),
    )


# ====== Выдать доступ (grant) ==========================================

@router.callback_query(F.data == "admin:grant")
async def cb_admin_grant(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.grant_user_id)
    await _edit_or_answer(callback, ru.ADMIN_GRANT_ASK_USER, admin_cancel())
    await callback.answer()


@router.message(AdminStates.grant_user_id)
async def on_grant_user_id(message: Message, state: FSMContext, session: AsyncSession) -> None:
    user = await admin_service.find_user(session, (message.text or "").strip())
    if user is None:
        await message.answer(ru.ADMIN_USER_NOT_FOUND, reply_markup=admin_back())
        await state.clear()
        return

    await state.update_data(grant_user_id=user.id, grant_user_info=_user_info(user))
    await state.set_state(AdminStates.grant_days)
    await message.answer(
        ru.ADMIN_GRANT_ASK_DAYS.format(user_info=_user_info(user)),
        reply_markup=grant_days_choice(),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("admin:grant_days:"), AdminStates.grant_days)
async def cb_grant_days(callback: CallbackQuery, state: FSMContext) -> None:
    days = int(callback.data.split(":")[-1])  # type: ignore[union-attr]
    data = await state.get_data()
    user_info = data.get("grant_user_info", "—")

    await state.update_data(grant_days=days)
    await state.set_state(AdminStates.grant_confirm)
    await _edit_or_answer(
        callback,
        ru.ADMIN_GRANT_CONFIRM.format(user_info=user_info, days=days),
        confirm_yes_no("admin:grant_confirm"),
    )
    await callback.answer()


@router.callback_query(F.data == "admin:grant_confirm", AdminStates.grant_confirm)
async def cb_grant_confirm(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession,
) -> None:
    data = await state.get_data()
    user_id = data.get("grant_user_id")
    days = data.get("grant_days")
    await state.clear()

    if not user_id or not days:
        await _edit_or_answer(callback, ru.ADMIN_CANCELLED, admin_back())
        await callback.answer()
        return

    sub = await admin_service.grant_manual_days(session, int(user_id), int(days))
    await _edit_or_answer(
        callback,
        ru.ADMIN_GRANT_DONE.format(
            days=days,
            expires_at=sub.expires_at.strftime("%d.%m.%Y %H:%M"),
        ),
        admin_back(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:user_grant:"))
async def cb_user_grant(callback: CallbackQuery, state: FSMContext, session: AsyncSession) -> None:
    """Быстрая выдача дней из карточки юзера."""
    user_id = int(callback.data.split(":")[-1])  # type: ignore[union-attr]
    user = await admin_service.find_user(session, str(user_id))
    if user is None:
        await callback.answer("Юзер не найден", show_alert=True)
        return

    await state.update_data(grant_user_id=user.id, grant_user_info=_user_info(user))
    await state.set_state(AdminStates.grant_days)
    await _edit_or_answer(
        callback,
        ru.ADMIN_GRANT_ASK_DAYS.format(user_info=_user_info(user)),
        grant_days_choice(),
    )
    await callback.answer()


# ====== Бан / Разбан ===================================================

@router.callback_query(F.data == "admin:ban")
async def cb_admin_ban(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.ban_user_id)
    await _edit_or_answer(callback, ru.ADMIN_BAN_ASK_USER, admin_cancel())
    await callback.answer()


@router.message(AdminStates.ban_user_id)
async def on_ban_user_id(message: Message, state: FSMContext, session: AsyncSession) -> None:
    user = await admin_service.find_user(session, (message.text or "").strip())
    await state.clear()
    if user is None:
        await message.answer(ru.ADMIN_USER_NOT_FOUND, reply_markup=admin_back())
        return
    await message.answer(
        _format_user_card(await admin_service.get_user_card(session, user.id)),  # type: ignore[arg-type]
        reply_markup=ban_choice(user.id, user.is_banned),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("admin:user_ban:"))
async def cb_user_ban(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[-1])  # type: ignore[union-attr]
    user = await admin_service.find_user(session, str(user_id))
    if user is None:
        await callback.answer("Юзер не найден", show_alert=True)
        return
    await admin_service.ban_user(session, user_id)
    await _edit_or_answer(
        callback,
        ru.ADMIN_BAN_DONE.format(user_info=_user_info(user)),
        admin_back(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:user_unban:"))
async def cb_user_unban(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[-1])  # type: ignore[union-attr]
    user = await admin_service.find_user(session, str(user_id))
    if user is None:
        await callback.answer("Юзер не найден", show_alert=True)
        return
    await admin_service.unban_user(session, user_id)
    await _edit_or_answer(
        callback,
        ru.ADMIN_UNBAN_DONE.format(user_info=_user_info(user)),
        admin_back(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:user_payments:"))
async def cb_user_payments(callback: CallbackQuery, session: AsyncSession) -> None:
    user_id = int(callback.data.split(":")[-1])  # type: ignore[union-attr]
    payments = await admin_service.list_recent_payments(session, user_id=user_id, limit=20)
    text = ru.ADMIN_PAYMENTS_TITLE.format(
        filter_name=f"юзер #{user_id}",
        payments=_format_payments(payments),
    )
    await _edit_or_answer(callback, text, admin_back())
    await callback.answer()


# ====== Рассылка =======================================================

@router.callback_query(F.data == "admin:broadcast")
async def cb_admin_broadcast(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.broadcast_target)
    await _edit_or_answer(callback, ru.ADMIN_BROADCAST_TARGET, broadcast_target_choice())
    await callback.answer()


@router.callback_query(F.data.startswith("admin:bcast_target:"), AdminStates.broadcast_target)
async def cb_broadcast_target(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession,
) -> None:
    target = callback.data.split(":")[-1]  # type: ignore[union-attr]
    if target not in ("all", "active", "expired"):
        await callback.answer()
        return

    count = await admin_service.count_broadcast_recipients(session, target)  # type: ignore[arg-type]
    await state.update_data(bcast_target=target, bcast_recipients=count)
    await state.set_state(AdminStates.broadcast_text)
    await _edit_or_answer(
        callback,
        ru.ADMIN_BROADCAST_ASK_TEXT.format(
            target_name=ru.ADMIN_BROADCAST_TARGET_NAMES[target],
            recipients=count,
        ),
        admin_cancel(),
    )
    await callback.answer()


@router.message(AdminStates.broadcast_text)
async def on_broadcast_text(message: Message, state: FSMContext) -> None:
    import html as _html
    from aiogram.exceptions import TelegramBadRequest

    text = message.html_text if message.html_text else (message.text or "")
    if not text.strip():
        await message.answer("Текст не может быть пустым.")
        return

    data = await state.get_data()
    target = data.get("bcast_target", "all")
    recipients = data.get("bcast_recipients", 0)
    await state.update_data(bcast_text=text)
    await state.set_state(AdminStates.broadcast_confirm)

    # Превью: сам текст идёт как-есть (админ видит свой HTML как Telegram его отрендерит).
    # Если HTML сломан — Telegram вернёт ошибку, покажем plaintext-фолбэк.
    try:
        await message.answer(
            ru.ADMIN_BROADCAST_CONFIRM.format(
                target_name=ru.ADMIN_BROADCAST_TARGET_NAMES[target],
                recipients=recipients,
                text=text,
            ),
            reply_markup=confirm_yes_no("admin:bcast_confirm"),
            parse_mode="HTML",
        )
    except TelegramBadRequest as e:
        logger.warning("Broadcast preview: невалидный HTML (%s) — показываю plaintext", e)
        await message.answer(
            ru.ADMIN_BROADCAST_CONFIRM.format(
                target_name=ru.ADMIN_BROADCAST_TARGET_NAMES[target],
                recipients=recipients,
                text=_html.escape(message.text or ""),
            ).replace("<b>", "").replace("</b>", ""),
            reply_markup=confirm_yes_no("admin:bcast_confirm"),
        )


@router.callback_query(F.data == "admin:bcast_confirm", AdminStates.broadcast_confirm)
async def cb_broadcast_confirm(
    callback: CallbackQuery, state: FSMContext, bot: Bot,
) -> None:
    data = await state.get_data()
    target = data.get("bcast_target", "all")
    text = data.get("bcast_text", "")
    await state.clear()

    await _edit_or_answer(callback, ru.ADMIN_BROADCAST_STARTED, admin_back())
    await callback.answer()

    # Запускаем рассылку в фоне — не блокируем UI админки
    asyncio.create_task(_run_broadcast(bot, callback, target, text))


async def _run_broadcast(
    bot: Bot, callback: CallbackQuery, target: str, text: str,
) -> None:
    sent, failed = await admin_service.broadcast(
        bot, async_session, target, text,  # type: ignore[arg-type]
    )
    try:
        await bot.send_message(
            callback.from_user.id,
            ru.ADMIN_BROADCAST_DONE.format(sent=sent, failed=failed),
            reply_markup=admin_back(),
            parse_mode="HTML",
        )
    except Exception as e:
        logger.exception("Не удалось отправить отчёт о рассылке: %s", e)


# ====== Платежи ========================================================

@router.callback_query(F.data == "admin:payments")
async def cb_admin_payments(callback: CallbackQuery, session: AsyncSession) -> None:
    payments = await admin_service.list_recent_payments(session, limit=20)
    await _edit_or_answer(
        callback,
        ru.ADMIN_PAYMENTS_TITLE.format(
            filter_name=ru.ADMIN_PAYMENTS_FILTER_NAMES["all"],
            payments=_format_payments(payments),
        ),
        payments_filter(),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:payments_filter:"))
async def cb_payments_filter(callback: CallbackQuery, session: AsyncSession) -> None:
    flt = callback.data.split(":")[-1]  # type: ignore[union-attr]
    status_map = {
        "all": None,
        "paid": PaymentStatus.PAID,
        "pending": PaymentStatus.PENDING,
        "failed": PaymentStatus.FAILED,
    }
    status = status_map.get(flt)
    payments = await admin_service.list_recent_payments(
        session, status_filter=status, limit=20,
    )
    await _edit_or_answer(
        callback,
        ru.ADMIN_PAYMENTS_TITLE.format(
            filter_name=ru.ADMIN_PAYMENTS_FILTER_NAMES.get(flt, flt),
            payments=_format_payments(payments),
        ),
        payments_filter(),
    )
    await callback.answer()


def _format_payments(payments: list) -> str:
    if not payments:
        return ru.ADMIN_PAYMENTS_EMPTY
    lines = []
    for p in payments:
        lines.append(ru.ADMIN_PAYMENTS_ITEM.format(
            id=p.id,
            status=p.status.value,
            amount=_fmt_money(p.amount),
            provider=p.provider.value,
            user_id=p.user_id,
            tariff=p.tariff.value,
            created_at=p.created_at.strftime("%d.%m.%Y %H:%M"),
        ))
    return "\n\n".join(lines)


# ====== Пересинхрон mtg.toml ===========================================

@router.callback_query(F.data == "admin:resync")
async def cb_admin_resync(callback: CallbackQuery, session: AsyncSession) -> None:
    try:
        count = await admin_service.resync_mtg_config(session)
    except Exception as e:
        logger.exception("Resync failed: %s", e)
        await _edit_or_answer(callback, ru.ADMIN_RESYNC_FAILED.format(error=e), admin_back())
        await callback.answer()
        return
    await _edit_or_answer(callback, ru.ADMIN_RESYNC_DONE.format(count=count), admin_back())
    await callback.answer()


# ====== utils ==========================================================

def _user_info(user) -> str:
    if user.username:
        return f"@{user.username} (#{user.id})"
    name = user.first_name or "—"
    return f"{name} (#{user.id})"


def _fmt_money(amount: Decimal) -> str:
    if amount == int(amount):
        return str(int(amount))
    return f"{amount:.2f}"


async def _edit_or_answer(callback: CallbackQuery, text: str, reply_markup) -> None:
    """Пытаемся отредактировать предыдущее сообщение, если нельзя — отправляем новое."""
    try:
        await callback.message.edit_text(  # type: ignore[union-attr]
            text, reply_markup=reply_markup, parse_mode="HTML",
        )
    except Exception:
        await callback.message.answer(  # type: ignore[union-attr]
            text, reply_markup=reply_markup, parse_mode="HTML",
        )
