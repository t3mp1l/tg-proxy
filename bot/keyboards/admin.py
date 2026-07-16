"""Inline-клавиатуры админ-панели."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def admin_main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="📊 Статистика", callback_data="admin:stats"),
                InlineKeyboardButton(text="👤 Поиск юзера", callback_data="admin:search"),
            ],
            [
                InlineKeyboardButton(text="🎫 Выдать доступ", callback_data="admin:grant"),
                InlineKeyboardButton(text="🚫 Бан/Разбан", callback_data="admin:ban"),
            ],
            [
                InlineKeyboardButton(text="📢 Рассылка", callback_data="admin:broadcast"),
                InlineKeyboardButton(text="💰 Платежи", callback_data="admin:payments"),
            ],
            [
                InlineKeyboardButton(text="📈 Метрики (7 дней)", callback_data="admin:metrics"),
                InlineKeyboardButton(text="🔁 Пересинхрон mtg.toml", callback_data="admin:resync"),
            ],
        ]
    )


def admin_back() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="« В меню", callback_data="admin:menu")],
        ]
    )


def admin_cancel() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отмена", callback_data="admin:menu")],
        ]
    )


def confirm_yes_no(yes_cb: str, no_cb: str = "admin:menu") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Да", callback_data=yes_cb),
                InlineKeyboardButton(text="❌ Нет", callback_data=no_cb),
            ],
        ]
    )


def grant_days_choice() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="7", callback_data="admin:grant_days:7"),
                InlineKeyboardButton(text="30", callback_data="admin:grant_days:30"),
                InlineKeyboardButton(text="90", callback_data="admin:grant_days:90"),
                InlineKeyboardButton(text="365", callback_data="admin:grant_days:365"),
            ],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="admin:menu")],
        ]
    )


def user_card_actions(user_id: int, is_banned: bool) -> InlineKeyboardMarkup:
    ban_text = "✅ Разбанить" if is_banned else "🚫 Забанить"
    ban_cb = f"admin:user_unban:{user_id}" if is_banned else f"admin:user_ban:{user_id}"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🎫 Выдать дни", callback_data=f"admin:user_grant:{user_id}"),
                InlineKeyboardButton(text=ban_text, callback_data=ban_cb),
            ],
            [InlineKeyboardButton(text="💰 Платежи юзера", callback_data=f"admin:user_payments:{user_id}")],
            [InlineKeyboardButton(text="« В меню", callback_data="admin:menu")],
        ]
    )


def broadcast_target_choice() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="👥 Всем", callback_data="admin:bcast_target:all")],
            [InlineKeyboardButton(text="✅ Активная подписка", callback_data="admin:bcast_target:active")],
            [InlineKeyboardButton(text="❌ Истёкшая подписка", callback_data="admin:bcast_target:expired")],
            [InlineKeyboardButton(text="« Отмена", callback_data="admin:menu")],
        ]
    )


def ban_choice(user_id: int, is_banned: bool) -> InlineKeyboardMarkup:
    if is_banned:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="✅ Разбанить", callback_data=f"admin:user_unban:{user_id}")],
                [InlineKeyboardButton(text="« Отмена", callback_data="admin:menu")],
            ]
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🚫 Забанить", callback_data=f"admin:user_ban:{user_id}")],
            [InlineKeyboardButton(text="« Отмена", callback_data="admin:menu")],
        ]
    )


def payments_filter() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Все", callback_data="admin:payments_filter:all"),
                InlineKeyboardButton(text="Paid", callback_data="admin:payments_filter:paid"),
                InlineKeyboardButton(text="Pending", callback_data="admin:payments_filter:pending"),
                InlineKeyboardButton(text="Failed", callback_data="admin:payments_filter:failed"),
            ],
            [InlineKeyboardButton(text="« В меню", callback_data="admin:menu")],
        ]
    )
