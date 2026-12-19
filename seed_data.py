"""Наповнює базу тестовими даними. Запуск: python seed_data.py

Якщо послуги в базі вже є, нічого не робить. Облікові записи - лише для розробки:
пароль адміністратора можна задати змінною середовища ADMIN_PASSWORD.
"""
import os

import models
from app import app

ADMIN_EMAIL = "admin@krok.example"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin-krok-2026")
CLIENT_EMAIL = "client@krok.example"
CLIENT_PASSWORD = "client-krok-2026"

SERVICES = [
    ("🔍", "Підбір персоналу", "Шукаємо кандидатів під вашу вакансію: від профілю посади до виходу людини на роботу.", 15000),
    ("⭐", "Пошук керівників", "Executive search: прямий пошук керівників середньої та вищої ланки.", 40000),
    ("📋", "Оцінка кандидатів", "Структуроване інтерв'ю, тестові завдання, перевірка рекомендацій.", 2500),
    ("🧾", "Кадровий аутсорсинг", "Ведемо кадрове діловодство: прийом, звільнення, відпустки, звітність. Ціна за місяць.", 6000),
]

VACANCIES = [
    ("Python-розробник", "IT-компанія", "Луцьк", 45000, 60000, "повна зайнятість"),
    ("Бухгалтер", "Виробниче підприємство", "Луцьк", 26000, 30000, "повна зайнятість"),
    ("Менеджер з продажу", "Торгова мережа", "Рівне", 22000, 28000, "повна зайнятість"),
    ("Диспетчер логістики", "Логістична компанія", "Ковель", 24000, 24000, "змінний графік"),
    ("Тестувальник ПЗ", "IT-компанія", "віддалено", 30000, 38000, "віддалена робота"),
    ("Менеджер з персоналу", "Агрохолдинг", "Луцьк", 28000, 34000, "повна зайнятість"),
]

CANDIDATES = [
    ("Коваленко Андрій", "andriy.k@example.com", "+380501112233", "Python-розробник", 6, 55000, 1),
    ("Мельник Олена", "olena.m@example.com", "+380672223344", "Тестувальник ПЗ", 3, 32000, 5),
    ("Шевчук Ірина", "iryna.sh@example.com", "+380633334455", "Бухгалтер", 8, 29000, 2),
    ("Кравчук Наталія", "nataliia.k@example.com", "+380934445566", "Менеджер з продажу", 2, 24000, 3),
    ("Лисенко Олег", "oleh.l@example.com", "+380955556677", "Водій-експедитор", 1, 21000, None),
]


def seed() -> None:
    models.init_db()
    if models.get_services():
        print("У базі вже є дані - пропускаю.")
        return
    for icon, name, description, price in SERVICES:
        models.add_service(name, description, price, icon)
    for row in VACANCIES:
        models.add_vacancy(*row)
    for full_name, email, phone, position, experience, salary, vacancy_id in CANDIDATES:
        models.add_candidate(full_name, email, phone, position, experience, salary, vacancy_id)
    models.update_candidate(1, "Співбесіда", "Сильний бекенд, Flask і PostgreSQL.")
    models.update_candidate(3, "Працевлаштований", "Вийшла на роботу 01.12.")

    models.create_user(ADMIN_EMAIL, "Адміністратор", ADMIN_PASSWORD, "admin")
    client_id = models.create_user(CLIENT_EMAIL, "ТОВ «Волинь-Агро»", CLIENT_PASSWORD, "client")
    order_id = models.create_order("ТОВ «Волинь-Агро»", CLIENT_EMAIL, "+380332000000",
                                   "Потрібно 2 менеджери з персоналу до березня.", {1: 2, 3: 2}, user_id=client_id)
    models.update_order_status(order_id, "В роботі")
    models.create_order("ФОП Петренко", "petrenko@example.com", "+380501234567", "", {3: 1})

    models.add_feedback("Ольга, HR-директор", "olga@example.com", "Закрили вакансію бухгалтера за 10 днів, кандидатка вже пройшла випробувальний строк.")
    models.add_feedback("Максим", "max@example.com", "Допомогли знайти роботу тестувальником без досвіду в ІТ. Дякую за підтримку!")
    print("Тестові дані додано.")
    # Пароль, заданий через ADMIN_PASSWORD, не виводимо: журнали контейнера бачать усі, хто має доступ до Docker
    shown = "(з ADMIN_PASSWORD)" if "ADMIN_PASSWORD" in os.environ else ADMIN_PASSWORD
    print(f"Адміністратор: {ADMIN_EMAIL} / {shown}")
    print(f"Клієнт:        {CLIENT_EMAIL} / {CLIENT_PASSWORD}")


if __name__ == "__main__":
    with app.app_context():
        seed()
