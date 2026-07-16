from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.models.base import Base


class PaymentProvider(StrEnum):
    CRYPTOBOT = "cryptobot"
    TELEGRAM_STARS = "telegram_stars"
    LAVA = "lava"


class Tariff(StrEnum):
    MONTH_1 = "month_1"
    MONTH_3 = "month_3"
    MONTH_12 = "month_12"


class PaymentStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        # Webhook ищет pending-платёж по external_id
        Index("ix_payments_external_id", "external_id"),
        # /stats, polling: часто фильтруем по user_id + status
        Index("ix_payments_user_id_status", "user_id", "status"),
        # Polling CryptoBot фильтрует по created_at > threshold
        Index("ix_payments_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    provider: Mapped[PaymentProvider] = mapped_column(
        Enum(
            PaymentProvider,
            name="payment_provider",
            values_callable=lambda e: [x.value for x in e],
        ),
        nullable=False,
    )
    external_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, server_default="RUB")
    tariff: Mapped[Tariff] = mapped_column(
        Enum(Tariff, name="tariff", values_callable=lambda e: [x.value for x in e]),
        nullable=False,
    )
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(
            PaymentStatus,
            name="payment_status",
            values_callable=lambda e: [x.value for x in e],
        ),
        nullable=False,
        server_default="pending",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User")


from db.models.user import User  # noqa: E402, F811
