#!/bin/bash
# Деплой-скрипт. Запускается на prod-сервере (Hetzner).
#
# Шаги:
#   1. git pull — забирает последний код
#   2. docker compose build — собирает образы
#   3. docker compose up -d — перезапускает сервисы
#   4. docker image prune — чистит старые слои
#   5. показывает статус и последние логи
#
# Защита: отказывается запускаться локально — требует prod-маркер.
set -euo pipefail

# Гард: prod-сервер должен иметь /etc/proxy-bot-prod (создаётся при первичной настройке).
# Защищает от случайного запуска ./scripts/deploy.sh с ноута разработчика.
if [ ! -f /etc/proxy-bot-prod ]; then
    echo "ОШИБКА: не вижу /etc/proxy-bot-prod — этот скрипт только для prod-сервера."
    echo "Если это prod: sudo touch /etc/proxy-bot-prod"
    exit 1
fi

cd "$(dirname "$0")/.."

COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.prod.yml)

echo "[deploy] git pull..."
git pull --ff-only origin main

echo "[deploy] build образов..."
"${COMPOSE[@]}" build --pull

echo "[deploy] up -d..."
"${COMPOSE[@]}" up -d --remove-orphans

echo "[deploy] Чистка неиспользуемых образов..."
docker image prune -f

echo "[deploy] Статус:"
"${COMPOSE[@]}" ps

echo "[deploy] Последние логи бота:"
"${COMPOSE[@]}" logs --tail=30 bot || true

echo "[deploy] Готово."
