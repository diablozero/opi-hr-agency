"""
Вебзастосунок кадрового агентства «Крок».

Автор: Данилюк Павло, група ІПЗ-21.
Лабораторна 03: сторінки сайту. Лабораторна 04: база даних SQLite,
замовлення послуг, кандидати, адмін-панель, ролі користувачів.
Лабораторна 05: REST API (версії 1 і 2) з документацією Swagger на /apidocs.
"""
import os
from datetime import datetime

from flasgger import Swagger
from flask import Flask, g, jsonify, render_template, request, session, url_for

import models
import swagger_config
from routes import admin_bp, api_v1_bp, api_v2_bp, auth_bp, catalog_bp, feedback_bp, pages_bp, vacancies_bp

app = Flask(__name__)
# Шлях до бази беремо зі змінної середовища (зручно для тестів і Docker), інакше - поруч з app.py
app.config["DATABASE"] = os.environ.get("DATABASE", os.path.join(app.root_path, "db.sqlite"))
# Ключ підписує сесію (заявка, вхід). Для робочого сайту задайте власний у змінній SECRET_KEY.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
# Ключ для змінювання даних через API (заголовок X-API-Key). Порожній - доступ лише адміністратору сайту.
app.config["API_KEY"] = os.environ.get("API_KEY", "dev-api-key")
app.config["JSON_AS_ASCII"] = False

# За Nginx застосунок бачить реальну адресу й протокол клієнта із заголовків X-Forwarded-*
if os.environ.get("BEHIND_PROXY") == "1":
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

app.teardown_appcontext(models.close_db)

for blueprint in (pages_bp, catalog_bp, vacancies_bp, feedback_bp, auth_bp, admin_bp, api_v1_bp, api_v2_bp):
    app.register_blueprint(blueprint)

app.json.ensure_ascii = False          # кирилиця в JSON як є, а не \u0420...
swagger = Swagger(app, template=swagger_config.TEMPLATE, config=swagger_config.CONFIG)

# Пункти меню: (назва маршруту, підпис)
MENU = [
    ("pages.home", "Головна"),
    ("catalog.services", "Послуги"),
    ("vacancies.vacancies", "Вакансії"),
    ("pages.about", "Про нас"),
    ("feedback.feedback", "Відгуки"),
    ("pages.contacts", "Контакти"),
    ("pages.api_demo", "API"),
]


def init_db() -> None:
    """Створює таблиці бази (викликається під час запуску і в тестах)."""
    with app.app_context():
        models.init_db()


init_db()


@app.template_filter("money")
def money(value) -> str:
    """Форматує суму: 15000 -> «15 000 грн»."""
    return f"{value:,.0f}".replace(",", " ") + " грн"


@app.template_filter("salary")
def salary(vacancy) -> str:
    """Діапазон зарплати вакансії: «26 000 – 30 000 грн» або «24 000 грн»."""
    low, high = money(vacancy["salary_min"]), money(vacancy["salary_max"])
    return low if low == high else f"{low[:-4]} – {high}"


@app.context_processor
def inject_globals():
    """Змінні, доступні в усіх шаблонах."""
    return {
        "menu": MENU,
        "current_user": g.get("user"),
        "current_year": datetime.now().year,
        "cart_count": sum(session.get("cart", {}).values()),
    }


def wants_json() -> bool:
    """Запит до API: помилки віддаємо у JSON, для сайту - HTML-сторінкою."""
    return request.path.startswith("/api/")


@app.errorhandler(404)
def page_not_found(error):
    if wants_json():
        return jsonify({"error": "Ресурс не знайдено"}), 404
    return render_template("404.html"), 404


@app.errorhandler(405)
def method_not_allowed(error):
    if wants_json():
        return jsonify({"error": f"Метод {request.method} не підтримується для цієї адреси"}), 405
    return error


@app.errorhandler(500)
def server_error(error):
    if wants_json():
        return jsonify({"error": "Внутрішня помилка сервера"}), 500
    return "<h1>Внутрішня помилка сервера</h1><p>Спробуйте пізніше.</p>", 500


@app.route("/api/")
def api_index():
    """Перелік версій API."""
    return jsonify({"versions": {"v1": url_for("api_v1.list_services"), "v2": url_for("api_v2.list_vacancies")},
                    "docs": "/apidocs/"})


@app.route("/health")
def health():
    """Перевірка працездатності: застосунок відповідає і база доступна."""
    try:
        models.get_db().execute("SELECT 1")
    except Exception:                        # будь-яка помилка бази означає, що сервіс не готовий
        return jsonify({"status": "error"}), 503
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    app.run(debug=True)
