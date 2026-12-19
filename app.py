"""
Вебзастосунок кадрового агентства «Крок».

Автор: Данилюк Павло, група ІПЗ-21.
Лабораторна 03: сторінки сайту. Лабораторна 04: база даних SQLite,
замовлення послуг, кандидати, адмін-панель, ролі користувачів.
Лабораторна 05: REST API (версії 1 і 2) з документацією Swagger на /apidocs.
Лабораторна 09: сторінка вакансії, сортування й пагінація, обрані вакансії, статистика,
експорт CSV, історія статусів кандидата; CSRF-захист, обмеження частоти запитів.
"""
import os
from datetime import datetime

import click

from flasgger import Swagger
from flask import Flask, g, jsonify, render_template, request, session, url_for

import models
import security
import swagger_config
from validators import validate_registration
from routes import admin_bp, api_v1_bp, api_v2_bp, auth_bp, catalog_bp, feedback_bp, pages_bp, vacancies_bp

app = Flask(__name__)
# Шлях до бази беремо зі змінної середовища (зручно для тестів і Docker), інакше - поруч з app.py
app.config["DATABASE"] = os.environ.get("DATABASE", os.path.join(app.root_path, "db.sqlite"))
# Ключ підписує сесію (заявка, вхід). Для робочого сайту задайте власний у змінній SECRET_KEY.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")
# Ключ для змінювання даних через API (заголовок X-API-Key). Порожній - доступ лише адміністратору сайту.
app.config["API_KEY"] = os.environ.get("API_KEY", "dev-api-key")
app.config["JSON_AS_ASCII"] = False
# Через HTTPS (PythonAnywhere, сервер за Nginx з сертифікатом) cookie сесії передається лише захищеним каналом
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("SESSION_COOKIE_SECURE") == "1"
# Браузер кешує CSS і JS на добу
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 86400
# Безпечний <int:...>: реєструється до маршрутів, бо конвертер обирається під час їх додавання
app.url_map.converters["int"] = security.SafeIntegerConverter

# За Nginx застосунок бачить реальну адресу й протокол клієнта із заголовків X-Forwarded-*
if os.environ.get("BEHIND_PROXY") == "1":
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

app.teardown_appcontext(models.close_db)
security.init_app(app)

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


@app.errorhandler(400)
def bad_request(error):
    if wants_json():
        return jsonify({"error": "Некоректний запит"}), 400
    csrf = getattr(error, "description", "") == "csrf"
    return render_template("error.html", code=400, title="Сторінка застаріла" if csrf else "Некоректний запит",
                           message="Оновіть сторінку й надішліть форму ще раз." if csrf else
                           "Сервер не зміг обробити запит. Перевірте дані й спробуйте ще раз."), 400


@app.errorhandler(429)
def too_many_requests(error):
    return render_template("error.html", code=429, title="Забагато спроб",
                           message="Зачекайте кілька хвилин і спробуйте ще раз."), 429


@app.errorhandler(405)
def method_not_allowed(error):
    if wants_json():
        return jsonify({"error": f"Метод {request.method} не підтримується для цієї адреси"}), 405
    return error


@app.errorhandler(500)
def server_error(error):
    if wants_json():
        return jsonify({"error": "Внутрішня помилка сервера"}), 500
    # Користувачу - зрозуміле повідомлення без технічних деталей; подробиці потрапляють у журнал сервера
    return render_template("error.html", code=500, title="Щось пішло не так",
                           message="Ми вже знаємо про проблему. Спробуйте пізніше або поверніться на головну."), 500


@app.cli.command("create-admin")
@click.option("--email", prompt="Email адміністратора")
@click.option("--name", prompt="Ім'я", default="Адміністратор")
@click.password_option("--password", prompt="Пароль (не показується)", confirmation_prompt="Повторіть пароль")
def create_admin(email, name, password):
    """Створює власного адміністратора або змінює пароль наявного: flask --app app create-admin

    Пароль вводиться з клавіатури й не показується; у базі зберігається лише його хеш.
    Обліковий запис живе в базі, тож не змінюється під час оновлення коду чи перезапуску сайту.
    """
    data, errors = validate_registration({"name": name, "email": email, "password": password, "password2": password})
    if errors:
        raise click.ClickException(" ".join(errors))
    created = models.save_admin(data["email"], data["name"], data["password"])
    click.echo(f"Адміністратора {data['email']} {'створено' if created else 'оновлено'}.")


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
    # Режим налагодження - лише локально і лише за явним бажанням: FLASK_DEBUG=1 python app.py
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
