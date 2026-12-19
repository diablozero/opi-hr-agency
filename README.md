# Кадрове агентство «Крок»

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

Застосунок буде доступний за адресою http://127.0.0.1:5000.

Тестові облікові записи (створює `seed_data.py`, лише для розробки):

| Роль | Email | Пароль |
|---|---|---|
| адміністратор | `admin@krok.example` | `admin-krok-2026` (можна змінити змінною `ADMIN_PASSWORD`) |
| клієнт | `client@krok.example` | `client-krok-2026` |

## Лабораторні роботи

| № | Тема | Стан проєкту | Звіт |
|---|---|---|---|
| 03 | Базовий вебпроєкт | [`lab-03`](../../tree/lab-03) | [lab03-report-danyliuk.md](lab-reports/lab03-report-danyliuk.md) |
| 04 | База даних SQLite | [`lab-04`](../../tree/lab-04) | [lab04-report-danyliuk.md](lab-reports/lab04-report-danyliuk.md) |
