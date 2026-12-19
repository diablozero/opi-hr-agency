"""Тести механізмів безпеки (лабораторна 09): CSRF, обмеження частоти, заголовки, переадресація."""
import re

import pytest

from routes.auth import safe_next
from security import RateLimiter


def text(response) -> str:
    return response.get_data(as_text=True)


@pytest.fixture
def csrf_app(app):
    app.config.update(CSRF_ENABLED=True)
    yield app
    app.config.update(CSRF_ENABLED=False)


@pytest.fixture
def limited_app(app):
    app.config.update(RATELIMIT_ENABLED=True)
    yield app
    app.config.update(RATELIMIT_ENABLED=False)


def get_token(client, url="/login") -> str:
    return re.search(r'name="csrf_token" value="([^"]+)"', text(client.get(url))).group(1)


# ------------------------------------------------------------------ CSRF

def test_form_without_csrf_token_rejected(csrf_app, client, sample_data):
    r = client.post("/login", data={"email": "admin@test.example", "password": "admin-password"})
    assert r.status_code == 400 and "Сторінка застаріла" in text(r)


def test_form_with_wrong_token_rejected(csrf_app, client, sample_data):
    get_token(client)
    r = client.post("/login", data={"email": "admin@test.example", "password": "admin-password", "csrf_token": "x"})
    assert r.status_code == 400


def test_form_with_csrf_token_accepted(csrf_app, client, sample_data):
    token = get_token(client)
    r = client.post("/login", data={"email": "admin@test.example", "password": "admin-password", "csrf_token": token})
    assert r.status_code == 302


def test_every_post_form_has_csrf_field(csrf_app, client, sample_data):
    client.post("/cart/add/%d" % sample_data["selection"], data={"csrf_token": get_token(client, "/services")})
    for url in ["/login", "/register", "/services", "/cart", "/apply", "/feedback"]:
        page = text(client.get(url))
        forms = re.findall(r"<form[^>]*>", page)
        post_forms = [f for f in forms if 'method="post"' in f or 'id="feedbackForm"' in f]
        assert post_forms, url
        assert page.count('name="csrf_token"') >= len(post_forms), url


def test_ajax_feedback_without_token_gets_json_error(csrf_app, client):
    r = client.post("/feedback", data={"name": "Тест", "email": "t@example.com", "message": "Текст відгуку"},
                    headers={"Accept": "application/json"})
    assert r.status_code == 400 and "error" in r.get_json()


def test_api_not_affected_by_csrf(csrf_app, client, auth_headers):
    payload = {"name": "Тест", "email": "t@example.com", "message": "Текст відгуку для API"}
    assert client.post("/api/v1/feedback", json=payload).status_code == 201


# --------------------------------------------------------- rate limiting

def test_rate_limiter_window():
    limiter = RateLimiter()
    assert [limiter.hit("k", 3, 60) for _ in range(3)] == [0, 0, 0]
    assert limiter.hit("k", 3, 60) > 0                      # четверта подія за хвилину - чекати
    assert limiter.hit("other", 3, 60) == 0                 # інший ключ рахується окремо
    limiter.reset("k")
    assert limiter.hit("k", 3, 60) == 0


def test_login_blocked_after_failed_attempts(limited_app, client, sample_data):
    for _ in range(5):
        assert client.post("/login", data={"email": "admin@test.example", "password": "wrong"}).status_code == 200
    r = client.post("/login", data={"email": "admin@test.example", "password": "admin-password"})
    assert r.status_code == 429 and "Забагато невдалих спроб" in text(r)


def test_successful_login_resets_counter(limited_app, client, sample_data):
    for _ in range(4):
        client.post("/login", data={"email": "admin@test.example", "password": "wrong"})
    assert client.post("/login", data={"email": "admin@test.example", "password": "admin-password"}).status_code == 302
    client.post("/logout")
    for _ in range(4):                                       # лічильник обнулено - знову 4 спроби без блокування
        assert client.post("/login", data={"email": "admin@test.example", "password": "wrong"}).status_code == 200


def test_api_write_rate_limit(limited_app, client, auth_headers):
    payload = {"name": "Т", "email": "t@example.com", "message": "Текст відгуку"}
    codes = [client.post("/api/v1/feedback", json=payload).status_code for _ in range(31)]
    assert codes[:30] == [201] * 30 and codes[30] == 429
    r = client.post("/api/v1/feedback", json=payload)
    assert "Retry-After" in r.headers and "error" in r.get_json()
    assert client.get("/api/v1/feedback").status_code == 200   # читання не обмежене


# ------------------------------------------------------- заголовки й cookie

def test_security_headers(client):
    r = client.get("/")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert "Referrer-Policy" in r.headers


def test_session_cookie_flags(client, sample_data):
    r = client.post("/login", data={"email": "admin@test.example", "password": "admin-password"})
    cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


# ----------------------------------------------------- безпечна переадресація

@pytest.mark.parametrize("target, safe", [
    ("/admin/", True), ("/my/orders?x=1", True),
    ("//evil.com", False), ("https://evil.com", False), ("/\\evil.com", False), ("/\\/evil.com", False),
])
def test_safe_next(app, target, safe):
    with app.test_request_context():
        assert (safe_next(target) == target) is safe


def test_error_pages_have_no_technical_details(app, client, monkeypatch):
    def broken():
        raise RuntimeError("секретна деталь")
    monkeypatch.setattr("models.get_services", broken)     # імітуємо збій бази на сторінці послуг
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    r = client.get("/services")
    assert r.status_code == 500 and "секретна деталь" not in text(r) and "Щось пішло не так" in text(r)


# ------------------------------------------------- власний адміністратор (flask create-admin)

def test_create_admin_command_creates_and_updates(app, client):
    runner = app.test_cli_runner()
    r = runner.invoke(args=["create-admin", "--email", "Me@Example.com", "--name", "Павло", "--password", "my-own-pass-1"])
    assert r.exit_code == 0 and "створено" in r.output
    assert client.post("/login", data={"email": "me@example.com", "password": "my-own-pass-1"}).status_code == 302
    client.post("/logout")
    r = runner.invoke(args=["create-admin", "--email", "me@example.com", "--name", "Павло", "--password", "new-pass-2222"])
    assert r.exit_code == 0 and "оновлено" in r.output
    assert client.post("/login", data={"email": "me@example.com", "password": "my-own-pass-1"}).status_code == 200
    assert client.post("/login", data={"email": "me@example.com", "password": "new-pass-2222"}).status_code == 302


def test_create_admin_promotes_client(app, sample_data):
    import models
    with app.app_context():
        models.create_user("c@example.com", "Клієнт", "client-pass-1")
    r = app.test_cli_runner().invoke(args=["create-admin", "--email", "c@example.com", "--name", "К", "--password", "admin-pass-1"])
    assert r.exit_code == 0
    with app.app_context():
        assert models.check_login("c@example.com", "admin-pass-1")["role"] == "admin"


@pytest.mark.parametrize("email, password", [("not-an-email", "long-password"), ("a@example.com", "short")])
def test_create_admin_rejects_bad_input(app, email, password):
    r = app.test_cli_runner().invoke(args=["create-admin", "--email", email, "--name", "А", "--password", password])
    assert r.exit_code != 0
