"""Main menu keyboards."""

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardRemove

from bot.texts import ru


def main_menu_inline_keyboard(
    direct_link: str | None = None,
    relay_link: str | None = None,
    relay_unlocked: bool = True,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []

    if direct_link:
        rows.append([
            InlineKeyboardButton(text=ru.BTN_CONNECT, callback_data="menu:connect", style="success"),
        ])

    rows.append([
        InlineKeyboardButton(text=ru.BTN_SUBSCRIPTION, callback_data="menu:subscription"),
        InlineKeyboardButton(text=ru.BTN_REFERRAL, callback_data="menu:referral"),
    ])
    rows.append([
        InlineKeyboardButton(text=ru.BTN_SUPPORT, callback_data="menu:support"),
    ])
    rows.append([
        InlineKeyboardButton(text=ru.BTN_FREE_ACCESS, callback_data="menu:free"),
    ])

    return InlineKeyboardMarkup(inline_keyboard=rows)


def connect_help_keyboard(subscription_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=ru.BTN_COPY_LINK, url=subscription_url),
            ],
            [
                InlineKeyboardButton(text=ru.BTN_APP_IOS, url=ru.APP_URL_IOS),
                InlineKeyboardButton(text=ru.BTN_APP_ANDROID, url=ru.APP_URL_ANDROID),
            ],
            [
                InlineKeyboardButton(text=ru.BTN_APP_WINDOWS, url=ru.APP_URL_WINDOWS),
                InlineKeyboardButton(text=ru.BTN_APP_MACOS, url=ru.APP_URL_MACOS),
            ],
            [
                InlineKeyboardButton(text=ru.BTN_TV_HELP, callback_data="menu:tv"),
                InlineKeyboardButton(text=ru.BTN_BACK, callback_data="menu:back"),
            ],
        ]
    )


def expired_menu_keyboard(is_trial: bool) -> InlineKeyboardMarkup:
    banner_callback = "expired:trial" if is_trial else "expired:paid"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text=ru.BTN_EXPIRED_BANNER, callback_data=banner_callback, style="danger",
            )],
            [InlineKeyboardButton(text=ru.BTN_SUBSCRIPTION, callback_data="menu:subscription")],
            [
                InlineKeyboardButton(text=ru.BTN_REFERRAL, callback_data="menu:referral"),
                InlineKeyboardButton(text=ru.BTN_SUPPORT, callback_data="menu:support"),
            ],
            [InlineKeyboardButton(text=ru.BTN_FREE_ACCESS, callback_data="menu:free")],
        ]
    )


def main_menu_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


def referral_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Мои рефералы", callback_data="referrals:list")],
            [InlineKeyboardButton(text=ru.BTN_BACK, callback_data="menu:back")],
        ]
    )


def support_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=ru.BTN_SUPPORT_CONTACT, url=ru.SUPPORT_URL)],
            [InlineKeyboardButton(text=ru.BTN_BACK, callback_data="menu:back")],
        ]
    )


def referrals_back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Назад", callback_data="referrals:back")],
        ]
    )


def renew_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Продлить подписку", callback_data="renew")],
        ]
    )


def buy_subscription_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="1 месяц - 149 ₽", callback_data="buy:month_1")],
            [InlineKeyboardButton(text="3 месяца - 399 ₽", callback_data="buy:month_3")],
            [InlineKeyboardButton(text="12 месяцев - 1290 ₽", callback_data="buy:month_12")],
            [InlineKeyboardButton(text=ru.BTN_BACK, callback_data="menu:back")],
        ]
    )


def free_access_keyboard(
    channel_url: str, already_claimed: bool = False,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = [
        [InlineKeyboardButton(text=ru.BTN_CHANNEL_OPEN, url=channel_url)],
    ]
    if not already_claimed:
        rows.append([InlineKeyboardButton(
            text=ru.BTN_CHANNEL_CHECK, callback_data="free:claim", style="success",
        )])
    rows.append([InlineKeyboardButton(text=ru.BTN_BACK, callback_data="menu:back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
