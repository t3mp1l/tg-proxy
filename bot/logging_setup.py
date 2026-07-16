"""Настройка structlog: JSON в prod, human-readable в dev.

Использование:
    from bot.logging_setup import setup_logging, get_logger
    setup_logging()
    log = get_logger(__name__)
    log.info("bot.started", user_id=123, tariff="month_1")
"""

from __future__ import annotations

import logging
import sys

import structlog

from bot.config import settings


def setup_logging() -> None:
    """Инициализировать structlog и stdlib logging.

    В prod: JSON (один логичный event на строку, легко парсить).
    В dev:  ConsoleRenderer (цветной, human-readable).
    """
    level = getattr(logging, settings.log_level.upper(), logging.INFO)

    # Общие процессоры (до рендера)
    shared_processors: list[structlog.typing.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ]

    if settings.environment == "prod":
        renderer: structlog.typing.Processor = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=False)

    # stdlib-логи (aiogram, apscheduler, sqlalchemy) тоже идут через structlog-форматтер
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # Убавить болтливость внешних библиотек
    logging.getLogger("aiogram.event").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.make_filtering_bound_logger(level),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Получить структурированный логгер."""
    return structlog.get_logger(name)
