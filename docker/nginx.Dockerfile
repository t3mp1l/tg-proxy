FROM nginx:1.27-alpine

# envsubst уже есть в alpine-образе (пакет gettext)
RUN apk add --no-cache gettext

# Базовый конфиг переопределяется через /etc/nginx/conf.d/default.conf
# который генерится из шаблона при старте контейнера.
