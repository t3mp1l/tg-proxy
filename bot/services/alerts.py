"""TG-алерты о runtime-ошибках.

Один exception → одно сообщение в приватный админский чат.
Повторы той же ошибки — edit существующего сообщения со счётчиком.

Включается установкой `ALERT_CHAT_ID` в .env (chat_id приватной группы
с ботом-участником). При `ALERT_CHAT_ID=0` модуль — no-op.

In-memory state: при рестарте бота счётчики сбрасываются — первый повтор
после рестарта пойдёт новым сообщением. Это осознанный компромисс простоты.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from bot.config import settings

logger = logging.getLogger(__name__)

# Таймзона для отображения времени в сообщениях. По решению пользователя — MSK.
MSK = timezone(timedelta(hours=3))

# Не редактируем одно и то же сообщение чаще чем раз в 30 секунд,
# чтобы не биться об rate-limit Telegram API.
_MIN_EDIT_INTERVAL_SECONDS = 30


_state: dict[str, dict] = {}
_lock = asyncio.Lock()


def _make_key(category: str, title: str, details: str) -> str:
    """Ключ дедупликации — hash(category | title | details[:200]).

    details[:200] — чтобы длинные payload не раздували ключ и оставались
    идентичными при повторах. Разные payment_id и т.п. → разные ключи
    (по решению пользователя).
    """
    raw = f"{category}|{title}|{details[:200]}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _format(category: str, title: str, details: str, entry: dict) -> str:
    """Собрать HTML-сообщение для TG."""
    count = entry["count"]
    first = entry["first_at"].astimezone(MSK).strftime("%H:%M")
    last = entry["last_at"].astimezone(MSK).strftime("%H:%M")

    lines = [f"❌ <b>[{category}]</b> {title}"]
    if details:
        lines.append("")
        lines.append(f"<code>{_escape_html(details)}</code>")
    lines.append("")
    lines.append(f"Счётчик: <b>{count}</b>")
    lines.append(f"Первый: {first} MSK · Последний: {last} MSK")
    return "\n".join(lines)


def _escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


async def alert(
    bot: Bot,
    category: str,
    title: str,
    details: str = "",
) -> None:
    """Отправить или обновить сообщение об ошибке в ALERT_CHAT_ID.

    Категория — одна из PAYMENT / WEBHOOK / PROXY / SCHEDULER / GENERAL.
    Title — короткий человекочитаемый заголовок.
    Details — контекст для ручного разбора (payment_id, user_id, exception repr).

    Никогда не пробрасывает исключения наверх — если TG API упал,
    ошибка логируется, но вызывающий код продолжает работать.
    """
    if not settings.alert_chat_id:
        return

    key = _make_key(category, title, details)
    now = datetime.now(timezone.utc)

    async with _lock:
        entry = _state.get(key)

        if entry is None:
            entry = {
                "count": 1,
                "first_at": now,
                "last_at": now,
                "last_edit_at": now,
                "message_id": None,
            }
            _state[key] = entry
            text = _format(category, title, details, entry)
            try:
                msg = await bot.send_message(
                    settings.alert_chat_id, text, parse_mode="HTML",
                )
                entry["message_id"] = msg.message_id
            except TelegramAPIError as e:
                logger.warning("Alert send failed (first): %s", e)
            return

        entry["count"] += 1
        entry["last_at"] = now

        # Троттлинг edit — не дёргаем API чаще раза в 30 сек.
        if (now - entry["last_edit_at"]).total_seconds() < _MIN_EDIT_INTERVAL_SECONDS:
            return
        entry["last_edit_at"] = now

        text = _format(category, title, details, entry)

        if entry["message_id"] is not None:
            try:
                await bot.edit_message_text(
                    text,
                    chat_id=settings.alert_chat_id,
                    message_id=entry["message_id"],
                    parse_mode="HTML",
                )
                return
            except TelegramAPIError as e:
                # Сообщение удалено / старше 48 часов / не найдено → шлём новое.
                logger.info("Alert edit failed, will send new: %s", e)

        # Fallback — шлём новое сообщение, обновляем message_id.
        try:
            msg = await bot.send_message(
                settings.alert_chat_id, text, parse_mode="HTML",
            )
            entry["message_id"] = msg.message_id
        except TelegramAPIError as e:
            logger.warning("Alert send failed (fallback): %s", e)


def _reset_state_for_tests() -> None:
    """Сбросить in-memory state. Используется в тестах."""
    _state.clear()
