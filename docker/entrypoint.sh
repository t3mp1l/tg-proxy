#!/bin/sh
# Точка входа бота: ждём Postgres → миграции → запуск.
set -eu

PG_HOST="${POSTGRES_HOST:-postgres}"
PG_PORT="${POSTGRES_PORT:-5432}"
PG_USER="${POSTGRES_USER:-proxy_bot}"

echo "[entrypoint] Ожидаю Postgres ${PG_HOST}:${PG_PORT}..."
# pg_isready возвращает 0 когда БД принимает соединения
i=0
until pg_isready -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -q; do
    i=$((i + 1))
    if [ "$i" -ge 60 ]; then
        echo "[entrypoint] Postgres не ответил за 60s — выход"
        exit 1
    fi
    sleep 1
done
echo "[entrypoint] Postgres готов."

echo "[entrypoint] Применяю миграции..."
python3 -m alembic upgrade head

echo "[entrypoint] Запускаю бота..."
exec python3 -m bot.main
