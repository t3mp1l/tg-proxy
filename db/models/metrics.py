from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from db.models.base import Base


class MetricsDaily(Base):
    """Ежедневный snapshot ключевых метрик.

    Заполняется scheduler-ом в 00:05 UTC за предыдущие сутки.
    Используется в админ-команде /metrics и для исторических графиков.
    """

    __tablename__ = "metrics_daily"

    # date используем как PK — один snapshot в день
    day: Mapped[date] = mapped_column(Date, primary_key=True)

    # Пользователи
    total_users: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    new_users: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dau: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # Daily Active Users — кто писал боту

    # Подписки
    active_paid: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_trial: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expired: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    banned: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Платежи за день
    payments_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revenue_rub: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)

    # Рефералы за день
    referrals_joined: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    referrals_paid: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
