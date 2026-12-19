"""Unit тести функцій бази даних (models.py) на тимчасовій базі."""
import sqlite3

import pytest

import models


def test_order_total_uses_prices_and_quantities(app, sample_data):
    # Arrange
    with app.app_context():
        services = models.get_services_by_ids([sample_data["selection"], sample_data["assessment"]])
        cart = {sample_data["selection"]: 2, sample_data["assessment"]: 3}
        # Act
        total = models.order_total(services, cart)
    # Assert: 2 * 15000 + 3 * 2500
    assert total == 37500


def test_create_order_saves_price_at_order_time(app, sample_data):
    with app.app_context():
        order_id = models.create_order("ТОВ", "a@b.ua", "+380501112233", "", {sample_data["selection"]: 1})
        models.update_service(sample_data["selection"], "Підбір персоналу", "", 99999, "🔍")   # ціна змінилася
        order, items = models.get_order_details(order_id)
    assert order["total_price"] == 15000
    assert items[0]["unit_price"] == 15000


def test_empty_order_is_error(app):
    with app.app_context(), pytest.raises(ValueError):
        models.create_order("ТОВ", "a@b.ua", "+380501112233", "", {})


def test_service_in_order_cannot_be_deleted(app, sample_data):
    with app.app_context():
        models.create_order("ТОВ", "a@b.ua", "+380501112233", "", {sample_data["selection"]: 1})
        with pytest.raises(sqlite3.IntegrityError):
            models.delete_service(sample_data["selection"])


def test_deleting_vacancy_keeps_candidate(app, sample_data):
    with app.app_context():
        candidate_id = models.add_candidate("Іваненко Іван", "i@b.ua", "+380501112233", "Бухгалтер", 4, 27000,
                                            sample_data["accountant"])
        models.delete_vacancy(sample_data["accountant"])
        candidate = models.get_candidate(candidate_id)
    assert candidate is not None
    assert candidate["vacancy_id"] is None          # ON DELETE SET NULL


def test_password_is_hashed_and_checked(app):
    with app.app_context():
        models.create_user("User@Test.example", "Тест", "secret-password")
        stored = models.get_db().execute("SELECT password_hash FROM users").fetchone()[0]
        assert "secret-password" not in stored
        assert models.check_login("user@test.example", "secret-password") is not None   # email без урахування регістру
        assert models.check_login("user@test.example", "wrong") is None


def test_duplicate_email_is_rejected(app):
    with app.app_context():
        models.create_user("a@b.ua", "Перший", "password1")
        with pytest.raises(sqlite3.IntegrityError):
            models.create_user("a@b.ua", "Другий", "password2")


@pytest.mark.parametrize("query, city, min_salary, expected", [
    ("", "", 0, 2), ("бух", "", 0, 1), ("БУХ", "", 0, 1), ("python", "", 0, 1), ("it-комп", "", 0, 1), ("", "Рівне", 0, 1), ("", "", 50000, 1), ("", "", 70000, 0),
])
def test_search_vacancies(app, sample_data, query, city, min_salary, expected):
    with app.app_context():
        assert len(models.search_vacancies(query, city, min_salary)) == expected


def test_unknown_order_status_is_error(app, sample_data):
    with app.app_context():
        order_id = models.create_order("ТОВ", "a@b.ua", "+380501112233", "", {sample_data["selection"]: 1})
        with pytest.raises(ValueError):
            models.update_order_status(order_id, "Невідомий")
