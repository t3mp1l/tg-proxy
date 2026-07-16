"""Uptime-watchdog: самопроверка /health каждые 5 минут.

Ходит на http://localhost:8080/health. Если 3 раза подряд fail —
шлёт алерт админам в Telegram (один раз, пока не восстановится).
"""

from __future__ import annotations

import asyncio
import logging

import aiohttp
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

logger = logging.getLogger(__name__)

CHECK_INTERVAL_SEC = 300
FAIL_THRESHOLD = 3
TIMEOUT_SEC = 10


async def _check_once(url: str) -> bool:
    timeout = aiohttp.ClientTimeout(total=TIMEOUT_SEC)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as resp:
                return resp.status == 200
    except Exception as e:
        logger.debug("Watchdog check failed: %s", e)
        return False


async def _notify_admins(bot: Bot, admin_ids: list[int], text: str) -> None:
    for admin_id in admin_ids:
        try:
            await bot.send_message(admin_id, text)
        except TelegramAPIError as e:
            logger.warning("Не удалось отправить алерт админу %d: %s", admin_id, e)


async def run_uptime_watchdog(
    bot: Bot,
    admin_ids: list[int],
    health_url: str = "http://localhost:8080/health",
) -> None:
    """Бесконечный цикл самопроверки. Запускать как asyncio.Task."""
    consecutive_fails = 0
    alerted = False

    logger.info("Uptime watchdog started: url=%s interval=%ds", health_url, CHECK_INTERVAL_SEC)

    while True:
        ok = await _check_once(health_url)

        if ok:
            if alerted:
                await _notify_admins(
                    bot, admin_ids,
                    "✅ Watchdog: /health снова отвечает OK.",
                )
                alerted = False
            consecutive_fails = 0
        else:
            consecutive_fails += 1
            logger.warning(
                "Watchdog: fail #%d/%d (%s)",
                consecutive_fails, FAIL_THRESHOLD, health_url,
            )
            if consecutive_fails >= FAIL_THRESHOLD and not alerted:
                await _notify_admins(
                    bot, admin_ids,
                    f"⚠️ Watchdog: /health не отвечает {consecutive_fails} раз подряд.\n"
                    f"URL: {health_url}",
                )
                alerted = True

        await asyncio.sleep(CHECK_INTERVAL_SEC)
