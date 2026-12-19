"""Механізми безпеки (лабораторна 09).

* CSRF-захист форм: кожна форма містить секретний токен із сесії; POST-запит без нього відхиляється.
  Чужий сайт не може прочитати токен, тому не може й надіслати форму від імені користувача.
* Обмеження частоти запитів (rate limiting): підбір пароля та масові записи через API блокуються.
* Заголовки безпеки у відповідях і безпечні налаштування cookie сесії.
* Безпечний конвертер цілих чисел в адресах: величезні id дають 404, а не помилку сервера.
"""
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

from flask import abort, jsonify, request, session
from markupsafe import Markup
from werkzeug.routing import IntegerConverter

CSRF_FIELD = "csrf_token"
CSRF_HEADER = "X-CSRF-Token"


class SafeIntegerConverter(IntegerConverter):
    """<int:...> в адресах, обмежений діапазоном SQLite INTEGER (до 2^63 - 1)."""

    def __init__(self, url_map, *args, **kwargs):
        kwargs.setdefault("max", 2 ** 63 - 1)
        super().__init__(url_map, *args, **kwargs)


# ------------------------------------------------------------------- CSRF

def csrf_token() -> str:
    """Токен поточної сесії (створюється при першому зверненні)."""
    if CSRF_FIELD not in session:
        session[CSRF_FIELD] = secrets.token_urlsafe(32)
    return session[CSRF_FIELD]


def csrf_field() -> Markup:
    """Приховане поле для форм: {{ csrf_field() }}."""
    return Markup(f'<input type="hidden" name="{CSRF_FIELD}" value="{csrf_token()}">')


def csrf_protect():
    """Перевіряє токен у POST-формах сайту. API захищене ключем X-API-Key і JSON, тому його не чіпаємо."""
    from flask import current_app
    if request.method != "POST" or not current_app.config.get("CSRF_ENABLED", True):
        return None
    if request.path.startswith("/api/"):
        return None
    sent = request.form.get(CSRF_FIELD) or request.headers.get(CSRF_HEADER, "")
    expected = session.get(CSRF_FIELD, "")
    if not expected or not hmac.compare_digest(sent, expected):
        if request.accept_mimetypes.best == "application/json" or request.headers.get(CSRF_HEADER) is not None:
            return jsonify({"error": "Сторінка застаріла. Оновіть її й спробуйте ще раз."}), 400
        abort(400, description="csrf")
    return None


# ----------------------------------------------------------- rate limiting

class RateLimiter:
    """Ковзне вікно в пам'яті процесу: не більше `limit` подій за `window` секунд для одного ключа.

    Для одного сервера цього достатньо; кілька серверів потребували б спільного сховища (Redis).
    """

    def __init__(self):
        self._events = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window: int) -> int:
        """Реєструє подію. Повертає 0, якщо дозволено, або скільки секунд чекати."""
        now = time.monotonic()
        with self._lock:
            events = self._events[key]
            while events and events[0] <= now - window:
                events.popleft()
            if len(events) >= limit:
                return int(events[0] + window - now) + 1
            events.append(now)
            return 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


limiter = RateLimiter()

# Ліміти: (кількість, секунд)
LOGIN_LIMIT = (5, 300)           # 5 невдалих спроб входу за 5 хвилин з однієї адреси
API_WRITE_LIMIT = (30, 60)       # 30 змін через API за хвилину
FORM_LIMIT = (10, 600)           # 10 резюме / відгуків / замовлень за 10 хвилин


def client_key(prefix: str) -> str:
    return f"{prefix}:{request.remote_addr or 'unknown'}"


def rate_limit_exceeded(prefix: str, limit: tuple) -> int:
    """0 - можна продовжувати; інакше - скільки секунд почекати."""
    from flask import current_app
    if not current_app.config.get("RATELIMIT_ENABLED", True):
        return 0
    return limiter.hit(client_key(prefix), *limit)


def api_rate_limit():
    """Обмеження для змінювальних запитів до API (POST, PUT, PATCH, DELETE)."""
    if request.path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
        wait = rate_limit_exceeded("api", API_WRITE_LIMIT)
        if wait:
            return jsonify({"error": f"Забагато запитів. Спробуйте через {wait} с."}), 429, {"Retry-After": str(wait)}
    return None


# ---------------------------------------------------------------- заголовки

def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


def init_app(app) -> None:
    app.config.setdefault("CSRF_ENABLED", True)
    app.config.setdefault("RATELIMIT_ENABLED", True)
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
    app.before_request(csrf_protect)
    app.before_request(api_rate_limit)
    app.after_request(security_headers)
    app.jinja_env.globals.update(csrf_token=csrf_token, csrf_field=csrf_field)
