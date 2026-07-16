from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    bot_token: str
    admin_ids: str = ""

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "proxy_bot"
    # БЕЗ дефолта: pydantic упадёт на старте если POSTGRES_PASSWORD не задан.
    # Лучше громкий фейл, чем молча подняться с changeme в проде.
    postgres_password: str
    postgres_db: str = "proxy_bot"

    marzban_base_url: str = ""
    marzban_username: str = ""
    marzban_password: str = ""
    marzban_subscription_base_url: str = ""
    marzban_username_prefix: str = "tg_"
    marzban_inbound_tag: str = ""
    marzban_access_token_ttl_seconds: int = 300
    marzban_timeout_seconds: int = 20

    # Fake TLS домен-жертва. www.google.com — плохой выбор (HTTP/3/QUIC,
    # ECH, GREASE — fingerprint не совпадает с реальным трафиком к Google).
    # www.microsoft.com: TLS 1.3 без QUIC/ECH, глобальный хост — не палится
    # geo-mismatch при VPS за пределами РФ (Hetzner/и т.п.). Если VPS в РФ —
    # лучше gosuslugi.ru / vk.com / yandex.ru (политическая защита от блока).
    mtg_faketls_domain: str = "www.microsoft.com"
    proxy_direct_host: str = "proxy.example.com"
    proxy_relay_host: str = "relay.example.com"
    proxy_port: int = 443
    mtg_config_path: str = "proxy/mtg.toml"
    mtg_container_name: str = "mtg"  # legacy, оставлен для обратной совместимости
    # Список контейнеров mtg через запятую. Если несколько — rolling restart
    # (последовательно: restart первого → wait healthy → следующий).
    # Пустая строка — fallback на mtg_container_name (один контейнер).
    mtg_containers: str = ""
    # Ограничение на одновременные коннекты в mtg.toml:
    # ни один юзер (секрет) не может использоваться больше чем с N разных IP.
    # Защита от расшаривания ссылки (несколько человек на одной подписке).
    mtg_max_ips_per_user: int = 3
    # Лимит на количество одновременных TCP-коннектов с одного IP.
    # Защита от флуда/DDoS. Нормальному TG-клиенту достаточно 50 с запасом.
    mtg_max_connections_per_ip: int = 50
    # Docker API для rolling restart mtg-контейнеров. В compose-сети:
    # tcp://docker-proxy:2375. Если пусто — reload_mtg превратится в no-op
    # (для dev/Windows окружения без docker-proxy).
    docker_host: str = ""

    # CryptoBot (@CryptoBot / @CryptoTestnetBot)
    cryptobot_token: str = ""
    # БЕЗ дефолта: заставляем явно выбрать testnet/mainnet.
    # Иначе рискуем принимать реальные платежи на testnet-кошелёк.
    cryptobot_is_testnet: bool

    # Lava.ru (карты + СБП)
    lava_api_key: str = ""
    lava_shop_id: str = ""
    lava_webhook_secret: str = ""

    # Webhook server (CryptoBot + Lava callbacks)
    webhook_host: str = "0.0.0.0"
    webhook_port: int = 8080
    webhook_public_url: str = ""  # используется только в логах, не обязателен

    # Мониторинг
    sentry_dsn: str = ""  # если пусто — Sentry отключён
    environment: str = "dev"  # "dev" / "prod" — влияет на формат логов и Sentry
    log_level: str = "INFO"
    # TG-алерты: 0 = отключено, иначе chat_id приватной группы с ботом.
    alert_chat_id: int = 0

    # TG-канал для бонуса «+5 дней за подписку». Пусто → фича отключена.
    # Бот должен быть **администратором** канала (иначе getChatMember
    # не вернёт статус других юзеров). Поддерживается публичный @username
    # без ведущего @ либо числовой chat_id (-100...). Пример: "droog_MT".
    channel_username: str = ""
    channel_bonus_days: int = 5

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }

    @property
    def admin_id_list(self) -> list[int]:
        if not self.admin_ids:
            return []
        return [int(x.strip()) for x in self.admin_ids.split(",") if x.strip()]

    @property
    def mtg_container_names(self) -> list[str]:
        """Список имён mtg-контейнеров для rolling restart.

        Приоритет: `MTG_CONTAINERS` (через запятую) → `MTG_CONTAINER_NAME` (один).
        """
        if self.mtg_containers:
            return [n.strip() for n in self.mtg_containers.split(",") if n.strip()]
        return [self.mtg_container_name]

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def database_url_sync(self) -> str:
        """Synchronous URL for Alembic migrations."""
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
