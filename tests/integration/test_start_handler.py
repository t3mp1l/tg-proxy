"""T12–T14: integration-тесты /start handler."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy import select

from bot.handlers.start import cmd_start
from bot.services.subscription_service import MAX_JOIN_BONUS_REFERRALS
from db.models.referral import Referral
from db.models.secret import Secret
from db.models.subscription import Subscription
from db.models.user import User
from tests.conftest import make_referral, make_subscription, make_user


def _build_message(text: str) -> MagicMock:
    message = MagicMock()
    message.text = text
    message.answer = AsyncMock()
    message.bot = MagicMock()
    message.bot.send_message = AsyncMock()
    return message


async def test_t12_start_new_user_activates_trial(session):
    """T12. Новый юзер: trial_used=True, subscription is_trial=True, secret выдан."""
    user = await make_user(session, user_id=1, trial_used=False)
    message = _build_message("/start")

    await cmd_start(message, session, user)

    assert user.trial_used is True

    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == 1)
    )
    sub = sub_result.scalar_one()
    assert sub.is_trial is True

    secret_result = await session.execute(select(Secret).where(Secret.user_id == 1))
    secret = secret_result.scalar_one()
    assert secret.is_active is True

    message.answer.assert_called_once()


async def test_t13_start_valid_referrer_binds_and_grants_join_bonus(session):
    """T13. /start ref_<валидный>: привязка + join-бонус реферу +3 дня."""
    await make_user(session, user_id=100, trial_used=True)
    new_user = await make_user(session, user_id=200, trial_used=False)
    message = _build_message("/start ref_100")

    await cmd_start(message, session, new_user)

    assert new_user.referrer_id == 100

    ref_result = await session.execute(
        select(Referral).where(Referral.referred_id == 200)
    )
    referral = ref_result.scalar_one()
    assert referral.referrer_id == 100
    assert referral.join_bonus_granted is True

    # У реферера создалась подписка на +3 дня (её не было).
    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == 100)
    )
    referrer_sub = sub_result.scalar_one()
    now = datetime.now(timezone.utc)
    assert now + timedelta(days=2, hours=23) < referrer_sub.expires_at
    assert referrer_sub.expires_at < now + timedelta(days=3, minutes=5)

    message.bot.send_message.assert_called_once()


async def test_t14_start_invalid_referrer_ignored(session):
    """T14. /start ref_<несуществующий>: referrer не привязан, Referral не создан, не падает."""
    new_user = await make_user(session, user_id=200, trial_used=False)
    message = _build_message("/start ref_99999")

    await cmd_start(message, session, new_user)

    assert new_user.referrer_id is None
    ref_result = await session.execute(
        select(Referral).where(Referral.referred_id == 200)
    )
    assert ref_result.scalar_one_or_none() is None


async def test_t19_join_bonus_creates_subscription_for_referrer_without_one(session):
    """T19. Join-бонус реферу без подписки — создаётся новая sub на +3 дня, уведомление."""
    await make_user(session, user_id=100, trial_used=True)
    new_user = await make_user(session, user_id=300, trial_used=False)
    message = _build_message("/start ref_100")

    await cmd_start(message, session, new_user)

    ref_result = await session.execute(
        select(Referral).where(Referral.referred_id == 300)
    )
    referral = ref_result.scalar_one()
    assert referral.join_bonus_granted is True

    sub_result = await session.execute(
        select(Subscription).where(Subscription.user_id == 100)
    )
    sub = sub_result.scalar_one()
    assert sub.is_trial is False
    now = datetime.now(timezone.utc)
    assert now + timedelta(days=2, hours=23) < sub.expires_at < now + timedelta(days=3, minutes=5)

    # Уведомление реферу — одно, с текстом про бонус (+3 дня).
    message.bot.send_message.assert_called_once()
    call_args = message.bot.send_message.call_args
    sent_text = call_args.args[1] if len(call_args.args) > 1 else call_args.kwargs.get("text", "")
    assert "+3" in sent_text or "3 дня" in sent_text


async def test_t20_join_bonus_limit_stops_bonus_and_notifies_once(session):
    """T20. После MAX join-бонусов: 21-й клик — без бонуса, уведомление о лимите ровно раз."""
    await make_user(session, user_id=100, trial_used=True)

    # Создаём 20 "зачтённых" рефералов вручную.
    for i in range(MAX_JOIN_BONUS_REFERRALS):
        uid = 1000 + i
        await make_user(session, user_id=uid, trial_used=True)
        await make_referral(session, 100, uid, bonus_granted=False)
    # Выставляем join_bonus_granted=True через UPDATE
    for i in range(MAX_JOIN_BONUS_REFERRALS):
        uid = 1000 + i
        r_res = await session.execute(
            select(Referral).where(Referral.referred_id == uid)
        )
        r = r_res.scalar_one()
        r.join_bonus_granted = True
    await session.flush()

    # Зафиксируем текущую подписку реферера (если есть) — её expires_at не должен
    # двигаться на 21-м клике. relay_unlocked=True — иначе _maybe_unlock_relay_gate
    # на 21 реферале шлёт второе уведомление и ломает assert_called_once.
    await make_subscription(
        session, 100,
        expires_at=datetime.now(timezone.utc) + timedelta(days=10),
        is_trial=False,
        relay_unlocked=True,
    )
    sub_res = await session.execute(
        select(Subscription).where(Subscription.user_id == 100)
    )
    frozen_expires = sub_res.scalar_one().expires_at

    # 21-й реферал.
    new_21 = await make_user(session, user_id=2001, trial_used=False)
    message21 = _build_message("/start ref_100")
    await cmd_start(message21, session, new_21)

    # Бонус не начислен — подписка не сдвинулась.
    sub_res = await session.execute(
        select(Subscription).where(Subscription.user_id == 100)
    )
    assert sub_res.scalar_one().expires_at == frozen_expires

    ref21_res = await session.execute(
        select(Referral).where(Referral.referred_id == 2001)
    )
    assert ref21_res.scalar_one().join_bonus_granted is False

    # Реферер уведомлён — один раз.
    message21.bot.send_message.assert_called_once()
    user_res = await session.execute(select(User).where(User.id == 100))
    assert user_res.scalar_one().referral_limit_notified is True

    # 22-й реферал — уведомление уже не шлётся.
    new_22 = await make_user(session, user_id=2002, trial_used=False)
    message22 = _build_message("/start ref_100")
    await cmd_start(message22, session, new_22)
    message22.bot.send_message.assert_not_called()
