#!/bin/bash
# Устанавливает cron-джобу для ежедневных бэкапов.
# Запускать от root или того юзера, под которым крутится docker compose.
#
# Использование:
#   sudo ./scripts/install-cron.sh
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
CRON_FILE="/etc/cron.d/proxy-bot-backup"
SCRIPT="$PROJECT_DIR/scripts/backup.sh"

if [ ! -x "$SCRIPT" ]; then
    echo "ОШИБКА: $SCRIPT не исполняемый. chmod +x ему."
    exit 1
fi

# Пути в кавычках — защита от пробелов в $PROJECT_DIR.
cat > "$CRON_FILE" <<EOF
# Ежедневный бэкап БД в 04:00 UTC
SHELL=/bin/bash
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

0 4 * * * root cd "$PROJECT_DIR" && "$SCRIPT" >> /var/log/proxy-bot-backup.log 2>&1
EOF

chmod 644 "$CRON_FILE"
echo "Cron установлен: $CRON_FILE"
echo "Логи: /var/log/proxy-bot-backup.log"
