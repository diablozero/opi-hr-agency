"""Integration тести REST API: запити через тестовий клієнт Flask до тимчасової бази."""
import pytest

CANDIDATE = {"full_name": "Іваненко Іван", "email": "ivan@example.com", "phone": "+380501112233",
             "position": "Бухгалтер", "experience": 4, "expected_salary": 27000}


def test_get_services_empty(client):
    response = client.get("/api/v1/services")
    assert response.status_code == 200
    assert response.get_json() == []


def test_create_service_then_get(client, auth_headers):
    # Arrange
    payload = {"name": "Підбір персоналу", "price": 15000}
    # Act
    created = client.post("/api/v1/services", json=payload, headers=auth_headers)
    fetched = client.get(created.headers["Location"])
    # Assert
    assert created.status_code == 201
    assert fetched.status_code == 200
    assert fetched.get_json()["name"] == "Підбір персоналу"


def test_create_service_without_key_returns_401(client):
    response = client.post("/api/v1/services", json={"name": "Х", "price": 1})
    assert response.status_code == 401


@pytest.mark.parametrize("payload, expected_errors", [
    ({"name": "", "price": 100}, 1),
    ({"name": "Послуга", "price": -5}, 1),
    ({"name": "", "price": "abc"}, 2),
])
def test_create_invalid_service_returns_400(client, auth_headers, payload, expected_errors):
    response = client.post("/api/v1/services", json=payload, headers=auth_headers)
    assert response.status_code == 400
    assert len(response.get_json()["details"]) == expected_errors


def test_not_json_body_returns_400(client, auth_headers):
    response = client.post("/api/v1/services", data="name=Х", headers=auth_headers)
    assert response.status_code == 400


@pytest.mark.parametrize("url", ["/api/v1/services/9999", "/api/v1/vacancies/9999", "/api/v2/vacancies/9999", "/api/v1/nothing"])
def test_unknown_resource_returns_404_json(client, url):
    response = client.get(url)
    assert response.status_code == 404
    assert "error" in response.get_json()


def test_delete_service_used_in_order_returns_409(client, auth_headers, sample_data):
    order = {"company": "ТОВ", "email": "a@b.ua", "phone": "+380501112233",
             "items": [{"service_id": sample_data["selection"], "quantity": 1}]}
    assert client.post("/api/v1/orders", json=order).status_code == 201
    response = client.delete(f"/api/v1/services/{sample_data['selection']}", headers=auth_headers)
    assert response.status_code == 409


def test_create_order_counts_total_from_database(client, sample_data):
    order = {"company": "ТОВ «Тест»", "email": "hr@test.example", "phone": "+380501112233",
             "items": [{"service_id": sample_data["selection"], "quantity": 2},
                       {"service_id": sample_data["assessment"], "quantity": 1}]}
    response = client.post("/api/v1/orders", json=order)
    assert response.status_code == 201
    assert response.get_json()["total_price"] == 32500


@pytest.mark.parametrize("items", [[], [{"service_id": 9999, "quantity": 1}], [{"service_id": 1, "quantity": 0}],
                                   [{"service_id": 1, "quantity": True}], "не список"])
def test_order_with_bad_items_returns_400(client, sample_data, items):
    order = {"company": "ТОВ", "email": "a@b.ua", "phone": "+380501112233", "items": items}
    assert client.post("/api/v1/orders", json=order).status_code == 400


def test_candidate_for_vacancy(client, sample_data, auth_headers):
    response = client.post("/api/v1/candidates", json={**CANDIDATE, "vacancy_id": sample_data["accountant"]})
    assert response.status_code == 201
    assert response.get_json()["vacancy_title"] == "Бухгалтер"
    listed = client.get("/api/v1/candidates?q=іван", headers=auth_headers).get_json()   # пошук без урахування регістру
    assert len(listed) == 1


def test_candidates_list_requires_key(client):
    assert client.get("/api/v1/candidates").status_code == 401


def test_patch_vacancy_changes_only_given_field(client, sample_data, auth_headers):
    url = f"/api/v1/vacancies/{sample_data['accountant']}"
    response = client.patch(url, json={"salary_max": 35000}, headers=auth_headers)
    body = response.get_json()
    assert response.status_code == 200
    assert body["salary_max"] == 35000
    assert body["title"] == "Бухгалтер"


def test_vacancy_filter_rejects_bad_salary(client):
    assert client.get("/api/v1/vacancies?min_salary=abc").status_code == 400


def test_v2_pagination_meta(client, sample_data):
    body = client.get("/api/v2/vacancies?per_page=1&page=2").get_json()
    assert body["meta"] == {"page": 2, "per_page": 1, "total": 2, "pages": 2}
    assert body["data"][0]["salary"]["currency"] == "UAH"


@pytest.mark.parametrize("query", ["page=0", "per_page=51", "per_page=abc"])
def test_v2_bad_pagination_returns_400(client, query):
    assert client.get(f"/api/v2/vacancies?{query}").status_code == 400


def test_feedback_list_hides_email(client):
    client.post("/api/v1/feedback", json={"name": "Ольга", "email": "olga@example.com", "message": "Дякуємо!"})
    body = client.get("/api/v1/feedback").get_json()
    assert body[0]["name"] == "Ольга"
    assert "email" not in body[0]


def test_wrong_method_returns_405_json(client):
    response = client.delete("/api/v1/feedback")
    assert response.status_code == 405
    assert "error" in response.get_json()


def test_admin_session_gives_api_access(client, sample_data):
    client.post("/login", data={"email": "admin@test.example", "password": "admin-password"})
    assert client.get("/api/v1/candidates").status_code == 200


def test_health(client):
    assert client.get("/health").get_json() == {"status": "ok"}


def test_put_service_errors(client, auth_headers, sample_data):
    url = f"/api/v1/services/{sample_data['selection']}"
    assert client.put("/api/v1/services/9999", json={"name": "Х", "price": 1}, headers=auth_headers).status_code == 404
    assert client.put(url, data="x", headers=auth_headers).status_code == 400
    assert client.put(url, json={"name": "", "price": 1}, headers=auth_headers).status_code == 400
    assert client.delete("/api/v1/services/9999", headers=auth_headers).status_code == 404


def test_vacancy_create_and_delete(client, auth_headers):
    payload = {"title": "Юрист", "company": "Банк", "city": "Луцьк", "salary_min": 30000, "salary_max": 40000,
               "employment": "повна зайнятість"}
    created = client.post("/api/v1/vacancies", json=payload, headers=auth_headers)
    assert created.status_code == 201
    vacancy_url = created.headers["Location"]
    assert client.post("/api/v1/vacancies", json={**payload, "salary_min": 50000}, headers=auth_headers).status_code == 400
    assert client.post("/api/v1/vacancies", data="x", headers=auth_headers).status_code == 400
    assert client.patch(vacancy_url, json={"employment": "вахта"}, headers=auth_headers).status_code == 400
    assert client.patch(vacancy_url, data="x", headers=auth_headers).status_code == 400
    assert client.delete(vacancy_url, headers=auth_headers).status_code == 204
    assert client.delete(vacancy_url, headers=auth_headers).status_code == 404
    assert client.patch(vacancy_url, json={}, headers=auth_headers).status_code == 404


def test_candidate_errors(client, auth_headers, sample_data):
    assert client.post("/api/v1/candidates", data="x").status_code == 400
    assert client.post("/api/v1/candidates", json={**CANDIDATE, "vacancy_id": 9999}).status_code == 400
    candidate_id = client.post("/api/v1/candidates", json=CANDIDATE).get_json()["id"]
    url = f"/api/v1/candidates/{candidate_id}"
    assert client.patch("/api/v1/candidates/9999", json={"status": "Новий"}, headers=auth_headers).status_code == 404
    assert client.patch(url, data="x", headers=auth_headers).status_code == 400
    assert client.patch(url, json={"status": "???"}, headers=auth_headers).status_code == 400
    assert client.patch(url, json={"notes": "дзвінок"}, headers=auth_headers).get_json()["notes"] == "дзвінок"


def test_orders_for_admin(client, auth_headers, sample_data):
    order = {"company": "ТОВ", "email": "a@b.ua", "phone": "+380501112233",
             "items": [{"service_id": sample_data["selection"], "quantity": 1}]}
    order_url = client.post("/api/v1/orders", json=order).headers["Location"]
    assert len(client.get("/api/v1/orders", headers=auth_headers).get_json()) == 1
    assert client.get(order_url, headers=auth_headers).get_json()["items"][0]["name"] == "Підбір персоналу"
    assert client.get("/api/v1/orders/9999", headers=auth_headers).status_code == 404
    assert client.patch(order_url, json={"status": "Виконано"}, headers=auth_headers).get_json()["status"] == "Виконано"
    assert client.patch(order_url, json={"status": "???"}, headers=auth_headers).status_code == 400
    assert client.patch("/api/v1/orders/9999", json={"status": "Нове"}, headers=auth_headers).status_code == 404
    assert client.post("/api/v1/orders", data="x").status_code == 400
    assert client.post("/api/v1/orders", json={**order, "items": ["x"]}).status_code == 400


def test_feedback_api_errors(client):
    assert client.post("/api/v1/feedback", data="x").status_code == 400
    assert client.post("/api/v1/feedback", json={"name": "", "email": "x", "message": ""}).status_code == 400


def test_v2_services_and_index(client, sample_data):
    body = client.get("/api/v2/services?per_page=1").get_json()
    assert body["meta"]["total"] == 2
    assert body["data"][0]["price"]["currency"] == "UAH"
    assert client.get("/api/v2/services?page=0").status_code == 400
    assert client.get("/api/v2/vacancies?min_salary=-5").status_code == 400
    assert "v1" in client.get("/api/").get_json()["versions"]
