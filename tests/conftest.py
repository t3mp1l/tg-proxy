"""Общая конфигурация и фикстуры для тестов."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Env vars — ДО любых импортов из bot/db (bot.config.Settings читает их на импорте).
os.environ.setdefault("BOT_TOKEN", "000000:TEST_TOKEN")
os.environ.setdefault("POSTGRES_PASSWORD", "test_password_placeholder")
os.environ.setdefault("CRYPTOBOT_IS_TESTNET", "true")
os.environ.setdefault("MTG_FAKETLS_DOMAIN", "www.example.com")
os.environ.setdefault("PROXY_DIRECT_HOST", "proxy.test")
os.environ.setdefault("PROXY_RELAY_HOST", "relay.test")
os.environ.setdefault("MTG_CONFIG_PATH", "/tmp/test_mtg.toml")
os.environ.setdefault("DOCKER_HOST", "")
os.environ.setdefault("LAVA_WEBHOOK_SECRET", "test_lava_webhook_secret_key")

# Корень proxy/ добавляем в sys.path, чтобы import bot.*/db.* работали без установки пакета.
PROXY_ROOT = Path(__file__).resolve().parent.parent
if str(PROXY_ROOT) not in sys.path:
    sys.path.insert(0, str(PROXY_ROOT))

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from testcontainers.postgres import PostgresContainer

# Модели — импорт после setdefault.
from db.models.base import Base
from db.models.notification import NotificationSent, NotificationType  # noqa: F401
from db.models.payment import Payment, PaymentProvider, PaymentStatus, Tariff
from db.models.referral import Referral
from db.models.secret import Secret  # noqa: F401
from db.models.subscription import Subscription
from db.models.user import User


# --- Контейнер PG + engine ---


@pytest.fixture(scope="session")
def postgres_container():
    """PostgreSQL контейнер на всю pytest-сессию."""
    pg = PostgresContainer("postgres:16-alpine", driver="asyncpg")
    pg.start()
    try:
        yield pg
    finally:
        pg.stop()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def engine(postgres_container):
    """Async engine + создание схемы через metadata.create_all.

    Для первого прохода используем create_all (быстрее), а не alembic upgrade.
    При желании покрыть миграции — заменить на alembic.command.upgrade.
    """
    url = postgres_container.get_connection_url()
    eng = create_async_engine(url, echo=False, future=True)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def session_factory(engine):
    """async_sessionmaker — один на всю сессию."""
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture(autouse=True, loop_scope="session")
async def _clean_db(engine):
    """TRUNCATE всех таблиц перед каждым тестом.

    Гарантирует полную изоляцию без пересоздания схемы. Порядок не важен
    благодаря CASCADE.
    """
    async with engine.begin() as conn:
        await conn.execute(text(
            "TRUNCATE TABLE notifications_sent, referrals, payments, "
            "secrets, subscriptions, users RESTART IDENTITY CASCADE"
        ))
    yield


@pytest_asyncio.fixture(loop_scope="session")
async def session(session_factory):
    """Свежая async-сессия для тестов, работающих напрямую с сервисами."""
    async with session_factory() as sess:
        yield sess


# --- Моки внешних систем ---


@pytest.fixture(autouse=True)
def mock_mtg(monkeypatch):
    """Глушим реальный SIGHUP и запись в mtg.toml.

    Возвращает dict с моками — тест может assert_called_once / side_effect.
    """
    regen = MagicMock()
    reload = AsyncMock(return_value=True)
    monkeypatch.setattr("bot.services.proxy_service.regenerate_config", regen)
    monkeypatch.setattr("bot.services.proxy_service.reload_mtg", reload)
    return {"regen": regen, "reload": reload}


# --- Фабрики ---


async def make_user(
    session: AsyncSession,
    user_id: int | None = None,
    *,
    trial_used: bool = False,
    referrer_id: int | None = None,
    **kw,
) -> User:
    if user_id is None:
        import random
        user_id = random.randint(10_000_000, 10_000_000_000)
    user = User(
        id=user_id,
        username=f"u{user_id}",
        first_name="Test",
        trial_used=trial_used,
        referrer_id=referrer_id,
        **kw,
    )
    session.add(user)
    await session.flush()
    return user


async def make_subscription(
    session: AsyncSession,
    user_id: int,
    *,
    expires_at: datetime | None = None,
    is_trial: bool = False,
    trial_unlocked: bool = True,
    relay_unlocked: bool = True,
) -> Subscription:
    if expires_at is None:
        expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    sub = Subscription(
        user_id=user_id,
        expires_at=expires_at,
        is_trial=is_trial,
        trial_unlocked=trial_unlocked,
        relay_unlocked=relay_unlocked,
    )
    session.add(sub)
    await session.flush()
    return sub


async def make_payment(
    session: AsyncSession,
    user_id: int,
    *,
    tariff: Tariff = Tariff.MONTH_1,
    provider: PaymentProvider = PaymentProvider.CRYPTOBOT,
    status: PaymentStatus = PaymentStatus.PENDING,
    amount: Decimal = Decimal("149"),
    external_id: str | None = None,
) -> Payment:
    p = Payment(
        user_id=user_id,
        provider=provider,
        tariff=tariff,
        amount=amount,
        currency="RUB",
        external_id=external_id,
        status=status,
    )
    session.add(p)
    await session.flush()
    return p


async def make_referral(
    session: AsyncSession,
    referrer_id: int,
    referred_id: int,
    *,
    bonus_granted: bool = False,
) -> Referral:
    r = Referral(
        referrer_id=referrer_id,
        referred_id=referred_id,
        bonus_granted=bonus_granted,
    )
    session.add(r)
    await session.flush()
    return r
