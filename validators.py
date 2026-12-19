"""Перевірка даних, які надходять із форм і запитів.

Кожна функція отримує словник із даними та повертає пару (очищені дані, помилки).
Функції не залежать від Flask і бази даних, тому їх легко тестувати окремо.
"""
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[\d\s()-]{10,20}$")

MAX_SALARY = 1_000_000
MAX_EXPERIENCE = 60
MAX_DESCRIPTION = 3000
MAX_ID = 2 ** 63 - 1          # найбільше ціле, яке зберігає SQLite
EMPLOYMENT_TYPES = ["повна зайнятість", "часткова зайнятість", "віддалена робота", "змінний графік"]


def clean(data: dict, key: str) -> str:
    """Рядок з даних без зайвих пробілів (None, якщо поля немає, стає порожнім рядком)."""
    value = data.get(key)
    return str(value).strip() if value is not None else ""


def parse_number(text, integer: bool = False):
    """Перетворює текст на число (кома теж вважається десятковою); повертає None, якщо не вдалося."""
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        return int(text) if integer else float(text)
    try:
        value = float(str(text).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    if integer:
        return int(value) if value.is_integer() else None
    return value


def is_email(text: str) -> bool:
    return bool(EMAIL_RE.match(text or ""))


def is_phone(text: str) -> bool:
    return bool(PHONE_RE.match(text or "")) and sum(c.isdigit() for c in text) >= 10


def validate_feedback(data: dict):
    name, email, message = clean(data, "name"), clean(data, "email"), clean(data, "message")
    errors = []
    if not name:
        errors.append("Вкажіть ім'я.")
    if not is_email(email):
        errors.append("Вкажіть коректний email.")
    if not message:
        errors.append("Напишіть повідомлення.")
    elif len(message) > 2000:
        errors.append("Повідомлення завелике (до 2000 символів).")
    return {"name": name, "email": email, "message": message}, errors


def validate_service(data: dict):
    name, description = clean(data, "name"), clean(data, "description")
    icon = clean(data, "icon") or "📌"
    price = parse_number(data.get("price"))
    errors = []
    if not name:
        errors.append("Вкажіть назву послуги.")
    elif len(name) > 100:
        errors.append("Назва завелика (до 100 символів).")
    if price is None:
        errors.append("Ціна має бути числом.")
    elif price < 0:
        errors.append("Ціна не може бути від'ємною.")
    elif price > MAX_SALARY:
        errors.append("Ціна завелика.")
    return {"name": name, "description": description, "price": round(price or 0, 2), "icon": icon[:4]}, errors


def validate_order(data: dict):
    company, email, phone, comment = (clean(data, k) for k in ("company", "email", "phone", "comment"))
    errors = []
    if not company:
        errors.append("Вкажіть назву компанії.")
    if not is_email(email):
        errors.append("Вкажіть коректний email.")
    if not is_phone(phone):
        errors.append("Вкажіть телефон: щонайменше 10 цифр.")
    return {"company": company, "email": email, "phone": phone, "comment": comment[:1000]}, errors


def validate_vacancy(data: dict):
    title, company, city = clean(data, "title"), clean(data, "company"), clean(data, "city")
    employment = clean(data, "employment")
    salary_min = parse_number(data.get("salary_min"), integer=True)
    salary_max = parse_number(data.get("salary_max"), integer=True)
    errors = []
    if not title or not company or not city:
        errors.append("Вкажіть посаду, компанію та місто.")
    if employment not in EMPLOYMENT_TYPES:
        errors.append("Оберіть тип зайнятості зі списку.")
    if salary_min is None or salary_max is None:
        errors.append("Зарплата має бути цілим числом.")
    elif salary_min < 0 or salary_max > MAX_SALARY:
        errors.append(f"Зарплата має бути від 0 до {MAX_SALARY}.")
    elif salary_min > salary_max:
        errors.append("Мінімальна зарплата не може бути більшою за максимальну.")
    description = clean(data, "description")
    if len(description) > MAX_DESCRIPTION:
        errors.append(f"Опис вакансії - не більше {MAX_DESCRIPTION} символів.")
    active = data.get("is_active") in (True, 1, "1", "on", "true")
    return {"title": title, "company": company, "city": city, "salary_min": salary_min or 0,
            "salary_max": salary_max or 0, "employment": employment, "is_active": int(active),
            "description": description}, errors


def validate_candidate(data: dict):
    full_name, email, phone, position = (clean(data, k) for k in ("full_name", "email", "phone", "position"))
    experience = parse_number(data.get("experience"), integer=True)
    salary = parse_number(data.get("expected_salary"), integer=True)
    vacancy_id = parse_number(data.get("vacancy_id"), integer=True) if clean(data, "vacancy_id") else None
    errors = []
    if len(full_name.split()) < 2:
        errors.append("Вкажіть прізвище та ім'я.")
    if not is_email(email):
        errors.append("Вкажіть коректний email.")
    if not is_phone(phone):
        errors.append("Вкажіть телефон: щонайменше 10 цифр.")
    if not position:
        errors.append("Вкажіть бажану посаду.")
    if experience is None or not 0 <= experience <= MAX_EXPERIENCE:
        errors.append(f"Стаж - ціле число від 0 до {MAX_EXPERIENCE}.")
    if salary is None or not 0 <= salary <= MAX_SALARY:
        errors.append(f"Бажана зарплата - ціле число від 0 до {MAX_SALARY}.")
    if clean(data, "vacancy_id") and (vacancy_id is None or not 0 < vacancy_id <= MAX_ID):
        errors.append("Некоректний номер вакансії.")
        vacancy_id = None
    return {"full_name": full_name, "email": email, "phone": phone, "position": position,
            "experience": experience or 0, "expected_salary": salary or 0, "vacancy_id": vacancy_id,
            "notes": clean(data, "notes")[:1000]}, errors


def validate_registration(data: dict):
    name, email, password = clean(data, "name"), clean(data, "email").lower(), data.get("password") or ""
    errors = []
    if not name:
        errors.append("Вкажіть ім'я або назву компанії.")
    if not is_email(email):
        errors.append("Вкажіть коректний email.")
    if len(password) < 8:
        errors.append("Пароль має містити щонайменше 8 символів.")
    elif password != (data.get("password2") or ""):
        errors.append("Паролі не збігаються.")
    return {"name": name, "email": email, "password": password}, errors


def salary_filter(text) -> int:
    """Значення фільтра «зарплата від» з адреси: некоректне чи від'ємне - 0, завелике - MAX_SALARY."""
    value = parse_number(text or 0, integer=True)
    return min(max(value or 0, 0), MAX_SALARY)
