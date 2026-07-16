# syntax=docker/dockerfile:1.7

# ---------- builder: ставим зависимости ----------
FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build

# uv ставит быстрее, чем pip
RUN pip install --no-cache-dir uv

# Сначала только pyproject — кэшируем слой зависимостей
COPY pyproject.toml ./
RUN uv pip install --system --no-cache .

# ---------- runtime: минимальный образ ----------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/home/bot/.local/bin:${PATH}"

# Нужны: postgresql-client (для pg_isready в entrypoint)
# curl — для healthcheck
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        postgresql-client \
        curl \
        tini \
    && rm -rf /var/lib/apt/lists/*

# Non-root user
RUN useradd --create-home --uid 1000 --shell /bin/bash bot

# Копируем установленные пакеты из builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

WORKDIR /app

# Копируем только то что нужно в рантайме (остальное — через .dockerignore)
COPY --chown=bot:bot bot ./bot
COPY --chown=bot:bot db ./db
COPY --chown=bot:bot proxy ./proxy
COPY --chown=bot:bot relay ./relay
COPY --chown=bot:bot alembic.ini ./
COPY --chown=bot:bot pyproject.toml ./
COPY --chown=bot:bot docker/entrypoint.sh /entrypoint.sh

RUN chmod +x /entrypoint.sh

USER bot

# Healthcheck через /health на webhook-сервере
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS http://localhost:8080/health || exit 1

EXPOSE 8080

# tini как PID 1 — корректный reap zombie-процессов и сигнал-хэндлинг
ENTRYPOINT ["/usr/bin/tini", "--", "/entrypoint.sh"]
