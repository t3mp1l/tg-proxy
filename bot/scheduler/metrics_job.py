"""Джоба ежедневного сбора метрик.

Запускается в 00:05 UTC и считает snapshot за предыдущие сутки.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.services.metrics_service import collect_daily

logger = logging.getLogger(__name__)


async def collect_metrics_daily(session_factory: async_sessionmaker) -> None:
    """Собрать метрики за вчерашний день (UTC) и записать в metrics_daily."""
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date()
    try:
        async with session_factory() as session:
            await collect_daily(session, yesterday)
            await session.commit()
        logger.info("Daily metrics job finished for %s", yesterday)
    except Exception:
        logger.exception("Daily metrics job failed for %s", yesterday)
