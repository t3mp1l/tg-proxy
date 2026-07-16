"""/start handler — registration, trial activation, referral tracking."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from aiogram import Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import CommandStart
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bot.handlers.menu import build_main_screen
from bot.services.subscription_service import grant_referral_join_bonus
from bot.services.vpn_service import ensure_vpn_access
from bot.texts import ru
from db.models.referral import Referral
from db.models.subscription import Subscription
from db.models.user import User

logger = logging.getLogger(__name__)

router = Router()

TRIAL_DAYS = 3
# Порог приглашений для открытия relay-ссылки («Обход глушилок»).
RELAY_GATE_THRESHOLD = 3


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession, db_user: User) -> None:
    args = message.text.split(maxsplit=1)[1] if message.text and " " in message.text else ""

    # Handle referral link: /start ref_<user_id>
    if args.startswith("ref_") and db_user.referrer_id is None:
        try:
            referrer_id = int(args[4:])
        except (ValueError, TypeError):
            referrer_id = None

        if referrer_id is not None and referrer_id != db_user.id:
            referrer_exists = await session.execute(
                select(User.id).where(User.id == referrer_id)
            )
            if referrer_exists.scalar_one_or_none() is not None:
                db_user.referrer_id = referrer_id
                referral = Referral(
                    referrer_id=referrer_id,
                    referred_id=db_user.id,
                )
                session.add(referral)
                await session.flush()

                # 1) Сразу +3 дня рефереру (не ждём оплату — по новой политике).
                try:
                    await grant_referral_join_bonus(
                        session, referrer_id, referral, bot=message.bot,
                    )
                except TelegramAPIError as e:
                    logger.warning(
                        "Не удалось начислить join-бонус рефу %d: %s", referrer_id, e
                    )

                # 2) Проверить не открылся ли relay у реферера (3-й реферал).
                await _maybe_unlock_relay_gate(
                    session, referrer_id, bot=message.bot,
                )

    # Активный профиль: триал или платная не-истекшая подписка → просто
    # показываем главный экран. Плюс ленивая миграция старых юзеров в gated.
    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == db_user.id)
    )
    sub = sub_result.scalar_one_or_none()

    if sub is not None:
        # Lazy-migration: до 2026-04-24 новые юзеры попадали в invite-gate
        # (trial_unlocked=False, expires_at = now+30d, без секрета).
        # Новая модель: все имеют direct сразу. Поэтому такие висячие записи
        # апгрейдим при первом /start — выдаём 3 дня триала, секрет, и флаг.
        if sub.is_trial and not sub.trial_unlocked:
            now = datetime.now(timezone.utc)
            sub.trial_unlocked = True
            sub.expires_at = now + timedelta(days=TRIAL_DAYS)
            # relay_unlocked остаётся False — пусть инвайтит или платит.
            await session.flush()
            await ensure_vpn_access(session, db_user.id)
            logger.info(
                "Lazy-migration: юзер %d из старого gated переведён в active trial",
                db_user.id,
            )

        if sub.expires_at > datetime.now(timezone.utc):
            text, keyboard = await build_main_screen(session, db_user)
            await message.answer(text, parse_mode="HTML", reply_markup=keyboard)
            return

    # Новый юзер (нет подписки и триал не использован) — сразу активируем
    # триал на 3 дня. Direct-ссылка работает сразу, relay за инвайт-гейтом.
    # Race: параллельный /start может создать подписку первым. user_id в
    # subscriptions.unique — вторая вставка упадёт IntegrityError. Ловим
    # через savepoint, отдаём юзеру существующие ссылки.
    if not db_user.trial_used:
        now = datetime.now(timezone.utc)
        try:
            async with session.begin_nested():
                db_user.trial_used = True
                session.add(Subscription(
                    user_id=db_user.id,
                    expires_at=now + timedelta(days=TRIAL_DAYS),
                    is_trial=True,
                    trial_unlocked=True,
                    relay_unlocked=False,
                ))
                await session.flush()
        except IntegrityError:
            logger.info(
                "Триал user=%d уже создан параллельным /start — отдаю существующий",
                db_user.id,
            )

        # Секрет выдаётся всегда — direct-ссылка должна работать сразу.
        await ensure_vpn_access(session, db_user.id)

        text, keyboard = await build_main_screen(session, db_user)
        await message.answer(text, parse_mode="HTML", reply_markup=keyboard)
        return

    # Триал использован, активной подписки нет → приглашаем купить.
    text, keyboard = await build_main_screen(session, db_user)
    await message.answer(text, parse_mode="HTML", reply_markup=keyboard)


async def _maybe_unlock_relay_gate(
    session: AsyncSession,
    referrer_id: int,
    bot,
) -> None:
    """Открыть relay рефереру, если у него накопилось 3 приглашения.

    Идемпотентно: если relay_unlocked=True уже (пригласил раньше, купил
    платную подписку и т.п.) — выходит. Иначе ставит relay_unlocked=True
    и шлёт поздравление.

    НЕ трогает expires_at / trial_unlocked — только раскрывает relay.
    """
    # with_for_update() — блокирует строку Subscription на время транзакции.
    # Защита от race при конкурентных /start: без блокировки два 3х
    # реферала могли бы одновременно пройти проверку и дважды сделать update
    # (второй — no-op, но логика должна быть чистой).
    sub_result = await session.execute(
        select(Subscription)
        .where(Subscription.user_id == referrer_id)
        .with_for_update()
    )
    sub = sub_result.scalar_one_or_none()
    if sub is None or sub.relay_unlocked:
        return

    count_result = await session.execute(
        select(func.count()).where(Referral.referrer_id == referrer_id)
    )
    count = count_result.scalar() or 0
    if count < RELAY_GATE_THRESHOLD:
        return

    sub.relay_unlocked = True
    await session.flush()

    logger.info(
        "Relay-gate открыт: user=%d, 3 рефералов приглашены", referrer_id,
    )

    try:
        await bot.send_message(
            referrer_id, ru.RELAY_UNLOCK_NOTIFY, parse_mode="HTML",
        )
    except TelegramAPIError as e:
        logger.warning(
            "Не смог уведомить рефа %d о разблокировке relay: %s", referrer_id, e,
        )
