"""Подсчёт и запись ежедневных метрик в таблицу metrics_daily.

Вызывается из scheduler-а в 00:05 UTC за предыдущие сутки.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.metrics import MetricsDaily
from db.models.payment import Payment, PaymentStatus
from db.models.referral import Referral
from db.models.subscription import Subscription
from db.models.user import User

logger = logging.getLogger(__name__)


async def collect_daily(session: AsyncSession, target_day: date) -> MetricsDaily:
    """Посчитать snapshot за указанный день и upsert-ить в metrics_daily."""
    day_start = datetime.combine(target_day, time.min, tzinfo=timezone.utc)
    day_end = day_start + timedelta(days=1)
    now = datetime.now(timezone.utc)

    # Снапшот total_users/active/expired/banned берём на момент ЗАПУСКА подсчёта,
    # а не "на конец дня" — для совместимости с /stats.
    total_users = (await session.execute(
        select(func.count()).select_from(User)
    )).scalar() or 0

    new_users = (await session.execute(
        select(func.count()).select_from(User).where(
            and_(User.created_at >= day_start, User.created_at < day_end),
        )
    )).scalar() or 0

    dau = (await session.execute(
        select(func.count()).select_from(User).where(
            and_(User.last_seen_at >= day_start, User.last_seen_at < day_end),
        )
    )).scalar() or 0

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
        select(func.count()).select_from(Subscription).where(
            Subscription.expires_at <= now,
        )
    )).scalar() or 0

    banned = (await session.execute(
        select(func.count()).select_from(User).where(User.is_banned.is_(True))
    )).scalar() or 0

    pay_row = (await session.execute(
        select(func.count(), func.coalesce(func.sum(Payment.amount), 0)).where(
            Payment.status == PaymentStatus.PAID,
            Payment.paid_at >= day_start,
            Payment.paid_at < day_end,
            Payment.currency == "RUB",
        )
    )).one()
    payments_count = int(pay_row[0])
    revenue_rub = Decimal(pay_row[1])

    ref_joined = (await session.execute(
        select(func.count()).select_from(Referral).where(
            and_(Referral.created_at >= day_start, Referral.created_at < day_end),
        )
    )).scalar() or 0

    ref_paid = (await session.execute(
        select(func.count()).select_from(Referral).where(
            and_(
                Referral.bonus_granted.is_(True),
                Referral.bonus_granted_at >= day_start,
                Referral.bonus_granted_at < day_end,
            ),
        )
    )).scalar() or 0

    data = {
        "day": target_day,
        "total_users": total_users,
        "new_users": new_users,
        "dau": dau,
        "active_paid": active_paid,
        "active_trial": active_trial,
        "expired": expired,
        "banned": banned,
        "payments_count": payments_count,
        "revenue_rub": revenue_rub,
        "referrals_joined": ref_joined,
        "referrals_paid": ref_paid,
    }

    # UPSERT — при повторном запуске перезаписываем
    stmt = insert(MetricsDaily).values(**data)
    stmt = stmt.on_conflict_do_update(index_elements=[MetricsDaily.day], set_=data)
    await session.execute(stmt)
    await session.flush()

    logger.info(
        "Metrics collected for %s: users=%d, dau=%d, revenue=%s",
        target_day, total_users, dau, revenue_rub,
    )
    return MetricsDaily(**data)


async def get_last_n_days(session: AsyncSession, n: int = 7) -> list[MetricsDaily]:
    """Последние n дней метрик (новые сверху)."""
    result = await session.execute(
        select(MetricsDaily).order_by(MetricsDaily.day.desc()).limit(n)
    )
    return list(result.scalars().all())
