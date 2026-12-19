# Звіт з лабораторної роботи 04

## Реалізація бази даних для вебпроєкту

- **Виконав:** Данилюк Павло, група ІПЗ-21 ([@diablozero](https://github.com/diablozero))
- **Склад команди:** індивідуально (за погодженням з викладачем)
- **Тема (предметна область):** кадрове агентство «Крок»
- **Репозиторій:** https://github.com/diablozero/opi-hr-agency (стан цієї лабораторної — тег [`lab-04`](https://github.com/diablozero/opi-hr-agency/tree/lab-04))
- **Рівень:** 3

## Що зроблено

### Рівень 1 (основне завдання)

Навчальний приклад «магазину» перенесено на предметну область кадрового агентства:

| Вимога | Реалізація |
|---|---|
| База SQLite | файл `db.sqlite`, схема в `models.py`, створення таблиць — `models.init_db()` під час запуску, тестові дані — `seed_data.py` |
| Таблиця відгуків, CRUD | `feedback`: додавання з форми (через `fetch`, без перезавантаження), показ на сторінці «Відгуки», перегляд і видалення в адмін-панелі |
| Адмін-панель | `/admin/`: замовлення, відгуки, зведення за статусами |
| Товари й замовлення | товари → **послуги агентства** (`services`), кошик → **заявка на послуги**, `orders` + `order_items` |
| Зв'язки між таблицями | `order_items` — проміжна таблиця «багато-до-багатьох» між `orders` і `services` |
| Статуси замовлень | Нове → В роботі → Кандидатів надіслано → Виконано / Скасовано; змінюються на сторінці замовлення |
| Керування товарами | `/admin/services`: додавання, редагування, видалення послуг |

### Рівень 2 (додаткова таблиця)

Додано таблиці **`candidates`** (кандидати, резюме) і **`vacancies`** (вакансії; у лабораторній 03 вони були записані прямо в коді):

- відвідувач надсилає резюме загалом або на конкретну вакансію (`/apply`, `/vacancies/<id>/apply`);
- в адмін-панелі (`/admin/candidates`) рекрутер переглядає кандидатів, змінює статус (Новий → Співбесіда → Запропоновано клієнту → Працевлаштований / Відмова), веде нотатки, додає кандидатів вручну й видаляє;
- вакансіями керують у `/admin/vacancies`; приховані вакансії не показуються на сайті;
- кандидат пов'язаний з вакансією зовнішнім ключем; якщо вакансію видалити, кандидат залишається в базі (`ON DELETE SET NULL`).

### Рівень 3 (дві додаткові функції)

1. **Користувачі з ролями** (таблиця `users`): адміністратор і клієнт (компанія).
   - паролі зберігаються лише як хеш (`werkzeug.security.generate_password_hash`);
   - декоратори `login_required` і `admin_required` закривають адмін-панель від гостей і клієнтів;
   - після входу переадресація лише в межах сайту (захист від переадресації на чужий сайт через `?next=`).
2. **Історія замовлень клієнта**: зареєстрована компанія бачить у кабінеті (`/my/orders`) свої замовлення з позиціями та статусами; замовлення прив'язується до клієнта через `orders.user_id`.
3. **Пошук і фільтрація** (як бонус): вакансії — за назвою або компанією, містом і мінімальною зарплатою; кандидати в адмін-панелі — за ПІБ або посадою та статусом.

## Схема бази даних

```mermaid
erDiagram
    users ||--o{ orders : "оформлює"
    orders ||--|{ order_items : "містить"
    services ||--o{ order_items : "входить у"
    vacancies ||--o{ candidates : "відгуки на"

    users {
        INTEGER id PK
        TEXT email UK
        TEXT name
        TEXT password_hash
        TEXT role "admin | client"
        TEXT created_at
    }
    services {
        INTEGER id PK
        TEXT name
        TEXT description
        REAL price "CHECK >= 0"
        TEXT icon
    }
    orders {
        INTEGER id PK
        INTEGER user_id FK "ON DELETE SET NULL"
        TEXT company
        TEXT email
        TEXT phone
        TEXT comment
        REAL total_price
        TEXT status
        TEXT date
    }
    order_items {
        INTEGER id PK
        INTEGER order_id FK "ON DELETE CASCADE"
        INTEGER service_id FK "ON DELETE RESTRICT"
        INTEGER quantity "CHECK > 0"
        REAL unit_price
    }
    vacancies {
        INTEGER id PK
        TEXT title
        TEXT company
        TEXT city
        INTEGER salary_min
        INTEGER salary_max "CHECK >= salary_min"
        TEXT employment
        INTEGER is_active
    }
    candidates {
        INTEGER id PK
        TEXT full_name
        TEXT email
        TEXT phone
        TEXT position
        INTEGER experience
        INTEGER expected_salary
        INTEGER vacancy_id FK "ON DELETE SET NULL"
        TEXT status
        TEXT notes
        TEXT created_at
    }
    feedback {
        INTEGER id PK
        TEXT name
        TEXT email
        TEXT message
        TEXT created_at
    }
```

Рішення, які варто пояснити на захисті:

- **`PRAGMA foreign_keys = ON`** — без цього SQLite ігнорує зовнішні ключі; вмикається для кожного з'єднання в `get_db()`.
- **`ON DELETE RESTRICT`** для послуг: послугу, що є в замовленнях, видалити не можна — адмін-панель показує зрозуміле повідомлення замість помилки.
- **`ON DELETE CASCADE`** для позицій: разом із замовленням видаляються його позиції.
- **`unit_price`** у `order_items` зберігає ціну на момент замовлення: зміна ціни послуги не змінює вже оформлені замовлення.
- **Ціни беруться з бази**, а не з браузера, а замовлення з позиціями записується однією транзакцією (`with db:`).
- **Параметризовані запити** (`?`) в усіх SQL — захист від SQL-ін'єкцій.
- **Перевірка даних форм** винесена в `validators.py`; кожна форма перевіряється на сервері, навіть якщо в HTML стоїть `required`.

## Структура проєкту

```
app.py            — створення застосунку, конфігурація, меню, фільтри шаблонів
models.py         — схема БД і функції доступу до даних
validators.py     — перевірка даних форм
seed_data.py      — тестові дані й облікові записи
routes/           — маршрути за розділами (Blueprint): pages, catalog, vacancies, feedback, auth, admin
templates/        — шаблони сторінок, templates/admin — адмін-панель
```

Запуск: `pip install -r requirements.txt`, `python seed_data.py`, `flask --app app run --debug`. Тестові облікові записи — у [README](../README.md).

## Особистий внесок

Усю роботу виконано самостійно в гілці `feature/lab04-database`, злитій через Pull Request:

- [`e7780d8`](https://github.com/diablozero/opi-hr-agency/commit/e7780d8c5d5bdb67e1c286205c3ede811d62d390) — feat: add SQLite schema and data access layer
- [`54c8bb6`](https://github.com/diablozero/opi-hr-agency/commit/54c8bb689568442d27671d2f6fffdfca3dbd001d) — feat: split routes into blueprints, add catalog, vacancies, auth and admin
- [`3b97f6b`](https://github.com/diablozero/opi-hr-agency/commit/3b97f6b8253afe81243778cec3c8bf4bb093ff07) — feat: add templates for request cart, vacancies search, admin panel and cabinet
- [`696a31c`](https://github.com/diablozero/opi-hr-agency/commit/696a31ce880b7161719b7e394afcf632033efb30) — chore: add seed data and test accounts
- [`380a5ae`](https://github.com/diablozero/opi-hr-agency/commit/380a5aebee2c658072884462d82e47ebe5f156aa) — docs: describe database setup and test accounts

## Скріншоти

**Послуги з бази даних, кнопка «До заявки»:**

![Послуги](img/lab04/services.jpg)

**Пошук вакансій: місто Луцьк, зарплата від 27 000 грн:**

![Фільтр вакансій](img/lab04/vacancies-filter.jpg)

**Адмін-панель: зведення за статусами і список замовлень:**

![Адмін-панель](img/lab04/admin-dashboard.jpg)

**Замовлення з позиціями (JOIN) і зміна статусу:**

![Деталі замовлення](img/lab04/admin-order.jpg)

**Кандидати в адмін-панелі (LEFT JOIN з вакансіями), пошук і фільтр:**

![Кандидати](img/lab04/admin-candidates.jpg)

## Перевірка

Усі CRUD-операції, заявку, оформлення замовлення, вхід, ролі й помилкові дані перевірено запитами через тестовий клієнт Flask: усі сторінки повертають очікувані коди (200, 302 для гостя в адмін-панелі, 404 для неіснуючої вакансії), некоректні дані відхиляються з повідомленням, послугу із замовлення видалити не можна, клієнт не потрапляє в адмін-панель.

## Труднощі та їх вирішення

- **Видалення послуги, яка є в замовленнях.** Зовнішній ключ з `ON DELETE RESTRICT` викликає `sqlite3.IntegrityError`; маршрут перехоплює помилку й показує повідомлення.
- **Захист адмін-панелі.** Щоб не перевіряти роль у кожному маршруті, написано декоратор `admin_required`.

> ⚠️ Перед здачею доповніть цей розділ своїми словами.

## Висновки

Розроблено реляційну базу даних SQLite із сімома таблицями, зв'язками «один-до-багатьох» і «багато-до-багатьох», обмеженнями `CHECK` і правилами видалення. Реалізовано CRUD-операції, адмін-панель з керуванням послугами, вакансіями, кандидатами, замовленнями й відгуками, ролі користувачів, історію замовлень і пошук.
