"""Инициализация AsyncIOScheduler и регистрация джоб."""

from __future__ import annotations

import logging

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.ext.asyncio import async_sessionmaker

from bot.scheduler.cryptobot_polling import poll_cryptobot
from bot.scheduler.metrics_job import collect_metrics_daily
from bot.scheduler.notifications import notify_expire, notify_pre_expire, revoke_expired

logger = logging.getLogger(__name__)


def setup_scheduler(
    bot: Bot,
    session_factory: async_sessionmaker,
) -> AsyncIOScheduler:
    """Создать scheduler и зарегистрировать все джобы."""
    scheduler = AsyncIOScheduler()

    # Уведомления — каждый час в HH:05
    scheduler.add_job(
        notify_pre_expire,
        trigger=CronTrigger(minute=5),
        kwargs={"bot": bot, "session_factory": session_factory},
        id="notify_pre_expire",
        replace_existing=True,
    )
    scheduler.add_job(
        notify_expire,
        trigger=CronTrigger(minute=10),
        kwargs={"bot": bot, "session_factory": session_factory},
        id="notify_expire",
        replace_existing=True,
    )

    # Revoke истёкших — каждые 15 минут
    scheduler.add_job(
        revoke_expired,
        trigger=IntervalTrigger(minutes=15),
        kwargs={"bot": bot, "session_factory": session_factory},
        id="revoke_expired",
        replace_existing=True,
    )

    # CryptoBot polling — каждую минуту
    scheduler.add_job(
        poll_cryptobot,
        trigger=IntervalTrigger(minutes=1),
        kwargs={"bot": bot, "session_factory": session_factory},
        id="poll_cryptobot",
        replace_existing=True,
    )

    # Ежедневный сбор метрик — 00:05 UTC за вчерашний день
    scheduler.add_job(
        collect_metrics_daily,
        trigger=CronTrigger(hour=0, minute=5),
        kwargs={"session_factory": session_factory},
        id="collect_metrics_daily",
        replace_existing=True,
    )

    logger.info(
        "Scheduler настроен: %d джоб",
        len(scheduler.get_jobs()),
    )
    return scheduler
