#!/bin/sh
# Підготовка перед запуском контейнера: перевірка налаштувань, створення таблиць, тестові дані.
set -e

if [ "$APP_ENV" = "production" ] && { [ -z "$SECRET_KEY" ] || [ "$SECRET_KEY" = "dev-only-change-me" ]; }; then
    echo "ПОМИЛКА: у production задайте власний SECRET_KEY у файлі .env" >&2
    exit 1
fi

# Таблиці створюються під час імпорту app; тестові дані - лише якщо база порожня і SEED_DEMO=1
if [ "${SEED_DEMO:-0}" = "1" ]; then
    python seed_data.py
fi

# Передаємо керування основній команді (gunicorn або flask run)
exec "$@"
