# Marzban Migration Notes

Этот файл фиксирует действия, которые затрагивают прод, БД и существующий сервер Marzban.
Ничего из этого не должно выполняться автоматически без явного подтверждения.

## Что уже предполагается

- VPN уже поднят на сервере `<MARZBAN_SERVER_IP>`
- Marzban уже работает и доступен по `username/password`
- бот должен использовать Marzban как внешний backend, а не поднимать `mtg` локально

## Что нужно будет заполнить в `.env`

- `MARZBAN_BASE_URL`
- `MARZBAN_USERNAME`
- `MARZBAN_PASSWORD`
- `MARZBAN_SUBSCRIPTION_BASE_URL`
- при необходимости `MARZBAN_INBOUND_TAG`

Пример:

```env
MARZBAN_BASE_URL=https://<MARZBAN_SERVER_IP>:2096
MARZBAN_USERNAME=admin
MARZBAN_PASSWORD=...
MARZBAN_SUBSCRIPTION_BASE_URL=https://bot.example.com:8443/sub
MARZBAN_INBOUND_TAG=
```

## Изменения БД, которые ещё нужно согласовать

1. Удаление таблицы `secrets`
2. Удаление импорта `Secret` из `db/models/__init__.py`
3. Обновление Alembic-миграций под VPN-модель

Пока это не сделано, в коде оставлен совместимый слой, чтобы проект можно было переводить постепенно.

## Что нужно будет сделать на проде

1. Обновить `.env` новыми переменными Marzban
2. Убедиться, что bot-сервер видит Marzban API по сети
3. Проверить, что subscription URL действительно открывается снаружи
4. Пересобрать и поднять контейнеры бота
5. Протестировать `/start` на новом пользователе
6. Проверить:
   - trial создаётся в БД
   - пользователь создаётся в Marzban как `tg_<telegram_id>`
   - QR отправляется
   - subscription URL открывается в клиенте
7. Проверить оплату и продление срока в Marzban
8. Проверить автоотключение просроченной подписки

## Что нужно будет удалить после финальной миграции

- legacy MTG-переменные из `.env.example`
- упоминания `mtg`, `mtg.toml`, rolling restart и relay-flow в документации
- старые тесты, которые завязаны на `Secret`
