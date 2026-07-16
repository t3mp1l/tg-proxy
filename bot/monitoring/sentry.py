"""Инициализация Sentry.

Если SENTRY_DSN не задан — Sentry молча не включается (в dev обычно так и есть).
"""

from __future__ import annotations

import logging

import sentry_sdk
from sentry_sdk.integrations.aiohttp import AioHttpIntegration
from sentry_sdk.integrations.asyncio import AsyncioIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

from bot.config import settings

logger = logging.getLogger(__name__)


def init_sentry() -> bool:
    """Включить Sentry если задан SENTRY_DSN. Возвращает True если включён."""
    if not settings.sentry_dsn:
        logger.info("Sentry отключён (SENTRY_DSN пустой)")
        return False

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        # В dev ловим всё, в prod — 10% транзакций (экономим квоту)
        traces_sample_rate=1.0 if settings.environment == "dev" else 0.1,
        # Профилирование выключаем — жрёт CPU
        profiles_sample_rate=0.0,
        # INFO и выше попадают как breadcrumbs, ERROR и выше — как события
        integrations=[
            AioHttpIntegration(),
            AsyncioIntegration(),
            SqlalchemyIntegration(),
            LoggingIntegration(
                level=logging.INFO,
                event_level=logging.ERROR,
            ),
        ],
        # Не отправляем PII (тело сообщений юзеров и т.д.)
        send_default_pii=False,
        # Контекстная инфа
        release=f"proxy-bot@{settings.environment}",
    )
    logger.info("Sentry инициализирован (env=%s)", settings.environment)
    return True
