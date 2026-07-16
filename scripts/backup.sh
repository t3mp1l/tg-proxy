#!/bin/bash
# Бэкап Postgres + ротация (локально 7 дней) + опциональный upload в S3 (30 дней).
# Вызывается из cron ежедневно в 04:00 UTC.
#
# Восстановление (незашифрованный локальный бэкап):
#   gunzip < /var/backups/proxy-bot/db-YYYYMMDD-HHMMSS.sql.gz \
#     | docker compose exec -T postgres psql -U proxy_bot -d proxy_bot
#
# Восстановление из зашифрованного S3-бэкапа:
#   aws s3 cp s3://bucket/proxy-bot/FILE.sql.gz.gpg - \
#     | gpg --decrypt --batch --passphrase-file /root/.backup-passphrase \
#     | gunzip | docker compose exec -T postgres psql -U proxy_bot -d proxy_bot
set -euo pipefail

cd "$(dirname "$0")/.."

BACKUP_DIR="${BACKUP_DIR:-/var/backups/proxy-bot}"
KEEP_DAYS="${KEEP_DAYS:-7}"

mkdir -p "$BACKUP_DIR"

STAMP=$(date -u +%Y%m%d-%H%M%S)
FILE="$BACKUP_DIR/db-$STAMP.sql.gz"

# Читаем креды из .env
set -a
# shellcheck disable=SC1091
. ./.env
set +a

echo "[backup] pg_dump → $FILE"
# pipefail ловит ошибку pg_dump даже если gzip отработал
docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" | gzip > "$FILE"

if [ ! -s "$FILE" ]; then
    echo "[backup] ОШИБКА: бэкап пустой — удаляю $FILE"
    rm -f "$FILE"
    exit 1
fi

SIZE=$(du -h "$FILE" | cut -f1)
echo "[backup] OK: $FILE ($SIZE)"

echo "[backup] Ротация: удаляю локальные бэкапы старше $KEEP_DAYS дней"
find "$BACKUP_DIR" -name "db-*.sql.gz*" -mtime +"$KEEP_DAYS" -print -delete

# --- Опциональный upload в S3 (Yandex Object Storage) ---
# Шифруем перед отправкой: S3 хранит только encrypted blob.
# Требуется: /root/.backup-passphrase (chmod 600) — читается gpg.
if [ -n "${S3_BUCKET:-}" ] && [ -n "${S3_ENDPOINT:-}" ]; then
    if ! command -v aws >/dev/null 2>&1; then
        echo "[backup] S3_BUCKET задан, но awscli не установлен — пропускаю upload."
        echo "         Установить: sudo apt install awscli"
        exit 0
    fi
    if ! command -v gpg >/dev/null 2>&1; then
        echo "[backup] S3_BUCKET задан, но gpg не установлен — пропускаю upload."
        echo "         Установить: sudo apt install gnupg"
        exit 0
    fi
    PASSPHRASE_FILE="${BACKUP_PASSPHRASE_FILE:-/root/.backup-passphrase}"
    if [ ! -r "$PASSPHRASE_FILE" ]; then
        echo "[backup] ОШИБКА: нет passphrase-файла $PASSPHRASE_FILE."
        echo "         Создать: head -c 48 /dev/urandom | base64 > $PASSPHRASE_FILE && chmod 600 $PASSPHRASE_FILE"
        echo "         СОХРАНИ этот файл ОТДЕЛЬНО от S3 — иначе бэкап бесполезен."
        exit 1
    fi

    ENC_FILE="$FILE.gpg"
    echo "[backup] Шифрую → $ENC_FILE"
    gpg --batch --yes --symmetric --cipher-algo AES256 \
        --passphrase-file "$PASSPHRASE_FILE" \
        --output "$ENC_FILE" "$FILE"

    echo "[backup] Upload → s3://$S3_BUCKET/proxy-bot/$(basename "$ENC_FILE")"
    AWS_ACCESS_KEY_ID="${S3_ACCESS_KEY:-}" \
    AWS_SECRET_ACCESS_KEY="${S3_SECRET_KEY:-}" \
    aws --endpoint-url "$S3_ENDPOINT" s3 cp \
        "$ENC_FILE" "s3://$S3_BUCKET/proxy-bot/$(basename "$ENC_FILE")" \
        --only-show-errors
    echo "[backup] S3 upload OK"

    # Зашифрованный файл в локальном хранилище не нужен
    rm -f "$ENC_FILE"
fi

echo "[backup] Готово."
