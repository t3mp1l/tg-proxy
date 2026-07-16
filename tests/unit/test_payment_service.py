"""T7–T11: unit-тесты bot.services.payment_service."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from bot.services.payment_service import confirm_payment, get_pending_payment
from db.models.payment import PaymentStatus, Tariff
from db.models.secret import Secret
from db.models.subscription import Subscription
from tests.conftest import make_payment, make_subscription, make_user


async def test_t7_confirm_payment_happy_path(session):
    """T7. confirm_payment: pending → paid, создаёт подписку, выдаёт secret."""
    await make_user(session, user_id=1)
    payment = await make_payment(session, 1, tariff=Tariff.MONTH_1)

    await confirm_payment(session, payment.id, external_id="ext-123")

    await session.refresh(payment)
    assert payment.status == PaymentStatus.PAID
    assert payment.external_id == "ext-123"
    assert payment.paid_at is not None

    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == 1)
    )
    sub = sub_result.scalar_one()
    assert sub.is_trial is False
    now = datetime.now(timezone.utc)
    assert now + timedelta(days=29) < sub.expires_at < now + timedelta(days=31)

    secret_result = await session.execute(select(Secret).where(Secret.user_id == 1))
    secret = secret_result.scalar_one()
    assert secret.is_active is True


async def test_t8_confirm_idempotent_via_pending(session):
    """T8. Повторная доставка webhook: get_pending_payment возвращает None после confirm."""
    await make_user(session, user_id=1)
    payment = await make_payment(session, 1)

    pending_first = await get_pending_payment(session, payment.id)
    assert pending_first is not None

    await confirm_payment(session, payment.id)

    # Второй webhook-вызов тем же payment_id — пути на confirm уже нет.
    pending_second = await get_pending_payment(session, payment.id)
    assert pending_second is None


async def test_t9_confirm_extends_existing_subscription(session):
    """T9. Продление: expires_at суммируется, а не сбрасывается."""
    await make_user(session, user_id=1)
    old_expires = datetime.now(timezone.utc) + timedelta(days=5)
    await make_subscription(session, 1, expires_at=old_expires, is_trial=False)
    payment = await make_payment(session, 1, tariff=Tariff.MONTH_1)

    await confirm_payment(session, payment.id)

    result = await session.execute(select(Subscription).where(Subscription.user_id == 1))
    sub = result.scalar_one()
    # base = max(now, old_expires) = old_expires → + 30 дней
    expected = old_expires + timedelta(days=30)
    assert abs((sub.expires_at - expected).total_seconds()) < 5


# T10/T11 (реф-бонус при оплате) удалены 2026-04-24: по новой политике
# реф-бонус +3 дня даётся сразу при /start реферала через
# grant_referral_join_bonus (тестируется в test_start_handler.py),
# а не при первой платной покупке.
