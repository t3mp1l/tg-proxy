"""T1–T6: unit-тесты bot.services.proxy_service."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from bot.services.proxy_service import (
    _PENDING_SYNC_ATTR,
    force_sync,
    grant_access,
    restore_access,
    revoke_access,
    sync_after_commit,
)
from db.models.secret import Secret
from tests.conftest import make_user


async def test_t1_grant_access_idempotent(session):
    """T1. grant_access возвращает тот же secret при повторном вызове."""
    await make_user(session, user_id=1)

    first = await grant_access(session, 1)
    second = await grant_access(session, 1)

    assert first.id == second.id
    assert first.secret == second.secret
    assert getattr(session, _PENDING_SYNC_ATTR, False) is True


async def test_t2_revoke_access_flags_and_timestamps(session):
    """T2. revoke_access ставит is_active=False, revoked_at=now, флаг sync."""
    await make_user(session, user_id=1)
    await grant_access(session, 1)
    setattr(session, _PENDING_SYNC_ATTR, False)  # сброс флага после grant

    ok = await revoke_access(session, 1)
    assert ok is True

    result = await session.execute(select(Secret).where(Secret.user_id == 1))
    secret = result.scalar_one()
    assert secret.is_active is False
    assert secret.revoked_at is not None
    assert getattr(session, _PENDING_SYNC_ATTR, False) is True


async def test_t3_restore_access_reactivates_revoked(session):
    """T3. restore_access возвращает доступ: is_active→True, revoked_at→None."""
    await make_user(session, user_id=1)
    await grant_access(session, 1)
    await revoke_access(session, 1)
    setattr(session, _PENDING_SYNC_ATTR, False)

    restored = await restore_access(session, 1)
    assert restored is not None
    assert restored.is_active is True
    assert restored.revoked_at is None
    assert getattr(session, _PENDING_SYNC_ATTR, False) is True


async def test_t4_sync_after_commit_noop_without_flag(session, mock_mtg):
    """T4. sync_after_commit без флага — не зовёт regenerate_config/reload_mtg."""
    await sync_after_commit(session)
    mock_mtg["regen"].assert_not_called()
    mock_mtg["reload"].assert_not_called()


async def test_t5_sync_after_commit_with_flag_calls_once(session, mock_mtg):
    """T5. sync_after_commit с флагом вызывает SIGHUP ровно раз, снимает флаг."""
    await make_user(session, user_id=1)
    # 3 grant_access → флаг всё ещё один; reload должен быть 1 раз.
    await grant_access(session, 1)
    await grant_access(session, 1)
    await grant_access(session, 1)

    mock_mtg["regen"].reset_mock()
    mock_mtg["reload"].reset_mock()

    await sync_after_commit(session)
    mock_mtg["regen"].assert_called_once()
    mock_mtg["reload"].assert_called_once()

    # Флаг снят — повторный вызов no-op.
    await sync_after_commit(session)
    mock_mtg["regen"].assert_called_once()
    mock_mtg["reload"].assert_called_once()


async def test_t6_force_sync_propagates_errors(session, mock_mtg):
    """T6. force_sync пробрасывает ошибки (в отличие от sync_after_commit)."""
    mock_mtg["regen"].side_effect = RuntimeError("mtg config write failed")
    with pytest.raises(RuntimeError, match="mtg config write failed"):
        await force_sync(session)
