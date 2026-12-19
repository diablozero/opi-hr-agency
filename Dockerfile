# syntax=docker/dockerfile:1
# Образ вебзастосунку кадрового агентства «Крок». Багатоетапна збірка:
# етап builder встановлює залежності, фінальний образ отримує лише готове віртуальне середовище.

# ---------------------------------------------------------------- етап 1: залежності
FROM python:3.13-slim AS builder

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Спершу копіюємо лише список залежностей: поки він не змінився, Docker бере цей шар з кешу
COPY requirements.txt .
# Необов'язковий додатковий кореневий сертифікат (секрет extra_ca, у compose.yaml), якщо на комп'ютері
# HTTPS перехоплює антивірус чи корпоративний проксі. Перевірка сертифікатів залишається увімкненою,
# а сам сертифікат не потрапляє в образ: секрет доступний лише під час цієї команди.
RUN --mount=type=secret,id=extra_ca,required=false \
    if [ -s /run/secrets/extra_ca ]; then \
        cat /etc/ssl/certs/ca-certificates.crt /run/secrets/extra_ca > /tmp/ca-bundle.pem; \
        export PIP_CERT=/tmp/ca-bundle.pem; \
    fi; \
    pip install -r requirements.txt && rm -f /tmp/ca-bundle.pem

# ---------------------------------------------------------------- етап 2: фінальний образ
FROM python:3.13-slim

# Користувач без прав root: якщо застосунок зламають, доступ до системи буде обмежено
RUN useradd --create-home --uid 1000 appuser

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE=/app/data/db.sqlite \
    BACKUP_DIR=/app/backups \
    PORT=5000

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=appuser:appuser . .

# Каталоги для бази й резервних копій належать користувачу застосунку (на них монтуються томи)
RUN mkdir -p /app/data /app/backups \
    && chown -R appuser:appuser /app/data /app/backups \
    && chmod +x docker/entrypoint.sh

USER appuser
EXPOSE 5000

# Перевірка працездатності: /health відповідає і база доступна (у slim-образі немає curl - беремо Python)
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health', timeout=2)" || exit 1

ENTRYPOINT ["docker/entrypoint.sh"]
# gunicorn - робочий WSGI-сервер замість вбудованого сервера Flask (той лише для розробки)
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers ${WORKERS:-2} --access-logfile - --error-logfile - app:app"]
