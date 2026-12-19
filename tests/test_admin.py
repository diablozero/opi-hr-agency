"""Integration тести адмін-панелі: керування послугами, вакансіями, кандидатами, замовленнями й відгуками."""
import pytest

import models


@pytest.fixture
def admin(client, sample_data):
    """Клієнт, який увійшов як адміністратор."""
    client.post("/login", data={"email": "admin@test.example", "password": "admin-password"})
    return client


def text(response) -> str:
    return response.get_data(as_text=True)


@pytest.mark.parametrize("url", ["/admin/", "/admin/services", "/admin/services/new", "/admin/vacancies",
                                 "/admin/vacancies/new", "/admin/candidates", "/admin/candidates/new"])
def test_admin_pages_open(admin, url):
    assert admin.get(url).status_code == 200


@pytest.mark.parametrize("url", ["/admin/services/999/edit", "/admin/vacancies/999/edit", "/admin/candidates/999",
                                 "/admin/orders/999"])
def test_admin_unknown_record_404(admin, url):
    assert admin.get(url).status_code == 404


def test_service_create_edit_delete(admin, app):
    # Створення
    r = admin.post("/admin/services/new", data={"name": "Тренінг", "price": "5000", "description": "Для HR"}, follow_redirects=True)
    assert "збережено" in text(r)
    with app.app_context():
        service_id = [s["id"] for s in models.get_services() if s["name"] == "Тренінг"][0]
    # Редагування
    assert admin.get(f"/admin/services/{service_id}/edit").status_code == 200
    admin.post(f"/admin/services/{service_id}/edit", data={"name": "Тренінг 2", "price": "6000"})
    with app.app_context():
        assert models.get_service(service_id)["price"] == 6000
    # Видалення
    r = admin.post(f"/admin/services/{service_id}/delete", follow_redirects=True)
    assert "Послугу видалено" in text(r)


def test_service_form_shows_errors(admin):
    r = admin.post("/admin/services/new", data={"name": "", "price": "-1"})
    assert "Вкажіть назву послуги" in text(r)


def test_vacancy_create_edit_delete(admin, app):
    data = {"title": "Юрист", "company": "Банк", "city": "Луцьк", "salary_min": "30000", "salary_max": "40000",
            "employment": "повна зайнятість", "is_active": "1"}
    admin.post("/admin/vacancies/new", data=data)
    with app.app_context():
        vacancy_id = models.search_vacancies("Юрист")[0]["id"]
    admin.post(f"/admin/vacancies/{vacancy_id}/edit", data={**data, "is_active": ""})    # приховати
    with app.app_context():
        assert models.get_vacancy(vacancy_id)["is_active"] == 0
        assert models.search_vacancies("Юрист") == []                                    # прихована не показується
    assert admin.get(f"/admin/vacancies/{vacancy_id}/edit").status_code == 200
    r = admin.post(f"/admin/vacancies/{vacancy_id}/delete", follow_redirects=True)
    assert "Вакансію видалено" in text(r)


def test_vacancy_form_shows_errors(admin):
    r = admin.post("/admin/vacancies/new", data={"title": "", "salary_min": "a"})
    assert "Вкажіть посаду" in text(r)


def test_candidate_lifecycle(admin, app, sample_data):
    data = {"full_name": "Іваненко Іван", "email": "i@b.ua", "phone": "+380501112233", "position": "Бухгалтер",
            "experience": "4", "expected_salary": "27000", "vacancy_id": str(sample_data["accountant"])}
    r = admin.post("/admin/candidates/new", data=data, follow_redirects=True)
    assert "Кандидата додано" in text(r)
    with app.app_context():
        candidate_id = models.search_candidates("іван")[0]["id"]
    admin.post(f"/admin/candidates/{candidate_id}", data={"status": "Співбесіда", "notes": "дзвінок у пн"})
    with app.app_context():
        assert models.get_candidate(candidate_id)["status"] == "Співбесіда"
    r = admin.post(f"/admin/candidates/{candidate_id}", data={"status": "???"}, follow_redirects=True)
    assert "Невідомий статус" in text(r)
    assert "Іваненко" in text(admin.get("/admin/candidates?q=іван&status=Співбесіда"))
    r = admin.post(f"/admin/candidates/{candidate_id}/delete", follow_redirects=True)
    assert "Кандидата видалено" in text(r)


def test_candidate_with_unknown_vacancy_is_rejected(admin):
    data = {"full_name": "Іваненко Іван", "email": "i@b.ua", "phone": "+380501112233", "position": "Б",
            "experience": "1", "expected_salary": "1", "vacancy_id": "999"}
    assert "Обраної вакансії не існує" in text(admin.post("/admin/candidates/new", data=data))


def test_order_status_and_delete(admin, app, sample_data):
    with app.app_context():
        order_id = models.create_order("ТОВ", "a@b.ua", "+380501112233", "", {sample_data["selection"]: 1})
    assert admin.get(f"/admin/orders/{order_id}").status_code == 200
    r = admin.post(f"/admin/orders/{order_id}/status", data={"status": "Виконано"}, follow_redirects=True)
    assert "оновлено" in text(r)
    r = admin.post(f"/admin/orders/{order_id}/status", data={"status": "???"}, follow_redirects=True)
    assert "Невідомий статус" in text(r)
    r = admin.post(f"/admin/orders/{order_id}/delete", follow_redirects=True)
    assert f"Замовлення №{order_id} видалено" in text(r)


def test_feedback_delete(admin, app):
    with app.app_context():
        models.add_feedback("Ольга", "o@b.ua", "Дякуємо!")
        feedback_id = models.get_feedback()[0]["id"]
    r = admin.post(f"/admin/feedback/{feedback_id}/delete", follow_redirects=True)
    assert "Відгук видалено" in text(r)


def test_used_service_cannot_be_deleted_from_admin(admin, app, sample_data):
    with app.app_context():
        models.create_order("ТОВ", "a@b.ua", "+380501112233", "", {sample_data["selection"]: 1})
    r = admin.post(f"/admin/services/{sample_data['selection']}/delete", follow_redirects=True)
    assert "Не можна видалити послугу" in text(r)
