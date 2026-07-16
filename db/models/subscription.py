from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        # Scheduler пробегает по истекающим — без индекса это seq scan по всем.
        Index("ix_subscriptions_expires_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), unique=True, nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_trial: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # Legacy-флаг. До 2026-04-24: означал «триал разблокирован, 3 дня тикают».
    # После рефакторинга все новые триалы сразу trial_unlocked=True — этот
    # флаг остаётся для обратной совместимости со старыми записями. Используй
    # `relay_unlocked` для invite-gate на relay-ссылку.
    trial_unlocked: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False,
    )
    # Invite-gate для relay-ссылки. False → юзер видит только direct-ссылку;
    # True → выдаётся также relay (обход белых списков). Разблокируется при
    # 3 рефералах или при покупке платной подписки.
    relay_unlocked: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", back_populates="subscription")


from db.models.user import User  # noqa: E402, F811
