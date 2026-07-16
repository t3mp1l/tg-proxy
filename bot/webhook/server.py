"""Сборка aiohttp-приложения для webhook-колбэков."""

from __future__ import annotations

import logging

from aiogram import Bot
from aiohttp import web
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.webhook.cryptopay import handle_cryptopay
from bot.webhook.lava import handle_lava

logger = logging.getLogger(__name__)


async def _handle_health(request: web.Request) -> web.Response:
    """Health-check: проверяет БД и отвечает ok/degraded."""
    session_factory: async_sessionmaker = request.app["session_factory"]
    checks: dict[str, str] = {}
    healthy = True

    try:
        async with session_factory() as session:
            await session.execute(text("SELECT 1"))
        checks["db"] = "ok"
    except Exception as e:
        checks["db"] = f"fail: {e.__class__.__name__}"
        healthy = False
        logger.warning("Healthcheck DB failed: %s", e)

    status = 200 if healthy else 503
    return web.json_response(
        {"status": "ok" if healthy else "degraded", "checks": checks},
        status=status,
    )


def create_webhook_app(
    bot: Bot,
    session_factory: async_sessionmaker,
) -> web.Application:
    """Создать aiohttp Application с роутами для webhook-колбэков."""
    app = web.Application()
    app["bot"] = bot
    app["session_factory"] = session_factory

    app.router.add_post("/cryptopay/webhook", handle_cryptopay)
    app.router.add_post("/lava/webhook", handle_lava)
    app.router.add_get("/health", _handle_health)

    return app
