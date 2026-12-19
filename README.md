# Кадрове агентство «Крок»

[![tests](https://github.com/diablozero/opi-hr-agency/actions/workflows/tests.yml/badge.svg)](https://github.com/diablozero/opi-hr-agency/actions/workflows/tests.yml)

Вебзастосунок на Flask, який розробляється протягом лабораторних робіт 03–09 з дисципліни «Основи програмної інженерії».

**Автор:** Данилюк Павло, група ІПЗ-21 ([@diablozero](https://github.com/diablozero)).

## Запуск

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
python seed_data.py             # створює db.sqlite з тестовими даними
flask --app app run --debug
```

Застосунок буде доступний за адресою http://127.0.0.1:5000, документація API — http://127.0.0.1:5000/apidocs/, демонстрація API — http://127.0.0.1:5000/api-demo.

Тестові облікові записи (створює `seed_data.py`, лише для розробки):

| Роль | Email | Пароль |
|---|---|---|
| адміністратор | `admin@krok.example` | `admin-krok-2026` (можна змінити змінною `ADMIN_PASSWORD`) |
| клієнт | `client@krok.example` | `client-krok-2026` |

## Docker

```bash
cp .env.example .env    # змініть SECRET_KEY, API_KEY, ADMIN_PASSWORD
docker compose up -d --build
```

Сайт: http://localhost:8080. Докладно — у [DOCKER.md](DOCKER.md).

## Тести

```bash
pytest --cov --cov-report=term-missing
```

Опис тестів і покриття — у [TESTING.md](TESTING.md).

## REST API

- версії: `/api/v1` (CRUD) і `/api/v2` (читання з пагінацією), документація — `/apidocs/`;
- змінювання даних — із заголовком `X-API-Key` (змінна середовища `API_KEY`, для розробки `dev-api-key`);
- колекція Postman — `postman/postman_collection.json`; повний опис — у [звіті лабораторної 05](lab-reports/lab05-report-danyliuk.md).

## Лабораторні роботи

| № | Тема | Стан проєкту | Звіт |
|---|---|---|---|
| 03 | Базовий вебпроєкт | [`lab-03`](../../tree/lab-03) | [lab03-report-danyliuk.md](lab-reports/lab03-report-danyliuk.md) |
| 04 | База даних SQLite | [`lab-04`](../../tree/lab-04) | [lab04-report-danyliuk.md](lab-reports/lab04-report-danyliuk.md) |
| 05 | REST API з документацією | [`lab-05`](../../tree/lab-05) | [lab05-report-danyliuk.md](lab-reports/lab05-report-danyliuk.md) |
| 06 | Клієнтська частина для API | [`lab-06`](../../tree/lab-06) | [lab06-report-danyliuk.md](lab-reports/lab06-report-danyliuk.md) |
| 07 | Unit та integration тести | [`lab-07`](../../tree/lab-07) | [TESTING.md](TESTING.md) |
| 08 | Контейнеризація з Docker | [`lab-08`](../../tree/lab-08) | [lab08-report-danyliuk.md](lab-reports/lab08-report-danyliuk.md), [DOCKER.md](DOCKER.md) |
