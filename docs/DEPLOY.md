# Деплой на прод

Пошаговая инструкция развёртывания MTProto-proxy бота на новом сервере.

---

## Требования

- **VPS:** Hetzner CX22 (2 vCPU, 4GB RAM) или аналог — достаточно для ~1000 активных юзеров
- **ОС:** Ubuntu 22.04 LTS (или Debian 12)
- **Домен:** `bot.example.com` с A-записью на IP сервера (нужен для Let's Encrypt)
- **Порты открыты в firewall:** `80` (ACME), `443` (mtg), `8443` (webhook)

---

## Первый деплой

### 1. Подготовка сервера

```bash
# Установка Docker
curl -fsSL https://get.docker.com | sh
systemctl enable --now docker

# Git (обычно уже есть)
apt update && apt install -y git

# Создать юзера для деплоя (опционально, но рекомендую)
useradd -m -s /bin/bash -G docker deploy
su - deploy
```

### 2. Клонирование

```bash
cd /opt
git clone git@github.com:<you>/proxy-bot.git proxy-bot
cd proxy-bot
```

### 3. Заполнение .env

```bash
cp .env.example .env
nano .env
```

**Обязательно заполнить:**
- `BOT_TOKEN` — токен от @BotFather
- `ADMIN_IDS` — твой Telegram ID (получить у @userinfobot)
- `POSTGRES_PASSWORD` — сгенерировать: `openssl rand -hex 24`
- `PROXY_DIRECT_HOST` — публичный домен или IP сервера
- `PROXY_RELAY_HOST` — пока = `PROXY_DIRECT_HOST` (этап 11 → relay YC)
- `WEBHOOK_DOMAIN` — домен для webhook (`bot.example.com`)
- `LETSENCRYPT_EMAIL` — email для уведомлений об истечении сертификата
- `CRYPTOBOT_TOKEN`, `LAVA_*` — если используешь

### 4. Первичная выдача TLS-сертификата

```bash
chmod +x docker/nginx/init-letsencrypt.sh
WEBHOOK_DOMAIN=bot.example.com LETSENCRYPT_EMAIL=you@example.com \
    ./docker/nginx/init-letsencrypt.sh
```

Скрипт:
- временно занимает порт 80,
- получает сертификат через certbot standalone,
- поднимает весь стек (bot + postgres + mtg + nginx + certbot auto-renew).

### 5. Проверка

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
```

Все сервисы должны быть `Up`. Бот — с `(healthy)` (через 30s после старта).

```bash
# Логи
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f bot

# Healthcheck
curl -k https://bot.example.com:8443/health
# → {"status": "ok"}
```

### 6. Настройка webhook-ов у провайдеров

- **CryptoBot** (https://t.me/CryptoBot → My Apps): webhook URL = `https://bot.example.com:8443/cryptopay/webhook`
- **Lava.ru** (кабинет → Webhooks): webhook URL = `https://bot.example.com:8443/lava/webhook`

### 7. Cron для бэкапов

```bash
sudo ./scripts/install-cron.sh
```

Бэкапы будут в `/var/backups/proxy-bot/db-*.sql.gz`, ежедневно в 04:00 UTC.

---

## Обновление

```bash
cd /opt/proxy-bot
./scripts/deploy.sh
```

Скрипт: `git pull` → `build` → `up -d` → показывает статус и логи.

Миграции БД применяются **автоматом** в entrypoint-е бота при старте контейнера.

---

## Восстановление из бэкапа

```bash
# Последний бэкап
LATEST=$(ls -t /var/backups/proxy-bot/db-*.sql.gz | head -1)

# Восстановление (DROP + CREATE)
gunzip < "$LATEST" | docker compose exec -T postgres psql -U proxy_bot -d proxy_bot
```

---

## Траблшутинг

### Бот не стартует / healthcheck fails

```bash
docker compose logs bot --tail=100
docker compose exec postgres pg_isready -U proxy_bot
docker compose exec bot curl -v http://localhost:8080/health
```

Частые причины:
- Postgres не поднялся — смотреть `docker compose logs postgres`
- `.env` с ошибкой — сверить с `.env.example`
- Миграция сломана — откатиться: `git checkout <prev-commit> && ./scripts/deploy.sh`

### Certbot не обновляет сертификат

```bash
docker compose logs certbot
docker compose exec certbot certbot certificates
```

Проверить что порт 80 открыт в firewall и что DNS указывает на сервер.

### Mtg не принимает подключения

```bash
docker compose logs mtg1 mtg2
# проверить что mtg.toml сгенерирован
ls -la proxy/mtg.toml
# Rolling restart mtg-контейнеров (применяет новый mtg.toml)
docker compose restart mtg1
docker compose restart mtg2
```

### Много места занято

```bash
docker system prune -a --volumes  # ОСТОРОЖНО: удалит всё кроме запущенных контейнеров
du -sh /var/backups/proxy-bot/    # если бэкапы распухли — уменьшить KEEP_DAYS в .env
```

---

## Архитектура портов

```
Публично:
  :80   → nginx (только ACME challenge + redirect → :8443)
  :443  → mtg (Fake TLS, Telegram-клиенты)
  :8443 → nginx → bot:8080 (webhook CryptoBot/Lava, /health)

Внутри compose-сети:
  postgres:5432 ← bot
  bot:8080 ← nginx
```

---

---

## Relay YC (обход белых списков)

Отдельная VM в Yandex Cloud — TCP-relay на Hetzner. Юзеры получают **две ссылки** (direct + relay), если IP Hetzner заблочен белым списком мобильного оператора — relay через YC работает.

Подробная инструкция: [relay/README.md](../relay/README.md).

**Краткий чеклист:**

```bash
# На локальной машине (нужен yc CLI и SSH-ключ)
SSH_KEY_PATH=~/.ssh/id_ed25519.pub ./relay/scripts/create-vm.sh
HETZNER_HOST=direct.example.com RELAY_IP=<IP_из_предыдущего_шага> \
    ./relay/scripts/provision.sh

# На prod-сервере
echo "PROXY_RELAY_HOST=<IP_YC_VM>" >> .env
./scripts/deploy.sh
```

Стоимость: ~265₽/мес (preemptible).

---

## S3 бэкапы (Yandex Object Storage)

По умолчанию бэкапы хранятся только локально (7 дней). Для offsite-копий настрой S3.

### 1. Создать bucket в YC

Консоль YC → Object Storage → Создать bucket (например, `my-proxy-bot-backups`). Класс: **Cold** (дешевле, подходит для бэкапов ~1₽/GB/мес).

### 2. Создать статический ключ доступа

Консоль YC → Сервисные аккаунты → создать `backup-writer` с ролью `storage.editor` → создать статический ключ → сохранить `Access Key ID` и `Secret`.

### 3. Установить awscli на prod-сервере

```bash
sudo apt install -y awscli
```

### 4. Заполнить .env

```bash
S3_ENDPOINT=https://storage.yandexcloud.net
S3_BUCKET=my-proxy-bot-backups
S3_ACCESS_KEY=YCAJE...
S3_SECRET_KEY=...
```

### 5. Lifecycle policy (ротация в bucket)

Через консоль YC: bucket → «Жизненный цикл» → правило «удалять объекты старше 30 дней». Это чистит S3 автоматически, скрипт только загружает.

### 6. Проверка

```bash
./scripts/backup.sh
# Должно быть в логе: [backup] Upload → s3://... / [backup] S3 upload OK
aws --endpoint-url https://storage.yandexcloud.net s3 ls s3://my-proxy-bot-backups/proxy-bot/
```

### Восстановление из S3

```bash
aws --endpoint-url https://storage.yandexcloud.net s3 cp \
    s3://my-proxy-bot-backups/proxy-bot/db-YYYYMMDD-HHMMSS.sql.gz /tmp/
gunzip < /tmp/db-*.sql.gz | docker compose exec -T postgres psql -U proxy_bot -d proxy_bot
```

---

## Что дальше

- Monitoring (Grafana + node_exporter) — опционально
- CI/CD через GitHub Actions — если несколько разработчиков
