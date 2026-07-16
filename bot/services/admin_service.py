"""
Бизнес-логика админ-панели.

- grant_manual_days — ручная выдача подписки (не платёж)
- ban_user / unban_user
- collect_stats — сводная статистика
- broadcast — рассылка с отчётом
- find_user — поиск по id или @username
- get_user_card — карточка юзера
- resync_mtg_config — принудительная пересинхронизация mtg.toml
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from bot.services.vpn_service import disable_vpn_access, ensure_vpn_access
from db.models.payment import Payment, PaymentProvider, PaymentStatus, Tariff
from db.models.referral import Referral
from db.models.subscription import Subscription
from db.models.user import User

logger = logging.getLogger(__name__)

TARIFF_DAYS: dict[Tariff, int] = {
    Tariff.MONTH_1: 30,
    Tariff.MONTH_3: 90,
    Tariff.MONTH_12: 365,
}

TARIFF_PRICE_RUB: dict[Tariff, int] = {
    Tariff.MONTH_1: 149,
    Tariff.MONTH_3: 399,
    Tariff.MONTH_12: 1290,
}


# --- Manual grant ---

async def grant_manual_days(
    session: AsyncSession, user_id: int, days: int,
) -> Subscription:
    """Ручная выдача +N дней подписки. Не создаёт Payment."""
    now = datetime.now(timezone.utc)

    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == user_id)
    )
    sub = sub_result.scalar_one_or_none()

    if sub is None:
        sub = Subscription(
            user_id=user_id,
            expires_at=now + timedelta(days=days),
            is_trial=False,
            trial_unlocked=True,
        )
        session.add(sub)
    elif sub.is_trial and not sub.trial_unlocked:
        # Админ выдаёт дни юзеру в invite-gate — обнуляем замороженный буфер.
        sub.expires_at = now + timedelta(days=days)
        sub.is_trial = False
        sub.trial_unlocked = True
    else:
        base = max(now, sub.expires_at)
        sub.expires_at = base + timedelta(days=days)
        sub.is_trial = False
        sub.trial_unlocked = True

    await session.flush()

    await ensure_vpn_access(session, user_id)

    logger.info("Manual grant: user=%d, +%d дней, expires=%s", user_id, days, sub.expires_at)
    return sub


# --- Ban ---

async def ban_user(session: AsyncSession, user_id: int) -> bool:
    """Забанить юзера: is_banned=True + отключение в Marzban."""
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        return False
    user.is_banned = True
    await session.flush()
    await disable_vpn_access(user_id)
    logger.info("Забанен user=%d", user_id)
    return True


async def unban_user(session: AsyncSession, user_id: int) -> bool:
    """Разбанить юзера. Доступ к прокси автоматически НЕ восстанавливается."""
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        return False
    user.is_banned = False
    await session.flush()
    logger.info("Разбанен user=%d", user_id)
    return True


# --- Stats ---

@dataclass
class AdminStats:
    total_users: int
    active_subs_paid: int
    active_subs_trial: int
    expired_subs: int
    mrr_rub: Decimal  # оценка по активным платным × цена тарифа/мес
    revenue_30d: Decimal
    revenue_30d_count: int
    revenue_total: Decimal
    revenue_total_count: int
    trial_to_paid_conversion: float  # 0..1
    churn_30d: float  # 0..1
    avg_order_rub: Decimal
    by_provider: dict[PaymentProvider, tuple[int, Decimal]]


async def collect_stats(session: AsyncSession) -> AdminStats:
    now = datetime.now(timezone.utc)
    month_ago = now - timedelta(days=30)

    total_users = (await session.execute(select(func.count()).select_from(User))).scalar() or 0

    active_paid = (await session.execute(
        select(func.count()).select_from(Subscription).where(
            Subscription.expires_at > now, Subscription.is_trial.is_(False),
        )
    )).scalar() or 0

    active_trial = (await session.execute(
        select(func.count()).select_from(Subscription).where(
            Subscription.expires_at > now, Subscription.is_trial.is_(True),
        )
    )).scalar() or 0

    expired = (await session.execute(
        select(func.count()).select_from(Subscription).where(Subscription.expires_at <= now)
    )).scalar() or 0

    # MRR: для каждого активного платного юзера берём последний PAID-платёж (DISTINCT ON).
    # Один SQL вместо N+1: раньше было по SELECT на юзера.
    mrr = Decimal(0)
    last_payments_stmt = (
        select(Payment.user_id, Payment.tariff, Payment.amount)
        .distinct(Payment.user_id)
        .join(
            Subscription,
            and_(
                Subscription.user_id == Payment.user_id,
                Subscription.expires_at > now,
                Subscription.is_trial.is_(False),
            ),
        )
        .where(
            Payment.status == PaymentStatus.PAID,
            Payment.currency == "RUB",
        )
        .order_by(Payment.user_id, Payment.paid_at.desc())
    )
    for _uid, tariff, amount in (await session.execute(last_payments_stmt)).all():
        days = TARIFF_DAYS.get(tariff, 30)
        mrr += (amount * Decimal(30)) / Decimal(days)

    revenue_30d_row = (await session.execute(
        select(func.coalesce(func.sum(Payment.amount), 0), func.count()).where(
            Payment.status == PaymentStatus.PAID,
            Payment.paid_at >= month_ago,
            Payment.currency == "RUB",
        )
    )).one()
    revenue_30d = Decimal(revenue_30d_row[0])
    revenue_30d_count = int(revenue_30d_row[1])

    revenue_total_row = (await session.execute(
        select(func.coalesce(func.sum(Payment.amount), 0), func.count()).where(
            Payment.status == PaymentStatus.PAID,
            Payment.currency == "RUB",
        )
    )).one()
    revenue_total = Decimal(revenue_total_row[0])
    revenue_total_count = int(revenue_total_row[1])

    # Конверсия триал→оплата: доля юзеров с trial_used=True, у которых был хоть один PAID платёж
    trial_users = (await session.execute(
        select(func.count()).select_from(User).where(User.trial_used.is_(True))
    )).scalar() or 0
    paid_trial_users = (await session.execute(
        select(func.count(func.distinct(Payment.user_id))).join(
            User, User.id == Payment.user_id,
        ).where(
            Payment.status == PaymentStatus.PAID,
            User.trial_used.is_(True),
        )
    )).scalar() or 0
    conv = (paid_trial_users / trial_users) if trial_users else 0.0

    # Churn за 30д: истекли в [now-30d; now], не продлили.
    # Один SQL с NOT EXISTS — раньше был N+1 (SELECT COUNT на каждую подписку).
    churn_stmt = (
        select(
            func.count().label("total"),
            func.count().filter(
                ~select(Payment.id).where(
                    Payment.user_id == Subscription.user_id,
                    Payment.status == PaymentStatus.PAID,
                    Payment.paid_at > Subscription.expires_at,
                ).exists()
            ).label("not_renewed"),
        )
        .select_from(Subscription)
        .where(
            Subscription.expires_at >= month_ago,
            Subscription.expires_at <= now,
            Subscription.is_trial.is_(False),
        )
    )
    churn_row = (await session.execute(churn_stmt)).one()
    total_expired = int(churn_row.total)
    not_renewed = int(churn_row.not_renewed)
    churn = (not_renewed / total_expired) if total_expired else 0.0

    avg_order = (revenue_total / revenue_total_count) if revenue_total_count else Decimal(0)

    # По провайдерам
    by_provider: dict[PaymentProvider, tuple[int, Decimal]] = {}
    for provider in PaymentProvider:
        row = (await session.execute(
            select(func.count(), func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.provider == provider, Payment.status == PaymentStatus.PAID,
            )
        )).one()
        by_provider[provider] = (int(row[0]), Decimal(row[1]))

    return AdminStats(
        total_users=total_users,
        active_subs_paid=active_paid,
        active_subs_trial=active_trial,
        expired_subs=expired,
        mrr_rub=mrr,
        revenue_30d=revenue_30d,
        revenue_30d_count=revenue_30d_count,
        revenue_total=revenue_total,
        revenue_total_count=revenue_total_count,
        trial_to_paid_conversion=conv,
        churn_30d=churn,
        avg_order_rub=avg_order,
        by_provider=by_provider,
    )


# --- Broadcast ---

BroadcastTarget = Literal["all", "active", "expired"]


async def count_broadcast_recipients(
    session: AsyncSession, target: BroadcastTarget,
) -> int:
    now = datetime.now(timezone.utc)
    stmt = select(func.count()).select_from(User).where(User.is_banned.is_(False))
    if target == "active":
        stmt = stmt.join(Subscription, Subscription.user_id == User.id).where(
            Subscription.expires_at > now,
        )
    elif target == "expired":
        stmt = stmt.join(Subscription, Subscription.user_id == User.id).where(
            Subscription.expires_at <= now,
        )
    return (await session.execute(stmt)).scalar() or 0


async def _broadcast_user_ids(
    session: AsyncSession, target: BroadcastTarget,
) -> list[int]:
    now = datetime.now(timezone.utc)
    stmt = select(User.id).where(User.is_banned.is_(False))
    if target == "active":
        stmt = stmt.join(Subscription, Subscription.user_id == User.id).where(
            Subscription.expires_at > now,
        )
    elif target == "expired":
        stmt = stmt.join(Subscription, Subscription.user_id == User.id).where(
            Subscription.expires_at <= now,
        )
    result = await session.execute(stmt)
    return [r[0] for r in result.all()]


async def broadcast(
    bot: Bot,
    session_factory: async_sessionmaker,
    target: BroadcastTarget,
    text: str,
) -> tuple[int, int]:
    """Разослать текст. Возвращает (sent, failed)."""
    async with session_factory() as session:
        user_ids = await _broadcast_user_ids(session, target)

    sent = 0
    failed = 0
    for uid in user_ids:
        try:
            await bot.send_message(uid, text, parse_mode="HTML")
            sent += 1
        except TelegramAPIError:
            failed += 1
        await asyncio.sleep(0.05)  # 20 msg/sec — safe

    logger.info("Broadcast: target=%s, sent=%d, failed=%d", target, sent, failed)
    return sent, failed


# --- User search & card ---

async def find_user(session: AsyncSession, query: str) -> User | None:
    """Найти юзера по user_id (число) или @username."""
    q = query.strip().lstrip("@")
    if q.isdigit():
        result = await session.execute(select(User).where(User.id == int(q)))
    else:
        result = await session.execute(select(User).where(User.username == q))
    return result.scalar_one_or_none()


@dataclass
class UserCard:
    user: User
    subscription: Subscription | None
    vpn_username: str
    referrals_total: int
    referrals_paid: int
    payments_count: int
    payments_sum_rub: Decimal


async def get_user_card(session: AsyncSession, user_id: int) -> UserCard | None:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        return None

    sub = (await session.execute(
        select(Subscription).where(Subscription.user_id == user_id)
    )).scalar_one_or_none()

    ref_total = (await session.execute(
        select(func.count()).select_from(Referral).where(Referral.referrer_id == user_id)
    )).scalar() or 0
    ref_paid = (await session.execute(
        select(func.count()).select_from(Referral).where(
            Referral.referrer_id == user_id, Referral.bonus_granted.is_(True),
        )
    )).scalar() or 0

    pay_row = (await session.execute(
        select(func.count(), func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.user_id == user_id,
            Payment.status == PaymentStatus.PAID,
            Payment.currency == "RUB",
        )
    )).one()
    pay_count = int(pay_row[0])
    pay_sum = Decimal(pay_row[1])

    return UserCard(
        user=user,
        subscription=sub,
        vpn_username=f"tg_{user_id}",
        referrals_total=ref_total,
        referrals_paid=ref_paid,
        payments_count=pay_count,
        payments_sum_rub=pay_sum,
    )


# --- Payments list ---

async def list_recent_payments(
    session: AsyncSession,
    status_filter: PaymentStatus | None = None,
    user_id: int | None = None,
    limit: int = 20,
) -> list[Payment]:
    stmt = select(Payment).order_by(Payment.created_at.desc()).limit(limit)
    if status_filter is not None:
        stmt = stmt.where(Payment.status == status_filter)
    if user_id is not None:
        stmt = stmt.where(Payment.user_id == user_id)
    result = await session.execute(stmt)
    return list(result.scalars().all())


# --- Resync mtg.toml ---

async def resync_mtg_config(session: AsyncSession) -> int:
    """Пересинхронизировать активные подписки в Marzban."""
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(Subscription.user_id).where(Subscription.expires_at > now)
    )
    user_ids = list(result.scalars().all())
    for user_id in user_ids:
        await ensure_vpn_access(session, user_id)
    logger.info("Resync Marzban users: active=%d", len(user_ids))
    return len(user_ids)
