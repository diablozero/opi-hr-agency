"""Unit тести функцій перевірки даних (validators.py). Схема кожного тесту: Arrange - Act - Assert."""
import pytest

from validators import (is_email, is_phone, parse_number, validate_candidate, validate_feedback,
                        validate_order, validate_service, validate_vacancy)

VALID_CANDIDATE = {"full_name": "Іваненко Іван", "email": "ivan@example.com", "phone": "+380501112233",
                   "position": "Бухгалтер", "experience": 4, "expected_salary": 27000}
VALID_VACANCY = {"title": "Бухгалтер", "company": "Завод", "city": "Луцьк", "salary_min": 26000,
                 "salary_max": 30000, "employment": "повна зайнятість"}


# ------------------------------------------------------------- допоміжні функції

@pytest.mark.parametrize("text, expected", [
    ("42", 42.0), ("  42.5 ", 42.5), ("42,5", 42.5), (7, 7.0), ("", None), ("abc", None), (None, None),
])
def test_parse_number(text, expected):
    # Act
    result = parse_number(text)
    # Assert
    assert result == expected


@pytest.mark.parametrize("text, expected", [("10", 10), ("10.0", 10), ("10.5", None), (True, None)])
def test_parse_number_integer_rejects_fractions_and_bool(text, expected):
    assert parse_number(text, integer=True) == expected


@pytest.mark.parametrize("email", ["a@b.ua", "name.surname@company.example.com"])
def test_valid_emails(email):
    assert is_email(email)


@pytest.mark.parametrize("email", ["", "без-собачки", "a@b", "a @b.ua", "@b.ua"])
def test_invalid_emails(email):
    assert not is_email(email)


@pytest.mark.parametrize("phone, expected", [
    ("+380501112233", True), ("050 111 22 33", True), ("(050) 111-22-33", True),
    ("12345", False), ("телефон", False), ("", False),
])
def test_is_phone(phone, expected):
    assert is_phone(phone) is expected


# ------------------------------------------------------------------- відгуки

def test_valid_feedback_has_no_errors():
    # Arrange
    data = {"name": " Ольга ", "email": "olga@example.com", "message": "Дякуємо!"}
    # Act
    clean, errors = validate_feedback(data)
    # Assert
    assert errors == []
    assert clean["name"] == "Ольга"          # пробіли по краях прибрано


def test_empty_feedback_gives_three_errors():
    _, errors = validate_feedback({})
    assert len(errors) == 3


def test_too_long_feedback_is_error():
    _, errors = validate_feedback({"name": "А", "email": "a@b.ua", "message": "х" * 2001})
    assert any("завелике" in e for e in errors)


# ------------------------------------------------------------------- послуги

def test_valid_service():
    clean, errors = validate_service({"name": "Підбір", "price": "15000,50"})
    assert errors == []
    assert clean["price"] == 15000.5
    assert clean["icon"] == "📌"              # іконка за замовчуванням


@pytest.mark.parametrize("price", [0, 9.99, 1_000_000])
def test_correct_service_prices(price):
    _, errors = validate_service({"name": "Послуга", "price": price})
    assert errors == []


@pytest.mark.parametrize("price, message", [(-1, "від'ємною"), ("abc", "числом"), (1_000_001, "завелика"), (None, "числом")])
def test_wrong_service_prices(price, message):
    _, errors = validate_service({"name": "Послуга", "price": price})
    assert any(message in e for e in errors)


def test_empty_service_name_is_error():
    _, errors = validate_service({"name": "   ", "price": 100})
    assert errors == ["Вкажіть назву послуги."]


# ------------------------------------------------------------------ вакансії

def test_valid_vacancy():
    clean, errors = validate_vacancy({**VALID_VACANCY, "is_active": "on"})
    assert errors == []
    assert clean["is_active"] == 1


def test_vacancy_min_salary_greater_than_max_is_error():
    _, errors = validate_vacancy({**VALID_VACANCY, "salary_min": 50000, "salary_max": 1000})
    assert any("не може бути більшою" in e for e in errors)


def test_vacancy_equal_salaries_allowed():
    # Граничний випадок: фіксована зарплата, мінімум дорівнює максимуму
    _, errors = validate_vacancy({**VALID_VACANCY, "salary_min": 24000, "salary_max": 24000})
    assert errors == []


def test_vacancy_unknown_employment_is_error():
    _, errors = validate_vacancy({**VALID_VACANCY, "employment": "вахта"})
    assert any("тип зайнятості" in e for e in errors)


# ----------------------------------------------------------------- кандидати

def test_valid_candidate_without_vacancy():
    clean, errors = validate_candidate(VALID_CANDIDATE)
    assert errors == []
    assert clean["vacancy_id"] is None


@pytest.mark.parametrize("field, value", [
    ("full_name", "Іван"),              # лише ім'я
    ("email", "ivan"),
    ("phone", "123"),
    ("position", ""),
    ("experience", -1),
    ("experience", 61),                 # більше за межу 60 років
    ("expected_salary", "багато"),
])
def test_invalid_candidate_field(field, value):
    _, errors = validate_candidate({**VALID_CANDIDATE, field: value})
    assert len(errors) == 1


@pytest.mark.parametrize("experience", [0, 60])
def test_candidate_experience_bounds(experience):
    _, errors = validate_candidate({**VALID_CANDIDATE, "experience": experience})
    assert errors == []


# --------------------------------------------------------------- замовлення

def test_order_requires_company_email_phone():
    _, errors = validate_order({"company": "", "email": "x", "phone": "1"})
    assert len(errors) == 3


def test_order_comment_is_truncated():
    clean, errors = validate_order({"company": "ТОВ", "email": "a@b.ua", "phone": "+380501112233", "comment": "к" * 5000})
    assert errors == []
    assert len(clean["comment"]) == 1000
