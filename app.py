"""
Вебзастосунок кадрового агентства «Крок».

Автор: Данилюк Павло, група ІПЗ-21.
Лабораторна 03: сторінки сайту. Лабораторна 04: база даних SQLite,
замовлення послуг, кандидати, адмін-панель, ролі користувачів.
"""
import os
from datetime import datetime

from flask import Flask, g, render_template, session

import models
from routes import admin_bp, auth_bp, catalog_bp, feedback_bp, pages_bp, vacancies_bp

app = Flask(__name__)
# Шлях до бази беремо зі змінної середовища (зручно для тестів і Docker), інакше - поруч з app.py
app.config["DATABASE"] = os.environ.get("DATABASE", os.path.join(app.root_path, "db.sqlite"))
# Ключ підписує сесію (заявка, вхід). Для робочого сайту задайте власний у змінній SECRET_KEY.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")

app.teardown_appcontext(models.close_db)

for blueprint in (pages_bp, catalog_bp, vacancies_bp, feedback_bp, auth_bp, admin_bp):
    app.register_blueprint(blueprint)

# Пункти меню: (назва маршруту, підпис)
MENU = [
    ("pages.home", "Головна"),
    ("catalog.services", "Послуги"),
    ("vacancies.vacancies", "Вакансії"),
    ("pages.about", "Про нас"),
    ("feedback.feedback", "Відгуки"),
    ("pages.contacts", "Контакти"),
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


@app.errorhandler(404)
def page_not_found(error):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True)
