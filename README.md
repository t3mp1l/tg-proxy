# Droog Proxy

Telegram-бот с оплатой подписки для доступа к MTProto/VPN-прокси. Сервис ориентирован на пользователей, которым нужен стабильный доступ к Telegram в условиях блокировок и DPI-фильтрации.

## Возможности

- Подписочная модель (1/3/12 месяцев) с пробным периодом и реферальной программой
- Приём оплаты: CryptoBot, Telegram Stars, Lava.ru (карты + СБП)
- Автоматические уведомления об истечении подписки
- MTProto-прокси на `mtg-multi` с Fake TLS маскировкой под DPI
- Двухрежимная выдача ссылок: прямая (для чёрных списков) + relay через отдельный сервер (для белых списков по IP)
- Rolling restart прокси-контейнеров без разрыва активных пользовательских соединений
- Наблюдаемость: структурированное логирование (`structlog`) + мониторинг ошибок (Sentry)
- Ежедневные бэкапы PostgreSQL (локально, опционально в S3-совместимое хранилище)

## Стек

- **Python 3.12**, `aiogram 3` (асинхронный Telegram-бот)
- **SQLAlchemy 2.0 (async) + Alembic** — БД и миграции
- **PostgreSQL 16**
- **APScheduler** — фоновые задачи (уведомления, отзыв доступа по истечении подписки)
- **aiocryptopay**, **Lava.ru API** — интеграции платежей
- **mtg-multi** (Go) — MTProto-прокси с поддержкой множества секретов
- **Docker + docker-compose**, **nginx**, **Let's Encrypt** — деплой

## Статус проекта

Идёт миграция с self-hosted MTProto-прокси (`mtg-multi`) на VPN-бэкенд через **Marzban** (VLESS / Hysteria2 / Shadowsocks-2022) — подробности в [docs/MARZBAN_MIGRATION.md](docs/MARZBAN_MIGRATION.md).

## Деплой

Пошаговая инструкция — [docs/DEPLOY.md](docs/DEPLOY.md).

## Быстрый старт (локально)

```bash
# Создать venv и установить зависимости
python -m uv venv .venv
source .venv/Scripts/activate  # Windows (Git Bash)
uv pip install -e ".[dev]"

# Заполнить .env
cp .env.example .env

# Поднять PostgreSQL (нужен Docker)
docker compose up -d postgres

# Применить миграции
python -m alembic upgrade head

# Запустить бота
python -m bot.main
```

## Лицензия

MIT
