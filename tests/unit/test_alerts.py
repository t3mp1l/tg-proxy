"""T22–T26: unit-тесты bot.services.alerts."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from bot.services import alerts


@pytest.fixture(autouse=True)
def _reset_alerts_state():
    """Сбросить in-memory state перед/после каждого теста."""
    alerts._reset_state_for_tests()
    yield
    alerts._reset_state_for_tests()


@pytest.fixture
def alerts_chat_id(monkeypatch):
    """Включить ALERT_CHAT_ID для теста."""
    monkeypatch.setattr("bot.services.alerts.settings.alert_chat_id", -1001234567890)
    return -1001234567890


@pytest.fixture
def disabled_alerts(monkeypatch):
    """ALERT_CHAT_ID=0 — no-op режим."""
    monkeypatch.setattr("bot.services.alerts.settings.alert_chat_id", 0)


def _make_bot() -> MagicMock:
    bot = MagicMock(spec=Bot)
    sent_msg = MagicMock()
    sent_msg.message_id = 42
    bot.send_message = AsyncMock(return_value=sent_msg)
    bot.edit_message_text = AsyncMock()
    return bot


async def test_t22_first_error_sends_message(alerts_chat_id):
    """T22. Первая ошибка ключа → bot.send_message вызван один раз."""
    bot = _make_bot()

    await alerts.alert(bot, "PAYMENT", "Stars confirm failed", "payment_id=1")

    bot.send_message.assert_called_once()
    bot.edit_message_text.assert_not_called()

    call = bot.send_message.call_args
    sent_text = call.args[1] if len(call.args) > 1 else call.kwargs.get("text", "")
    assert "[PAYMENT]" in sent_text
    assert "Stars confirm failed" in sent_text
    assert "Счётчик: <b>1</b>" in sent_text


async def test_t23_repeat_edits_with_incremented_counter(alerts_chat_id, monkeypatch):
    """T23. Повтор того же ключа → edit_message_text со счётчиком ≥ 2."""
    # Сносим throttle чтобы edit сработал без 30-секундной паузы.
    monkeypatch.setattr("bot.services.alerts._MIN_EDIT_INTERVAL_SECONDS", 0)
    bot = _make_bot()

    await alerts.alert(bot, "PAYMENT", "Stars confirm failed", "payment_id=1")
    await alerts.alert(bot, "PAYMENT", "Stars confirm failed", "payment_id=1")

    assert bot.send_message.call_count == 1
    bot.edit_message_text.assert_called_once()

    call = bot.edit_message_text.call_args
    text = call.args[0] if call.args else call.kwargs.get("text", "")
    assert "Счётчик: <b>2</b>" in text
    assert call.kwargs["message_id"] == 42


async def test_t24_different_categories_are_separate_groups(alerts_chat_id):
    """T24. Разные категории → разные ключи → два отдельных send_message."""
    bot = _make_bot()

    await alerts.alert(bot, "PAYMENT", "A", "ctx")
    await alerts.alert(bot, "WEBHOOK", "A", "ctx")

    assert bot.send_message.call_count == 2
    bot.edit_message_text.assert_not_called()


async def test_t25_edit_failure_falls_back_to_new_send(alerts_chat_id, monkeypatch):
    """T25. edit → TelegramAPIError → fallback на новый send_message."""
    monkeypatch.setattr("bot.services.alerts._MIN_EDIT_INTERVAL_SECONDS", 0)
    bot = _make_bot()
    bot.edit_message_text.side_effect = TelegramAPIError(
        method=MagicMock(), message="message to edit not found",
    )
    # Второй send вернёт другой message_id — проверим что state обновился.
    second_msg = MagicMock()
    second_msg.message_id = 99
    bot.send_message.side_effect = [
        # Первый send — вернёт 42
        bot.send_message.return_value,
        # Fallback после упавшего edit — вернёт 99
        second_msg,
    ]

    await alerts.alert(bot, "PROXY", "X", "ctx")
    await alerts.alert(bot, "PROXY", "X", "ctx")

    assert bot.send_message.call_count == 2
    bot.edit_message_text.assert_called_once()


async def test_t26_disabled_when_chat_id_zero(disabled_alerts):
    """T26. ALERT_CHAT_ID=0 — никакие TG-вызовы не делаются."""
    bot = _make_bot()

    await alerts.alert(bot, "PAYMENT", "X", "ctx")
    await alerts.alert(bot, "PAYMENT", "X", "ctx")

    bot.send_message.assert_not_called()
    bot.edit_message_text.assert_not_called()
