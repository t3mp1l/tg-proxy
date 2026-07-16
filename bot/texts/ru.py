"""Russian texts for the bot."""

MAIN_SCREEN = (
    "👤 <b>Профиль:</b>\n"
    "<blockquote>"
    "• ID: <code>{user_id}</code>\n"
    "• Имя: {user_name}"
    "</blockquote>\n"
    "\n"
    "{sub_icon} <b>{sub_title}</b>\n"
    "<blockquote>"
    "• Статус: {sub_status}\n"
    "• Осталось: {time_left}"
    "</blockquote>"
)

MAIN_SCREEN_EXPIRED_TRIAL = (
    "👤 <b>Профиль:</b>\n"
    "<blockquote>"
    "• ID: <code>{user_id}</code>\n"
    "• Имя: {user_name}"
    "</blockquote>\n"
    "\n"
    "⚠️ <b>Пробный период завершён</b>\n"
    "<blockquote>"
    "• Срок действия истёк.\n"
    "<i>Ваш бесплатный пробный период закончился. Оформите подписку, "
    "чтобы продолжить пользоваться сервисом!</i>"
    "</blockquote>"
)

# Мини-подсказка под main screen когда relay ещё не открыт (invite-gate
# только на relay-ссылку). Показывается как хвост к MAIN_SCREEN.
MAIN_SCREEN_RELAY_HINT = (
    "🛡 <b>Обход глушилок</b> откроется когда ты пригласишь 3 друзей.\n"
    "Приглашено: {invited}/3. Жми «🤝 Пригласить» для реф-ссылки."
)

# Popup при нажатии на «🛡 Обход глушилок» пока не пригласил 3 друзей.
RELAY_GATE_POPUP = (
    "🛡 Обход глушилок\n\n"
    "Пригласи 3 друзей и он откроется! Работает на мобильном интернете "
    "даже когда обычная ссылка не подключается.\n\n"
    "Приглашено: {invited}/3\n\n"
    "Или купи подписку — обход откроется сразу."
)

# Уведомление когда юзер только что пригласил 3-го друга и relay открылся.
RELAY_UNLOCK_NOTIFY = (
    "🎉 <b>Обход глушилок активирован!</b>\n"
    "\n"
    "Спасибо — ты пригласил 3 друзей. Теперь в боте появилась вторая кнопка "
    "«🛡 Обход глушилок» — она работает на мобильном интернете даже когда "
    "обычная ссылка не соединяется.\n"
    "\n"
    "Жми /start чтобы увидеть её."
)

MAIN_SCREEN_EXPIRED_PAID = (
    "👤 <b>Профиль:</b>\n"
    "<blockquote>"
    "• ID: <code>{user_id}</code>\n"
    "• Имя: {user_name}"
    "</blockquote>\n"
    "\n"
    "⚠️ <b>Подписка истекла</b>\n"
    "<blockquote>"
    "• Срок действия истёк.\n"
    "<i>Ваша подписка закончилась. Продлите её, чтобы продолжить "
    "пользоваться прокси.</i>"
    "</blockquote>"
)

# Popup при нажатии на плашку «Срок действия истёк» (show_alert=True).
EXPIRED_POPUP_TRIAL = (
    "⚠️ Бесплатный пробный период завершён.\n"
    "Оформите подписку, чтобы продолжить пользоваться сервисом."
)

EXPIRED_POPUP_PAID = (
    "⚠️ Срок подписки истёк.\n"
    "Продлите подписку, чтобы вернуть доступ к прокси."
)

BTN_EXPIRED_BANNER = "⚠️ СРОК ДЕЙСТВИЯ ИСТЁК ⚠️"

TRIAL_ALREADY_USED = (
    "Пробный период уже был использован.\n"
    "Нажмите «Купить подписку», чтобы продолжить."
)

# Заголовки подписок в MAIN_SCREEN
SUB_TITLE_TRIAL = "Пробная подписка:"
SUB_TITLE_PAID = "Подписка:"
SUB_ICON_TRIAL = "🎁"
SUB_ICON_PAID = "💎"

SUBSCRIPTION_ACTIVE = "✅ активна"
SUBSCRIPTION_TRIAL = "🆓 пробная"
SUBSCRIPTION_EXPIRED = "❌ истекла"

# Inline-кнопки главного меню (короткие лейблы для красоты на мобильном)
BTN_CONNECT = "🔐 Подключиться"
BTN_CONNECT_RELAY = "Подключение"
BTN_SUBSCRIPTION = "💳 Подписка"
BTN_REFERRAL = "🤝 Пригласить"
BTN_SUPPORT = "🆘 Поддержка"
BTN_FREE_ACCESS = "🎁 Бесплатный доступ"
BTN_COPY_LINK = "Ссылка подписки"
BTN_APP_IOS = "iPhone"
BTN_APP_ANDROID = "Android"
BTN_APP_WINDOWS = "Windows"
BTN_APP_MACOS = "macOS"
BTN_TV_HELP = "Smart TV"
BTN_CHANNEL_OPEN = "📺 Открыть канал"
BTN_CHANNEL_CHECK = "✅ Я подписался"
BTN_BACK = "⬅ Назад"
BTN_SUPPORT_CONTACT = "✍ Написать администратору"

SUPPORT_URL = "https://t.me/wpeldkd592"
APP_URL_IOS = "https://apps.apple.com/app/hiddify/id6596777532"
APP_URL_ANDROID = "https://play.google.com/store/apps/details?id=app.hiddify.com"
APP_URL_WINDOWS = "https://github.com/hiddify/hiddify-next/releases/latest"
APP_URL_MACOS = "https://github.com/hiddify/hiddify-next/releases/latest"

# Старые Reply-лейблы оставлены для совместимости если где-то ещё ссылаются.
# TODO: удалить после полной миграции handlers на callback.
MENU_BUY = BTN_SUBSCRIPTION
MENU_PROFILE = "👤 Мой профиль"
MENU_REFERRAL = BTN_REFERRAL
MENU_SUPPORT = BTN_SUPPORT

CHOOSE_TARIFF = "Выберите тариф:"

CHOOSE_PAYMENT_METHOD = (
    "Тариф: <b>{tariff_name}</b>\n"
    "Сумма: <b>{amount}</b>\n"
    "\n"
    "Выберите способ оплаты:"
)

TARIFF_NAMES = {
    "month_1": "1 месяц",
    "month_3": "3 месяца",
    "month_12": "12 месяцев",
}

PAYMENT_INVOICE_CREATED = (
    "Счёт создан. Нажмите кнопку ниже для оплаты.\n"
    "\n"
    "После оплаты подписка активируется автоматически."
)

PAYMENT_SUCCESS = (
    "✅ <b>Оплата прошла успешно!</b>\n"
    "<blockquote>"
    "Подписка активирована до <b>{expires_at}</b>.\n"
    "\n"
    "Ссылка для подключения:\n"
    "<code>{subscription_url}</code>"
    "</blockquote>"
)

# Fallback для редких случаев когда платная подписка есть, но relay_link=None.
PAYMENT_SUCCESS_DIRECT_ONLY = PAYMENT_SUCCESS

SUPPORT_TEXT = (
    "🆘 <b>Поддержка</b>\n"
    "<blockquote>"
    "Если возникли проблемы или есть вопросы — напишите администратору. "
    "Мы ответим в течение 24 часов."
    "</blockquote>"
)

PAYMENT_FAILED = "❌ Оплата не прошла. Попробуйте ещё раз."

CONNECT_UNAVAILABLE = "Подключение пока недоступно. Попробуйте позже или напишите в поддержку."

CONNECT_SCREEN = (
    "🔐 <b>Подключение</b>\n"
    "\n"
    "1. Установите клиент на ваше устройство.\n"
    "2. Откройте приложение и отсканируйте QR-код.\n"
    "3. Если QR не считывается, используйте ссылку ниже.\n"
    "\n"
    "<code>{subscription_url}</code>"
)

TV_SETUP_POPUP = (
    "Для Smart TV обычно удобнее Android TV или настройка через роутер. "
    "На Samsung Tizen и LG WebOS нативных клиентов почти нет. "
    "Если скажете модель телевизора или роутера, подскажем рабочий вариант."
)

PAYMENT_STARS_TITLE = "Подписка VPN"
PAYMENT_STARS_DESCRIPTION = "Подписка на {tariff_name}"

REFERRAL_BONUS_GRANTED = (
    "🎁 Реферальный бонус! Вам начислено +{days} дней к подписке."
)

NOTIFY_PRE_EXPIRE = (
    "⏰ <b>Подписка скоро истечёт</b>\n"
    "\n"
    "До окончания — 3 дня ({expires_at}).\n"
    "\n"
    "Продлите заранее, чтобы не остаться без доступа."
)

NOTIFY_EXPIRE_TRIAL = (
    "⏱ <b>Пробный период завершён</b>\n"
    "\n"
    "Чтобы продолжить пользоваться VPN, оформите подписку."
)

NOTIFY_EXPIRE_PAID = (
    "⚠️ <b>Подписка истекла</b>\n"
    "\n"
    "Доступ будет отключён в течение часа.\n"
    "Продлите, чтобы сохранить подключение без перерыва."
)

NOTIFY_REVOKED = (
    "🔒 Доступ отключён.\n"
    "Чтобы восстановить его, оформите подписку."
)

TEST_NOTIFY_USAGE = "Использование: /test_notify <user_id> [pre_expire|expire_paid|expire_trial]"
TEST_NOTIFY_SENT = "✅ Тестовое уведомление отправлено пользователю {user_id}"
TEST_NOTIFY_FAILED = "❌ Не удалось отправить: {error}"
ADMIN_ONLY = "Эта команда доступна только администраторам."

REFERRAL_LINK = (
    "🤝 <b>Реферальная программа</b>\n"
    "\n"
    "Ваша ссылка:\n"
    "<code>https://t.me/{bot_username}?start=ref_{user_id}</code>\n"
    "\n"
    "<b>Как это работает:</b>\n"
    "1. Друг переходит по ссылке и жмёт /start\n"
    "2. Вам сразу начисляется <b>+3 дня</b> подписки\n"
    "3. Когда приглашённых наберётся 3 — откроется «🛡 Обход глушилок»\n"
    "\n"
    "Приглашено: {referral_count}"
)

NOTIFY_REFERRAL_JOINED_WITH_BONUS = (
    "🎁 <b>Новый реферал!</b>\n"
    "\n"
    "Ваш друг перешёл по ссылке — начислено <b>+{days} дней</b> подписки.\n"
    "\n"
    "Пригласите 3 друзей — откроется «🛡 Обход глушилок»."
)

NOTIFY_REFERRAL_LIMIT_REACHED = (
    "📊 <b>Достигнут лимит реферальных бонусов</b>\n"
    "\n"
    "Спасибо, что активно делитесь ссылкой! За дальнейшие переходы по "
    "вашей реф-ссылке бонусы больше не начисляются.\n"
    "\n"
    "Обычная подписка работает без ограничений — продлите по тарифу."
)

REFERRALS_LIST_TITLE = (
    "📋 <b>Мои рефералы</b>\n"
    "\n"
    "Всего: {total} | С бонусом: {bonused}\n"
)

REFERRALS_EMPTY = (
    "📋 <b>Мои рефералы</b>\n"
    "\n"
    "У вас пока нет рефералов.\n"
    "Поделитесь своей ссылкой с друзьями!"
)

REFERRALS_ITEM_BONUSED = "✅ {name}"
REFERRALS_ITEM_PENDING = "⏳ {name}"


# ===== Бесплатный доступ (канал-бонус) =====

FREE_ACCESS_SCREEN = (
    "🎁 <b>Бесплатный доступ</b>\n"
    "\n"
    "Подпишись на наш Telegram-канал и получи <b>+{days} дней</b> подписки "
    "бонусом.\n"
    "\n"
    "<b>Как получить:</b>\n"
    "1. Нажми «📺 Открыть канал» и подпишись\n"
    "2. Вернись сюда и жми «✅ Я подписался»\n"
    "3. Получи +{days} дней автоматически\n"
    "\n"
    "<i>Бонус выдаётся один раз.</i>"
)

CHANNEL_BONUS_SUCCESS = "🎁 +{days} дней зачислено! Подписка продлена."
CHANNEL_NOT_SUBSCRIBED = (
    "❌ Ты ещё не подписан на канал.\n"
    "Подпишись и попробуй снова."
)
CHANNEL_BONUS_ALREADY_CLAIMED = "Бонус за канал уже был получен ранее."
CHANNEL_BONUS_ALREADY_CLAIMED_HINT = "<i>✅ Бонус уже получен.</i>"
CHANNEL_CHECK_FAILED = (
    "❌ Не удалось проверить подписку. Попробуй позже или напиши в поддержку."
)
CHANNEL_NOT_CONFIGURED = "Фича временно недоступна."

# ===== Админ-панель =====

ADMIN_MENU = (
    "🛠 <b>Админ-панель</b>\n"
    "\n"
    "Выберите раздел:"
)

ADMIN_STATS = (
    "📊 <b>Статистика</b>\n"
    "\n"
    "👥 Всего юзеров: <b>{total_users}</b>\n"
    "✅ Активных (платных): <b>{active_paid}</b>\n"
    "🆓 Активных (триал): <b>{active_trial}</b>\n"
    "❌ Истёкших: <b>{expired}</b>\n"
    "🚫 Забанено: <b>{banned}</b>\n"
    "\n"
    "💰 <b>Выручка</b>\n"
    "За 30 дней: <b>{revenue_30d}₽</b>\n"
    "Всего: <b>{revenue_total}₽</b>\n"
    "MRR: <b>{mrr}₽</b>\n"
    "Средний чек: <b>{avg_order}₽</b>\n"
    "\n"
    "🔄 <b>Конверсия</b>\n"
    "Триал → Платный: <b>{trial_to_paid_conversion}%</b>\n"
    "Отток за 30 дней: <b>{churn_30d}</b>\n"
    "\n"
    "💳 <b>По провайдерам</b>\n"
    "{by_provider}"
)

ADMIN_STATS_PROVIDER_LINE = "{name}: {count} ({sum}₽)"

ADMIN_METRICS_HEADER = "📈 <b>Метрики (последние {n} дней)</b>\n\n<pre>{table}</pre>"
ADMIN_METRICS_EMPTY = "📈 Данных пока нет — джоба ещё не отрабатывала.\nПервый сбор — сегодня в 00:05 UTC."

ADMIN_SEARCH_PROMPT = (
    "👤 <b>Поиск юзера</b>\n"
    "\n"
    "Отправьте ID или @username."
)

ADMIN_USER_NOT_FOUND = "❌ Юзер не найден."

ADMIN_USER_CARD = (
    "👤 <b>Юзер #{user_id}</b>\n"
    "\n"
    "Имя: {first_name}\n"
    "Username: {username}\n"
    "Забанен: {is_banned}\n"
    "\n"
    "📋 <b>Подписка</b>\n"
    "Тип: {sub_type}\n"
    "Статус: {sub_status}\n"
    "Истекает: {sub_expires}\n"
    "VPN user: {secret_status}\n"
    "\n"
    "🤝 <b>Рефералы</b>\n"
    "Всего: {referrals_total} | Оплатили: {referrals_paid}\n"
    "\n"
    "💰 <b>Платежи</b>\n"
    "Количество: {payments_count} | Сумма: {payments_sum}₽"
)

ADMIN_GRANT_ASK_USER = (
    "🎫 <b>Выдать доступ</b>\n"
    "\n"
    "Отправьте ID или @username юзера."
)

ADMIN_GRANT_ASK_DAYS = (
    "🎫 <b>Выдать доступ</b>\n"
    "\n"
    "Юзер: {user_info}\n"
    "\n"
    "Выберите количество дней:"
)

ADMIN_GRANT_CONFIRM = (
    "🎫 <b>Подтверждение</b>\n"
    "\n"
    "Выдать юзеру <b>{user_info}</b> <b>+{days}</b> дней доступа?"
)

ADMIN_GRANT_DONE = (
    "✅ Выдано <b>+{days}</b> дней.\n"
    "Подписка действует до: <b>{expires_at}</b>"
)

ADMIN_BAN_ASK_USER = (
    "🚫 <b>Бан / Разбан</b>\n"
    "\n"
    "Отправьте ID или @username юзера."
)

ADMIN_BAN_DONE = "🚫 Юзер <b>{user_info}</b> забанен. Доступ отозван."
ADMIN_UNBAN_DONE = "✅ Юзер <b>{user_info}</b> разбанен."

ADMIN_BROADCAST_TARGET = (
    "📢 <b>Рассылка</b>\n"
    "\n"
    "Выберите целевую аудиторию:"
)

ADMIN_BROADCAST_ASK_TEXT = (
    "📢 <b>Рассылка</b>\n"
    "\n"
    "Цель: <b>{target_name}</b>\n"
    "Получателей: <b>{recipients}</b>\n"
    "\n"
    "Отправьте текст сообщения (HTML поддерживается)."
)

ADMIN_BROADCAST_CONFIRM = (
    "📢 <b>Подтверждение рассылки</b>\n"
    "\n"
    "Цель: <b>{target_name}</b>\n"
    "Получателей: <b>{recipients}</b>\n"
    "\n"
    "Текст:\n"
    "{text}\n"
    "\n"
    "Отправить?"
)

ADMIN_BROADCAST_STARTED = "📤 Рассылка запущена. Жду результатов..."
ADMIN_BROADCAST_DONE = (
    "✅ <b>Рассылка завершена</b>\n"
    "\n"
    "Отправлено: <b>{sent}</b>\n"
    "Ошибок: <b>{failed}</b>"
)

ADMIN_BROADCAST_TARGET_NAMES = {
    "all": "👥 Все юзеры",
    "active": "✅ Активная подписка",
    "expired": "❌ Истёкшая подписка",
}

ADMIN_PAYMENTS_TITLE = (
    "💰 <b>Платежи</b> (фильтр: {filter_name})\n"
    "\n"
    "{payments}"
)

ADMIN_PAYMENTS_EMPTY = "Нет платежей по выбранному фильтру."

ADMIN_PAYMENTS_ITEM = (
    "• #{id} | <b>{status}</b> | {amount}₽ | {provider}\n"
    "  юзер: <code>{user_id}</code> | тариф: {tariff}\n"
    "  {created_at}"
)

ADMIN_PAYMENTS_FILTER_NAMES = {
    "all": "все",
    "paid": "оплачены",
    "pending": "ожидают",
    "failed": "неуспешные",
}

ADMIN_RESYNC_DONE = (
    "🔁 <b>Пересинхронизация mtg.toml</b>\n"
    "\n"
    "Активных VPN-пользователей: <b>{count}</b>\n"
    "Данные пересинхронизированы с Marzban."
)

ADMIN_RESYNC_FAILED = "❌ Ошибка пересинхронизации: {error}"

ADMIN_CANCELLED = "Действие отменено."
