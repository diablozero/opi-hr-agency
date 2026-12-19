"""Спільні fixtures: кожен тест отримує власну тимчасову базу, робоча db.sqlite не змінюється."""
import pytest

import models
from app import app as flask_app
from security import limiter

API_KEY = "test-api-key"


@pytest.fixture
def app(tmp_path):
    """Застосунок з порожньою базою в тимчасовій директорії тесту."""
    # CSRF і обмеження частоти вимкнені для більшості тестів (їх перевіряють окремі тести у test_security.py)
    flask_app.config.update(TESTING=True, DATABASE=str(tmp_path / "test.db"), API_KEY=API_KEY,
                            CSRF_ENABLED=False, RATELIMIT_ENABLED=False)
    limiter.clear()
    with flask_app.app_context():
        models.init_db()
    yield flask_app


@pytest.fixture
def client(app):
    with app.test_client() as client:
        yield client


@pytest.fixture
def auth_headers():
    """Заголовок з ключем доступу для захищених ендпоінтів."""
    return {"X-API-Key": API_KEY}


@pytest.fixture
def sample_data(app):
    """Мінімальні дані: дві послуги, дві вакансії, адміністратор. Повертає словник з id."""
    with app.app_context():
        ids = {
            "selection": models.add_service("Підбір персоналу", "Пошук кандидатів", 15000, "🔍"),
            "assessment": models.add_service("Оцінка кандидатів", "Інтерв'ю й тести", 2500, "📋"),
            "accountant": models.add_vacancy("Бухгалтер", "Завод", "Луцьк", 26000, 30000, "повна зайнятість"),
            "developer": models.add_vacancy("Python-розробник", "IT-компанія", "Рівне", 45000, 60000, "віддалена робота"),
            "admin": models.create_user("admin@test.example", "Адмін", "admin-password", "admin"),
        }
    return ids
