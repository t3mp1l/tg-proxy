from datetime import datetime
from enum import StrEnum

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from db.models.base import Base


class NotificationType(StrEnum):
    PRE_EXPIRE = "pre_expire"
    EXPIRE = "expire"


class NotificationSent(Base):
    __tablename__ = "notifications_sent"
    __table_args__ = (
        # На 1 подписку — максимум 1 уведомление каждого типа.
        # БД-гард от дублей при крашe/рестарте scheduler.
        UniqueConstraint(
            "subscription_id", "type",
            name="uq_notifications_sent_subscription_type",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    subscription_id: Mapped[int] = mapped_column(
        ForeignKey("subscriptions.id"), nullable=False
    )
    type: Mapped[NotificationType] = mapped_column(
        Enum(
            NotificationType,
            name="notification_type",
            values_callable=lambda e: [x.value for x in e],
        ),
        nullable=False,
    )
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
