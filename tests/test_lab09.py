"""Тести нових функцій лабораторної 09 і регресійні тести виправлених помилок.

Регресійний тест відтворює помилку, яку колись знайшли, і гарантує, що вона не повернеться.
"""
import csv
import io
import sqlite3
from contextlib import closing

import pytest

import models
from validators import salary_filter, validate_candidate, validate_vacancy

HUGE = "9" * 25          # більше за найбільше ціле SQLite (2^63 - 1)


def text(response) -> str:
    return response.get_data(as_text=True)


@pytest.fixture
def admin(client, sample_data):
    client.post("/login", data={"email": "admin@test.example", "password": "admin-password"})
    return client


@pytest.fixture
def many_vacancies(app):
    """12 вакансій з різними зарплатами: 3 сторінки по 5."""
    with app.app_context():
        for i in range(12):
            models.add_vacancy(f"Вакансія {i:02}", "Компанія", "Луцьк" if i % 2 else "Рівне",
                               10000 + i * 1000, 20000 + i * 1000, "повна зайнятість")


# ------------------------------------------------- функція 1: сторінка вакансії

def test_vacancy_page_shows_description_and_similar(client, app):
    with app.app_context():
        main = models.add_vacancy("Бухгалтер", "Завод", "Луцьк", 26000, 30000, "повна зайнятість",
                                  description="Звітність.\nДосвід з 1С.")
        models.add_vacancy("Економіст", "Банк", "Луцьк", 25000, 28000, "повна зайнятість")
        models.add_vacancy("Кухар", "Кафе", "Київ", 20000, 22000, "змінний графік")
    page = text(client.get(f"/vacancies/{main}"))
    assert "Звітність." in page and "Досвід з 1С." in page          # рядки опису - окремі абзаци
    assert "Економіст" in page                                     # схожа: те саме місто
    assert "Кухар" not in page                                     # інше місто й компанія


def test_vacancy_page_escapes_html_in_description(client, app):
    with app.app_context():
        vacancy_id = models.add_vacancy("Тест", "Т", "Луцьк", 1, 2, "повна зайнятість",
                                        description="<script>alert(1)</script>")
    page = text(client.get(f"/vacancies/{vacancy_id}"))
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


@pytest.mark.parametrize("url", ["/vacancies/999", f"/vacancies/{HUGE}"])
def test_vacancy_page_unknown_404(client, url):
    assert client.get(url).status_code == 404


def test_inactive_vacancy_page_404(client, app):
    with app.app_context():
        vacancy_id = models.add_vacancy("Архів", "Т", "Луцьк", 1, 2, "повна зайнятість", is_active=0)
    assert client.get(f"/vacancies/{vacancy_id}").status_code == 404


def test_apply_from_vacancy_page_returns_to_it(client, sample_data):
    vacancy_id = sample_data["accountant"]
    form = {"full_name": "Іваненко Іван", "email": "i@example.com", "phone": "+380501112233",
            "position": "Бухгалтер", "experience": "3", "expected_salary": "27000"}
    r = client.post(f"/vacancies/{vacancy_id}/apply", data=form)
    assert r.headers["Location"].endswith(f"/vacancies/{vacancy_id}")


# ------------------------------------------------- функція 2: сортування й пагінація

def test_vacancies_paginated(client, many_vacancies):
    first = text(client.get("/vacancies"))
    assert first.count("data-vacancy=") == 5 and "сторінка 1 з 3" in first
    last = text(client.get("/vacancies?page=3"))
    assert last.count("data-vacancy=") == 2


@pytest.mark.parametrize("page", ["0", "-1", "100", "abc", HUGE])
def test_vacancies_page_out_of_range_is_clamped(client, many_vacancies, page):
    assert client.get(f"/vacancies?page={page}").status_code == 200


@pytest.mark.parametrize("sort, first_title", [
    ("salary_desc", "Вакансія 11"), ("salary_asc", "Вакансія 00"), ("newest", "Вакансія 11"), ("title", "Вакансія 00"),
])
def test_vacancies_sorting(app, many_vacancies, sort, first_title):
    with app.app_context():
        assert models.search_vacancies(sort=sort)[0]["title"] == first_title


def test_unknown_sort_falls_back_to_default(client, many_vacancies):
    assert client.get("/vacancies?sort=DROP TABLE").status_code == 200


def test_pagination_links_keep_filters(client, many_vacancies):
    page = text(client.get("/vacancies?city=Луцьк&sort=salary_asc"))
    # 6 вакансій у Луцьку -> 2 сторінки; посилання на другу зберігає місто й сортування
    assert "page=2" in page and "sort=salary_asc" in page and "city=%D0%9B" in page


def test_api_v2_sort_parameter(client, many_vacancies):
    data = client.get("/api/v2/vacancies?sort=salary_asc&per_page=1").get_json()
    assert data["data"][0]["title"] == "Вакансія 00"
    assert client.get("/api/v2/vacancies?sort=bad").status_code == 400


# ------------------------------------------------- функція 3: обрані вакансії (клієнтська частина)

def test_favorite_buttons_rendered(client, sample_data):
    page = text(client.get("/vacancies"))
    assert page.count("data-favorite=") == 2 and 'id="only-favorites"' in page
    assert "js/site.js" in page


# ------------------------------------------------- функція 4: статистика

def test_statistics_page(admin, app, sample_data):
    with app.app_context():
        cid = models.add_candidate("Шевчук Ірина", "i@example.com", "+380501112233", "Бухгалтер", 8, 29000,
                                   sample_data["accountant"])
        models.update_candidate(cid, "Працевлаштований", "")
        models.add_candidate("Мельник Олена", "o@example.com", "+380501112234", "Тестувальник", 2, 30000)
    page = text(admin.get("/admin/statistics"))
    assert "Воронка кандидатів" in page and "50 %" in page          # 1 з 2 працевлаштовано
    assert "Бухгалтер" in page                                     # найпопулярніша вакансія


def test_statistics_empty_database(admin):
    assert admin.get("/admin/statistics").status_code == 200


def test_statistics_requires_admin(client):
    assert client.get("/admin/statistics").status_code == 302


# ------------------------------------------------- функція 5: експорт CSV

def read_csv(response):
    body = response.get_data(as_text=True)
    assert body.startswith("﻿")                                # BOM для Excel
    return list(csv.reader(io.StringIO(body[1:]), delimiter=";"))


def test_export_candidates_csv(admin, app):
    with app.app_context():
        models.add_candidate("Коваленко Андрій", "a@example.com", "+380501112233", "Python-розробник", 6, 55000)
        models.add_candidate("Лисенко Олег", "o@example.com", "+380501112234", "Водій", 1, 21000)
    r = admin.get("/admin/candidates/export.csv?q=python")
    assert r.mimetype == "text/csv" and "attachment" in r.headers["Content-Disposition"]
    rows = read_csv(r)
    assert rows[0][1] == "ПІБ" and len(rows) == 2 and rows[1][1] == "Коваленко Андрій"   # фільтр застосовано
    assert rows[1][3] == "+380501112233"                            # телефон не зіпсовано


def test_export_protects_from_csv_injection(admin, app):
    with app.app_context():
        models.add_candidate("=HYPERLINK(\"http://evil\") Х", "a@example.com", "+380501112233", "@SUM(1)", 1, 1)
    rows = read_csv(admin.get("/admin/candidates/export.csv"))
    assert rows[1][1].startswith("'=") and rows[1][4].startswith("'@")


def test_export_orders_csv(admin, app, sample_data):
    with app.app_context():
        models.create_order("ТОВ «Тест»", "t@example.com", "+380501112233", "", {sample_data["selection"]: 2})
    rows = read_csv(admin.get("/admin/orders/export.csv"))
    assert rows[1][1] == "ТОВ «Тест»" and float(rows[1][4]) == 30000


@pytest.mark.parametrize("url", ["/admin/candidates/export.csv", "/admin/orders/export.csv"])
def test_export_requires_admin(client, url):
    assert client.get(url).status_code == 302


# ------------------------------------------------- функція 6: історія статусів кандидата

def test_candidate_history_records_changes(app):
    with app.app_context():
        cid = models.add_candidate("Іваненко Іван", "i@example.com", "+380501112233", "Бухгалтер", 1, 1)
        models.update_candidate(cid, "Співбесіда", "Призначено на 10:00")
        models.update_candidate(cid, "Співбесіда", "Лише нова нотатка")       # статус не змінився
        models.update_candidate(cid, "Працевлаштований", "")
        history = models.get_candidate_history(cid)
    assert [(h["old_status"], h["new_status"]) for h in history] == [
        ("Співбесіда", "Працевлаштований"), ("Новий", "Співбесіда"), (None, "Новий")]
    assert history[1]["note"] == "Призначено на 10:00"


def test_candidate_history_deleted_with_candidate(app):
    with app.app_context():
        cid = models.add_candidate("Іваненко Іван", "i@example.com", "+380501112233", "Бухгалтер", 1, 1)
        models.delete_candidate(cid)
        assert models.get_candidate_history(cid) == []           # ON DELETE CASCADE


def test_candidate_history_on_details_page(admin, app):
    with app.app_context():
        cid = models.add_candidate("Іваненко Іван", "i@example.com", "+380501112233", "Бухгалтер", 1, 1)
    admin.post(f"/admin/candidates/{cid}", data={"status": "Співбесіда", "notes": "Сильний кандидат"})
    page = text(admin.get(f"/admin/candidates/{cid}"))
    assert "Історія етапів" in page and "Резюме отримано" in page and "Сильний кандидат" in page


# ------------------------------------------------- опис вакансії: валідація, API, міграція

def test_validate_vacancy_description_limit():
    base = {"title": "Т", "company": "К", "city": "М", "salary_min": 1, "salary_max": 2,
            "employment": "повна зайнятість"}
    assert validate_vacancy({**base, "description": "x" * 3000})[1] == []
    assert validate_vacancy({**base, "description": "x" * 3001})[1]


def test_api_vacancy_description(client, auth_headers):
    payload = {"title": "Т", "company": "К", "city": "М", "salary_min": 1, "salary_max": 2,
               "employment": "повна зайнятість", "description": "Опис"}
    created = client.post("/api/v1/vacancies", json=payload, headers=auth_headers).get_json()
    assert created["description"] == "Опис"
    v2 = client.get(f"/api/v2/vacancies/{created['id']}").get_json()["data"]
    assert v2["description"] == "Опис" and v2["links"]["page"] == f"/vacancies/{created['id']}"


def test_migration_adds_description_to_old_database(tmp_path, app):
    """База, створена версією лабораторної 08 (без стовпця description), оновлюється без втрати даних."""
    old = tmp_path / "old.db"
    with closing(sqlite3.connect(old)) as db, db:
        db.execute("CREATE TABLE vacancies (id INTEGER PRIMARY KEY, title TEXT NOT NULL, company TEXT NOT NULL, "
                   "city TEXT NOT NULL, salary_min INTEGER NOT NULL, salary_max INTEGER NOT NULL, "
                   "employment TEXT NOT NULL, is_active INTEGER NOT NULL DEFAULT 1)")
        db.execute("INSERT INTO vacancies VALUES (1, 'Стара', 'К', 'М', 1, 2, 'повна зайнятість', 1)")
    app.config["DATABASE"] = str(old)
    with app.app_context():
        models.init_db()
        vacancy = models.get_vacancy(1)
    assert vacancy["title"] == "Стара" and vacancy["description"] == ""


# ------------------------------------------------- регресійні тести виправлених помилок

@pytest.mark.parametrize("query", ["%", "_", "\\"])
def test_bug_like_wildcards_are_literal(app, sample_data, query):
    """Помилка: пошук «%» чи «_» знаходив усі вакансії, бо LIKE сприймав їх як шаблон."""
    with app.app_context():
        assert models.search_vacancies(query) == []
        assert models.search_candidates(query) == []


def test_bug_like_wildcard_still_found_literally(app):
    with app.app_context():
        models.add_vacancy("Знижка 50% менеджер", "К", "М", 1, 2, "повна зайнятість")
        models.add_vacancy("Менеджер", "К", "М", 1, 2, "повна зайнятість")
        assert [v["title"] for v in models.search_vacancies("50%")] == ["Знижка 50% менеджер"]


@pytest.mark.parametrize("method, url", [
    ("GET", f"/vacancies/{HUGE}/apply"), ("GET", f"/api/v1/vacancies/{HUGE}"), ("GET", f"/api/v1/services/{HUGE}"),
    ("GET", f"/api/v2/vacancies/{HUGE}"), ("POST", f"/cart/add/{HUGE}"), ("GET", f"/admin/candidates/{HUGE}"),
])
def test_bug_huge_id_is_404_not_500(admin, method, url):
    """Помилка: id більший за 2^63 - 1 викликав OverflowError у SQLite і відповідь 500."""
    assert admin.open(url, method=method).status_code == 404


@pytest.mark.parametrize("url", [f"/vacancies?min_salary={HUGE}", f"/api/v1/vacancies?min_salary={HUGE}",
                                 f"/api/v2/vacancies?min_salary={HUGE}"])
def test_bug_huge_min_salary_not_500(client, sample_data, url):
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("raw, expected", [("", 0), (None, 0), ("abc", 0), ("-5", 0), ("25000", 25000),
                                           (HUGE, 1_000_000)])
def test_salary_filter(raw, expected):
    assert salary_filter(raw) == expected


def test_bug_huge_vacancy_id_in_candidate():
    data = {"full_name": "Іваненко Іван", "email": "i@example.com", "phone": "+380501112233", "position": "Б",
            "experience": 1, "expected_salary": 1, "vacancy_id": HUGE}
    clean, errors = validate_candidate(data)
    assert "Некоректний номер вакансії." in errors and clean["vacancy_id"] is None


def test_bug_huge_service_id_in_api_order(client, sample_data):
    order = {"company": "ТОВ", "email": "t@example.com", "phone": "+380501112233",
             "items": [{"service_id": int(HUGE), "quantity": 1}]}
    assert client.post("/api/v1/orders", json=order).status_code in (400, 401, 404)


def test_bug_delete_confirmation_not_inside_javascript(admin, app):
    """Помилка: апостроф у назві ламав confirm('...'), і запис видалявся без підтвердження."""
    with app.app_context():
        models.add_vacancy("Інженер з об'єктів", "К", "М", 1, 2, "повна зайнятість")
    page = text(admin.get("/admin/vacancies"))
    assert "onsubmit=" not in page and "data-confirm=" in page
