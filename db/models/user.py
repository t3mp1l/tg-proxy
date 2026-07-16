from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    referrer_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=True
    )
    trial_used: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    referral_limit_notified: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    # Одноразовый бонус +5 дней за подписку на TG-канал @droog_MT.
    channel_bonus_claimed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False,
    )

    referrer: Mapped["User | None"] = relationship(
        "User", remote_side=[id], foreign_keys=[referrer_id]
    )
    subscription: Mapped["Subscription | None"] = relationship(
        "Subscription", back_populates="user", uselist=False
    )
    secret: Mapped["Secret | None"] = relationship(
        "Secret", back_populates="user", uselist=False
    )


from db.models.subscription import Subscription  # noqa: E402
from db.models.secret import Secret  # noqa: E402
