"""Business logic for provisioning VPN access through Marzban."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.services.marzban_client import MarzbanUserInfo, marzban_client
from db.models.subscription import Subscription


async def ensure_vpn_access(
    session: AsyncSession,
    user_id: int,
) -> MarzbanUserInfo | None:
    """Create or refresh VPN access for a user with an active subscription."""
    sub = await session.scalar(
        select(Subscription).where(Subscription.user_id == user_id)
    )
    if sub is None or sub.expires_at <= datetime.now(timezone.utc):
        return None
    return await marzban_client.create_user(user_id, sub.expires_at)


async def sync_vpn_expiry(
    session: AsyncSession,
    user_id: int,
) -> MarzbanUserInfo | None:
    """Push current subscription expiry to Marzban for an active user."""
    sub = await session.scalar(
        select(Subscription).where(Subscription.user_id == user_id)
    )
    if sub is None or sub.expires_at <= datetime.now(timezone.utc):
        return None

    await marzban_client.update_user_expiry(user_id, sub.expires_at)
    return MarzbanUserInfo(
        username=marzban_client.build_username(user_id),
        subscription_url=await marzban_client.get_subscription_url(user_id),
        raw={},
    )


async def disable_vpn_access(user_id: int) -> None:
    """Disable user in Marzban."""
    await marzban_client.disable_user(user_id)


async def get_subscription_url(
    session: AsyncSession,
    user_id: int,
) -> str | None:
    """Return subscription URL for a user with an active subscription."""
    sub = await session.scalar(
        select(Subscription).where(Subscription.user_id == user_id)
    )
    if sub is None or sub.expires_at <= datetime.now(timezone.utc):
        return None
    return await marzban_client.get_subscription_url(user_id)
