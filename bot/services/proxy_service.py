"""
Compatibility layer for old imports during migration from mtg to Marzban VPN.
"""

from __future__ import annotations

from datetime import datetime, timezone

from aiogram import Bot
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.vpn_service import disable_vpn_access, ensure_vpn_access, get_subscription_url
from db.models.subscription import Subscription

_PENDING_SYNC_ATTR = "_mtg_pending_sync"


async def grant_access(session: AsyncSession, user_id: int):
    return await ensure_vpn_access(session, user_id)


async def revoke_access(session: AsyncSession, user_id: int) -> bool:
    await disable_vpn_access(user_id)
    return True


async def restore_access(session: AsyncSession, user_id: int):
    return await ensure_vpn_access(session, user_id)


async def get_user_links(
    session: AsyncSession, user_id: int,
) -> tuple[str, str | None] | None:
    subscription_url = await get_subscription_url(session, user_id)
    if subscription_url is None:
        return None
    return subscription_url, None


async def sync_after_commit(session: AsyncSession, bot: Bot | None = None) -> None:
    setattr(session, _PENDING_SYNC_ATTR, False)
    return None


async def force_sync(session: AsyncSession) -> int:
    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(Subscription.user_id).where(Subscription.expires_at > now)
    )
    user_ids = list(result.scalars().all())
    for user_id in user_ids:
        await ensure_vpn_access(session, user_id)
    return len(user_ids)
