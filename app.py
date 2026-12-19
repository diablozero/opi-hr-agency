"""
Вебзастосунок кадрового агентства «Крок» (лабораторна робота 03).

Автор: Данилюк Павло, група ІПЗ-21.
Сторінки: Головна, Послуги, Вакансії, Про нас, Контакти.
"""
from flask import Flask, render_template

app = Flask(__name__)

# Пункти меню: (адреса-функція, назва). Порядок збігається з порядком у меню.
MENU = [
    ("home", "Головна"),
    ("services", "Послуги"),
    ("vacancies", "Вакансії"),
    ("about", "Про нас"),
    ("contacts", "Контакти"),
]

SERVICES = [
    {"icon": "🔍", "name": "Підбір персоналу", "price": "від 15 000 грн",
     "text": "Шукаємо кандидатів під вашу вакансію: від профілю посади до виходу людини на роботу."},
    {"icon": "⭐", "name": "Пошук керівників", "price": "від 40 000 грн",
     "text": "Executive search: прямий пошук керівників середньої та вищої ланки."},
    {"icon": "📋", "name": "Оцінка кандидатів", "price": "від 2 500 грн",
     "text": "Структуроване інтерв'ю, тестові завдання, перевірка рекомендацій."},
    {"icon": "🧾", "name": "Кадровий аутсорсинг", "price": "від 6 000 грн/міс",
     "text": "Ведемо кадрове діловодство: прийом, звільнення, відпустки, звітність."},
]

VACANCIES = [
    {"title": "Python-розробник", "company": "IT-компанія", "city": "Луцьк", "salary": "45 000 – 60 000 грн", "type": "повна зайнятість"},
    {"title": "Бухгалтер", "company": "Виробниче підприємство", "city": "Луцьк", "salary": "26 000 – 30 000 грн", "type": "повна зайнятість"},
    {"title": "Менеджер з продажу", "company": "Торгова мережа", "city": "Рівне", "salary": "22 000 грн + бонуси", "type": "повна зайнятість"},
    {"title": "Диспетчер логістики", "company": "Логістична компанія", "city": "Ковель", "salary": "24 000 грн", "type": "змінний графік"},
    {"title": "Тестувальник ПЗ", "company": "IT-компанія", "city": "віддалено", "salary": "30 000 – 38 000 грн", "type": "віддалена робота"},
]


@app.context_processor
def inject_menu():
    """Передає меню в усі шаблони, щоб base.html міг його показати."""
    return {"menu": MENU}


@app.route("/")
def home():
    """Головна сторінка: що робить агентство і переваги."""
    return render_template("home.html", services=SERVICES[:3])


@app.route("/services")
def services():
    """Сторінка послуг з цінами."""
    return render_template("services.html", services=SERVICES)


@app.route("/vacancies")
def vacancies():
    """Сторінка актуальних вакансій."""
    return render_template("vacancies.html", vacancies=VACANCIES)


@app.route("/about")
def about():
    """Сторінка «Про нас»."""
    return render_template("about.html")


@app.route("/contacts")
def contacts():
    """Сторінка контактів і графіка роботи."""
    return render_template("contacts.html")


@app.errorhandler(404)
def page_not_found(error):
    """Власна сторінка для неіснуючої адреси."""
    return render_template("404.html"), 404


if __name__ == "__main__":
    # debug=True лише для розробки: перезапуск після змін і детальні помилки.
    app.run(debug=True)
