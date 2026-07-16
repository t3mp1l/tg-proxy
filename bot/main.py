import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiohttp import web

from bot.config import settings
from bot.handlers import admin, menu, payment, profile, start, subscription
from bot.logging_setup import setup_logging
from bot.middlewares.admin_only import AdminOnlyMiddleware
from bot.middlewares.db_session import DbSessionMiddleware
from bot.middlewares.throttle import ThrottleMiddleware
from bot.middlewares.user_register import UserRegisterMiddleware
from bot.monitoring.sentry import init_sentry
from bot.monitoring.uptime_watchdog import run_uptime_watchdog
from bot.scheduler.setup import setup_scheduler
from bot.webhook.server import create_webhook_app
from db.session import async_session

logger = logging.getLogger(__name__)


def setup_middlewares(dp: Dispatcher) -> None:
    # Порядок важен: throttle → db session → user register
    dp.message.middleware(ThrottleMiddleware())
    dp.message.middleware(DbSessionMiddleware())
    dp.message.middleware(UserRegisterMiddleware())

    dp.callback_query.middleware(ThrottleMiddleware())
    dp.callback_query.middleware(DbSessionMiddleware())
    dp.callback_query.middleware(UserRegisterMiddleware())

    # Admin-only гард — только на админский роутер (admin.router)
    admin_only = AdminOnlyMiddleware()
    admin.router.message.middleware(admin_only)
    admin.router.callback_query.middleware(admin_only)


def setup_routers(dp: Dispatcher) -> None:
    # Публичные хендлеры из admin.py (кнопка «Продлить» под уведомлениями)
    dp.include_router(admin.public_router)

    dp.include_router(start.router)
    dp.include_router(profile.router)
    dp.include_router(menu.router)
    dp.include_router(subscription.router)
    dp.include_router(payment.router)
    dp.include_router(admin.router)


async def run_webhook_server(bot: Bot) -> None:
    """Поднять aiohttp-сервер для webhook-колбэков."""
    app = create_webhook_app(bot, async_session)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, settings.webhook_host, settings.webhook_port)
    await site.start()
    logger.info(
        "Webhook server запущен на %s:%d",
        settings.webhook_host, settings.webhook_port,
    )
    # Держим сервер живым, пока не отменят таску
    while True:
        await asyncio.sleep(3600)


async def main() -> None:
    setup_logging()
    init_sentry()

    bot = Bot(token=settings.bot_token)
    dp = Dispatcher(storage=MemoryStorage())

    setup_middlewares(dp)
    setup_routers(dp)

    scheduler = setup_scheduler(bot, async_session)
    scheduler.start()
    logger.info("Scheduler запущен")

    logger.info("Bot starting...")
    watchdog_task: asyncio.Task | None = None
    try:
        watchdog_task = asyncio.create_task(
            run_uptime_watchdog(
                bot=bot,
                admin_ids=settings.admin_id_list,
                health_url=f"http://localhost:{settings.webhook_port}/health",
            )
        )
        await asyncio.gather(
            dp.start_polling(bot),
            run_webhook_server(bot),
        )
    finally:
        if watchdog_task is not None:
            watchdog_task.cancel()
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    asyncio.run(main())
