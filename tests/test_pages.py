"""Integration тести сторінок сайту: доступність, ролі, оформлення замовлення."""
import pytest


@pytest.mark.parametrize("url", ["/", "/services", "/vacancies", "/about", "/contacts", "/feedback", "/cart",
                                 "/login", "/register", "/apply", "/api-demo", "/apidocs/"])
def test_public_pages_open(client, url):
    assert client.get(url).status_code == 200


def test_unknown_page_returns_html_404(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert "Такої сторінки немає" in response.get_data(as_text=True)


def test_admin_panel_redirects_guest_to_login(client):
    response = client.get("/admin/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_client_cannot_open_admin_panel(client):
    client.post("/register", data={"name": "ТОВ", "email": "c@b.ua", "password": "password1", "password2": "password1"})
    response = client.get("/admin/", follow_redirects=True)
    assert "лише адміністратору" in response.get_data(as_text=True)


def test_login_does_not_redirect_to_other_site(client, sample_data):
    response = client.post("/login?next=//evil.example",
                           data={"email": "admin@test.example", "password": "admin-password"})
    assert response.headers["Location"] == "/"


def test_checkout_creates_order_in_client_history(client, sample_data):
    # Arrange: клієнт зареєструвався і додав послугу до заявки
    client.post("/register", data={"name": "ТОВ «Тест»", "email": "c@b.ua", "password": "password1", "password2": "password1"})
    client.post(f"/cart/add/{sample_data['selection']}")
    # Act
    client.post("/checkout", data={"company": "ТОВ «Тест»", "email": "c@b.ua", "phone": "+380501112233"})
    history = client.get("/my/orders").get_data(as_text=True)
    # Assert
    assert "Замовлення №1" in history
    assert "Підбір персоналу" in history


def test_feedback_form_validation(client):
    bad = client.post("/feedback", data={"name": "", "email": "x", "message": ""})
    good = client.post("/feedback", data={"name": "Ольга", "email": "o@b.ua", "message": "Дякуємо!"})
    assert bad.status_code == 400
    assert good.status_code == 200


def test_resume_form(client, sample_data):
    url = f"/vacancies/{sample_data['accountant']}/apply"
    bad = client.post(url, data={"full_name": "Іван"})
    good = client.post(url, data={"full_name": "Іваненко Іван", "email": "i@b.ua", "phone": "+380501112233",
                                  "position": "Бухгалтер", "experience": "4", "expected_salary": "27000"},
                       follow_redirects=True)
    assert "Вкажіть прізвище та ім" in bad.get_data(as_text=True)    # апостроф у HTML екранується
    assert "Резюме отримано" in good.get_data(as_text=True)


def test_cart_update_and_empty_checkout(client, sample_data):
    client.post(f"/cart/add/{sample_data['selection']}")
    client.post(f"/cart/update/{sample_data['selection']}", data={"quantity": "3"})
    assert "45 000 грн" in client.get("/cart").get_data(as_text=True)
    client.post(f"/cart/update/{sample_data['selection']}", data={"quantity": "0"})
    r = client.post("/checkout", data={"company": "ТОВ", "email": "a@b.ua", "phone": "+380501112233"}, follow_redirects=True)
    assert "Заявка порожня" in r.get_data(as_text=True)


def test_wrong_password_and_logout(client, sample_data):
    r = client.post("/login", data={"email": "admin@test.example", "password": "wrong"})
    assert "Неправильний email або пароль" in r.get_data(as_text=True)
    client.post("/login", data={"email": "admin@test.example", "password": "admin-password"})
    r = client.post("/logout", follow_redirects=True)
    assert "Ви вийшли" in r.get_data(as_text=True)
