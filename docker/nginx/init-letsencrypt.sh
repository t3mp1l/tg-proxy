#!/bin/sh
# Первичная выдача TLS-сертификата Let's Encrypt.
# Запускается ОДИН раз при первом деплое. Последующие обновления — автоматом в certbot-контейнере.
#
# Использование:
#   WEBHOOK_DOMAIN=bot.example.com LETSENCRYPT_EMAIL=you@example.com ./docker/nginx/init-letsencrypt.sh
set -eu

: "${WEBHOOK_DOMAIN:?Переменная WEBHOOK_DOMAIN не задана}"
: "${LETSENCRYPT_EMAIL:?Переменная LETSENCRYPT_EMAIL не задана}"

COMPOSE="docker compose -f docker-compose.yml -f docker-compose.prod.yml"

echo "[init-le] Выдача сертификата для $WEBHOOK_DOMAIN"

# Шаг 1. Поднимаем только nginx (без сертификата он упадёт на HTTPS-сервере —
# поэтому нужно сначала получить временный self-signed, либо запустить certbot в standalone).
# Используем standalone — проще, но требует чтобы :80 был свободен (остановим nginx если запущен).
echo "[init-le] Останавливаю nginx если запущен..."
$COMPOSE stop nginx 2>/dev/null || true

echo "[init-le] Запрашиваю сертификат через certbot standalone..."
docker run --rm \
    -p 80:80 \
    -v proxy_letsencrypt:/etc/letsencrypt \
    -v proxy_certbot_www:/var/www/certbot \
    certbot/certbot:latest certonly \
        --standalone \
        --non-interactive \
        --agree-tos \
        --email "$LETSENCRYPT_EMAIL" \
        -d "$WEBHOOK_DOMAIN"

echo "[init-le] Сертификат выдан. Поднимаю весь стек..."
$COMPOSE up -d

echo "[init-le] Готово. Webhook URL: https://$WEBHOOK_DOMAIN:8443/"
