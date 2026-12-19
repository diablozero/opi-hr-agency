"""Спільні частини REST API: формат помилок, читання JSON, перевірка доступу, перетворення рядків БД."""
import hmac
from functools import wraps

from flask import current_app, g, jsonify, request


def error(message: str, status: int, details=None):
    """Єдиний формат помилки для всього API: {"error": "...", "details": [...]} + код статусу."""
    body = {"error": message}
    if details:
        body["details"] = details
    return jsonify(body), status


def read_json():
    """Тіло запиту як словник або None, якщо це не JSON-об'єкт."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def has_api_access() -> bool:
    """Доступ до змінювання даних: адміністратор, що увійшов на сайт, або правильний ключ X-API-Key."""
    user = g.get("user")
    if user is not None and user["role"] == "admin":
        return True
    expected = current_app.config.get("API_KEY", "")
    given = request.headers.get("X-API-Key", "")
    # compare_digest порівнює за однаковий час - не підказує, скільки символів ключа вгадано
    return bool(expected) and hmac.compare_digest(given.encode(), expected.encode())


def api_key_required(view):
    """Захищає маршрут API: без доступу повертає 401."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not has_api_access():
            return error("Потрібен заголовок X-API-Key або вхід адміністратора.", 401)
        return view(*args, **kwargs)
    return wrapped


def row_to_dict(row, hidden=()) -> dict:
    """Рядок sqlite3.Row -> словник для JSON без службових полів."""
    return {key: row[key] for key in row.keys() if key not in hidden}


def get_page_args(default_size: int = 10, max_size: int = 50):
    """Номер сторінки й розмір сторінки з ?page=&per_page=. Повертає (page, per_page, помилка)."""
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", default_size))
    except ValueError:
        return None, None, "page і per_page мають бути цілими числами."
    if page < 1 or not 1 <= per_page <= max_size:
        return None, None, f"page >= 1, per_page від 1 до {max_size}."
    return page, per_page, None
