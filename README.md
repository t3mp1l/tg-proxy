# Droog Proxy

Telegram-бот с платной подпиской на доступ к MTProto/VPN-прокси. Рассчитан на тех, кому нужен стабильный Telegram там, где мешают блокировки и DPI.

## Возможности

- Подписка на 1/3/12 месяцев, с пробным периодом и рефералкой
- Оплата через CryptoBot, Telegram Stars и Lava.ru (карты + СБП)
- Автоуведомления об истечении подписки
- MTProto-прокси на `mtg-multi` с маскировкой под Fake TLS
- Две схемы выдачи ссылок: прямая (для чёрных списков) и relay через отдельный сервер (для белых списков по IP)
- Rolling restart контейнеров прокси, не рвущий активные соединения
- Логи через `structlog`, ошибки в Sentry
- Ежедневные бэкапы PostgreSQL — локально и, по желанию, в S3-совместимое хранилище

## Стек

Бот на `aiogram 3` (Python 3.12), данные в PostgreSQL 16 через async SQLAlchemy 2.0 с миграциями Alembic. Фоновые задачи (уведомления, отзыв доступа) крутит APScheduler. Платежи — `aiocryptopay` и Lava.ru API. Сам прокси — `mtg-multi` (Go) с поддержкой множества секретов. Деплой: Docker + docker-compose, nginx, Let's Encrypt.

## Статус

Сейчас переезжаю с self-hosted `mtg-multi` на VPN-бэкенд через Marzban (VLESS / Hysteria2 / Shadowsocks-2022). Детали — в [docs/MARZBAN_MIGRATION.md](docs/MARZBAN_MIGRATION.md).

## Деплой

Пошагово расписано в [docs/DEPLOY.md](docs/DEPLOY.md).

## Локальный запуск

```bash
python -m uv venv .venv
source .venv/Scripts/activate   # Windows (Git Bash)
uv pip install -e ".[dev]"

cp .env.example .env

docker compose up -d postgres   # нужен Docker
python -m alembic upgrade head
python -m bot.main
```

## Лицензия

MIT
