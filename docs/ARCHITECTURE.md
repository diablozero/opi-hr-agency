# Технічна документація

Для розробників: як влаштовано застосунок, база даних, API, безпека, тести.
Інструкції для користувачів — у [USER_GUIDE.md](USER_GUIDE.md), розгортання — у [DEPLOY.md](../DEPLOY.md) і [DOCKER.md](../DOCKER.md).

## Технології і чому саме вони

| Шар | Технологія | Обґрунтування |
|---|---|---|
| Серверна частина | Python 3.13, Flask 3.1 | невеликий фреймворк: маршрути, шаблони, сесії без зайвої «магії»; легко пояснити кожен рядок |
| Шаблони | Jinja2 | автоматичне екранування HTML (захист від XSS), макроси для повторюваних елементів |
| Стилі | Tailwind CSS 4 (CDN) | утилітарні класи, адаптивність без власного CSS-фреймворку; CDN — без збирання фронтенду |
| Клієнтська логіка | JavaScript без фреймворків | сторінок небагато, React/Vue додали б збирання й залежності без потреби |
| База даних | SQLite | один файл, не потрібен окремий сервер; для навантаження невеликого агентства достатньо |
| API-документація | flasgger (Swagger UI) | опис ендпоінтів у docstring поруч із кодом, інтерактивна перевірка на `/apidocs/` |
| Тести | pytest, pytest-cov | фікстури з тимчасовою базою, параметризація, звіт покриття |
| Якість коду | ruff | лінтер PEP 8 і типових помилок, запускається в CI |
| Контейнери | Docker, Docker Compose, Nginx, gunicorn | однакове середовище на будь-якому комп'ютері (лабораторна 08) |
| Розгортання | PythonAnywhere | Flask + SQLite без змін у коді, база зберігається між перезапусками |
| CI | GitHub Actions | лінтер і тести на кожен push і Pull Request |

Розглянуті альтернативи: **Django** — більше готового (адмінка, ORM), але й більше прихованої логіки, а мета курсу — розуміти, як усе працює; **PostgreSQL** — потрібен для кількох серверів і високої конкуренції записів, тут зайвий; **SQLAlchemy** — зручна ORM, але «чистий» SQL з параметрами наочніший для навчання.

## Архітектура

```mermaid
graph TB
    U[Браузер] -->|HTML-сторінки, форми| P
    U -->|fetch, JSON| API
    EXT[Postman, інші клієнти] -->|JSON, X-API-Key| API

    subgraph Flask["Flask-застосунок (app.py)"]
        SEC[security.py<br/>CSRF, rate limiting,<br/>заголовки]
        P[Сторінки: pages, catalog,<br/>vacancies, feedback, auth, admin]
        API[REST API: api_v1, api_v2]
        V[validators.py<br/>перевірка даних]
        M[models.py<br/>SQL-запити, міграція]
        T[templates/ Jinja2]
    end

    SEC -.перед кожним запитом.-> P & API
    P --> V & M & T
    API --> V & M
    M --> DB[(SQLite<br/>db.sqlite)]
    T --> S[static/js: site.js, api-demo.js]
```

Шари не перемішуються: **маршрути** (`routes/`) приймають запит і вирішують, що показати; **validators.py** перевіряє дані й не залежить від Flask; **models.py** — єдине місце з SQL. Завдяки цьому валідацію і роботу з базою можна тестувати окремо від вебчастини.

| Файл / каталог | Відповідальність |
|---|---|
| `app.py` | створення застосунку, конфігурація зі змінних середовища, реєстрація blueprint, обробники помилок, `/health` |
| `security.py` | CSRF-токени, обмеження частоти, заголовки безпеки, безпечний конвертер `<int:...>` |
| `models.py` | схема таблиць, міграція, усі запити до бази, статистика |
| `validators.py` | перевірка даних форм і JSON, повертає `(очищені дані, помилки)` |
| `routes/pages.py` | головна, «Про нас», контакти, демонстрація API |
| `routes/catalog.py` | послуги, заявка (кошик у сесії), оформлення замовлення |
| `routes/vacancies.py` | список вакансій (фільтри, сортування, сторінки), сторінка вакансії, резюме |
| `routes/feedback.py` | відгуки (AJAX) |
| `routes/auth.py` | вхід, реєстрація, вихід, кабінет клієнта, декоратори ролей |
| `routes/admin.py` | адмін-панель: CRUD, статистика, експорт CSV |
| `routes/api_v1.py`, `api_v2.py`, `api_common.py` | REST API |
| `swagger_config.py` | схеми даних для Swagger |
| `seed_data.py` | демонстраційні дані |
| `tools/backup_db.py` | резервна копія бази |
| `deploy/pythonanywhere_wsgi.py` | точка входу для PythonAnywhere |

### Шлях запиту

1. `security.csrf_protect` перевіряє токен у POST-формі, `security.api_rate_limit` — частоту записів у API.
2. `auth.load_user` кладе поточного користувача в `g.user`.
3. Маршрут перевіряє права (`@login_required`, `@admin_required`, `@api_key_required`), валідує дані, звертається до `models`.
4. Відповідь — HTML-шаблон або JSON; `security_headers` додає заголовки безпеки.

## База даних

```mermaid
erDiagram
    users ||--o{ orders : "оформлює"
    orders ||--|{ order_items : "містить"
    services ||--o{ order_items : "входить у"
    vacancies ||--o{ candidates : "відгуки"
    candidates ||--o{ candidate_history : "етапи"

    users {
        int id PK
        text email UK
        text name
        text password_hash
        text role "admin | client"
        text created_at
    }
    services {
        int id PK
        text name
        text description
        real price "CHECK >= 0"
        text icon
    }
    orders {
        int id PK
        int user_id FK "SET NULL"
        text company
        text email
        text phone
        text comment
        real total_price
        text status
        text date
    }
    order_items {
        int id PK
        int order_id FK "CASCADE"
        int service_id FK "RESTRICT"
        int quantity "CHECK > 0"
        real unit_price "ціна на момент замовлення"
    }
    vacancies {
        int id PK
        text title
        text company
        text city
        int salary_min
        int salary_max "CHECK >= salary_min"
        text employment
        int is_active
        text description "лаб. 09"
    }
    candidates {
        int id PK
        text full_name
        text email
        text phone
        text position
        int experience
        int expected_salary
        int vacancy_id FK "SET NULL"
        text status
        text notes
        text created_at
    }
    candidate_history {
        int id PK
        int candidate_id FK "CASCADE"
        text old_status
        text new_status
        text note
        text changed_at
    }
    feedback {
        int id PK
        text name
        text email
        text message
        text created_at
    }
```

Рішення щодо зв'язків:

- `order_items.service_id` — **RESTRICT**: послугу, яка є в замовленнях, видалити не можна, інакше історія замовлень зіпсується;
- `order_items.unit_price` фіксує ціну в момент замовлення: зміна ціни послуги не змінює старих сум;
- `candidates.vacancy_id` — **SET NULL**: якщо вакансію закрито й видалено, кандидат лишається в базі;
- `candidate_history` — **CASCADE**: історія не має сенсу без кандидата;
- **індекси** (лаб. 09): `vacancies(is_active, city)`, `candidates(status)`, `candidates(vacancy_id)`, `orders(user_id)`, `order_items(order_id)`, `candidate_history(candidate_id)` — поля фільтрів і з'єднань.

**Міграція.** `models.migrate()` під час запуску перевіряє `PRAGMA table_info` і додає нові стовпці (`vacancies.description`) до бази, створеної старішою версією, без втрати даних. Нові таблиці й індекси створює `CREATE ... IF NOT EXISTS`.

**Пошук кирилицею.** Вбудований `LIKE` у SQLite не враховує регістр лише для латиниці, тому зареєстровано функцію `lower_text` (Python `str.lower`). Символи `%` і `_` у пошуковому рядку екрануються (`ESCAPE '\'`), щоб шукалися буквально.

## REST API

Повна інтерактивна документація — `/apidocs/`, колекція Postman — `postman/postman_collection.json`.
🔑 — потрібен заголовок `X-API-Key` або вхід адміністратора.

| Метод | Адреса | Опис |
|---|---|---|
| GET | `/api/v1/services` | список послуг |
| GET | `/api/v1/services/{id}` | одна послуга |
| POST 🔑 | `/api/v1/services` | створити послугу |
| PUT 🔑 | `/api/v1/services/{id}` | замінити послугу |
| DELETE 🔑 | `/api/v1/services/{id}` | видалити (409, якщо є в замовленнях) |
| GET | `/api/v1/vacancies?q=&city=&min_salary=` | активні вакансії з фільтрами |
| GET | `/api/v1/vacancies/{id}` | одна вакансія |
| POST 🔑 | `/api/v1/vacancies` | створити вакансію (з `description`) |
| PATCH 🔑 | `/api/v1/vacancies/{id}` | змінити окремі поля |
| DELETE 🔑 | `/api/v1/vacancies/{id}` | видалити |
| POST | `/api/v1/candidates` | надіслати резюме |
| GET 🔑 | `/api/v1/candidates?q=&status=` | кандидати |
| PATCH 🔑 | `/api/v1/candidates/{id}` | змінити статус і нотатки (пишеться в історію) |
| POST | `/api/v1/orders` | замовити послуги |
| GET 🔑 | `/api/v1/orders`, `/api/v1/orders/{id}` | замовлення |
| PATCH 🔑 | `/api/v1/orders/{id}` | змінити статус |
| GET, POST | `/api/v1/feedback` | відгуки |
| GET | `/api/v2/vacancies?q=&city=&min_salary=&sort=&page=&per_page=` | вакансії в конверті з пагінацією; `sort` — лаб. 09 |
| GET | `/api/v2/vacancies/{id}`, `/api/v2/services` | версія 2 для читання |

Приклад: `GET /api/v2/vacancies?city=Ковель&per_page=1`

```json
{
  "data": [{
    "id": 4, "title": "Диспетчер логістики", "company": "Логістична компанія", "city": "Ковель",
    "employment": "змінний графік",
    "description": "Планування маршрутів, контроль водіїв і документів на вантаж.\n...",
    "salary": {"min": 24000, "max": 24000, "currency": "UAH"},
    "links": {"self": "/api/v2/vacancies/4", "page": "/vacancies/4", "apply": "/vacancies/4/apply"}
  }],
  "meta": {"page": 1, "per_page": 1, "total": 1, "pages": 1}
}
```

Помилки мають однаковий формат: `POST /api/v1/candidates` з неповними даними → `400`

```json
{"error": "Некоректні дані кандидата",
 "details": ["Вкажіть прізвище та ім'я.", "Вкажіть коректний email.", "..."]}
```

Коди відповідей: `200`, `201` (+ заголовок `Location`), `204`, `400`, `401`, `404`, `405`, `409`, `429` (+ `Retry-After`).

## Безпека

| Загроза | Захист |
|---|---|
| SQL-ін'єкції | лише параметризовані запити (`?`); назви стовпців для сортування — з білого списку `VACANCY_SORTS` |
| XSS | автоекранування Jinja2; у JavaScript — `textContent`, а не `innerHTML`; текст підтвердження видалення — в атрибуті `data-confirm`, не всередині коду |
| CSRF | токен у кожній POST-формі (`csrf_field()`), перевірка `hmac.compare_digest`; cookie сесії `SameSite=Lax` |
| Підбір пароля | 5 невдалих спроб входу за 5 хв з однієї адреси → `429` |
| Масові записи | API: 30 змін за хвилину; резюме й відгуки: 10 за 10 хв |
| Крадіжка паролів з бази | лише хеші (werkzeug, PBKDF2 / scrypt) |
| Переадресація на чужий сайт | `safe_next` пропускає лише шляхи цього сайту (без `//` і `\`) |
| Розкриття деталей помилок | сторінки 400/404/429/500 без технічних подробиць; `debug` вимкнено за замовчуванням |
| CSV-ін'єкція в Excel | клітинки, що починаються з `= + - @`, експортуються з апострофом (крім телефонів) |
| Секрети в репозиторії | ключі лише в змінних середовища (`.env` у `.gitignore`), у production без `SECRET_KEY` контейнер не стартує |
| Clickjacking, MIME-sniffing | заголовки `X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` |
| Перехоплення сесії | `HttpOnly`; на HTTPS — `SESSION_COOKIE_SECURE=1` |

Обмеження: лічильник частоти зберігається в пам'яті процесу. Для кількох серверів знадобилося б спільне сховище (Redis).

## Продуктивність

- індекси для полів фільтрів і з'єднань;
- пагінація списку вакансій (5 на сторінці) і API v2;
- статичні файли кешуються браузером на добу (`SEND_FILE_MAX_AGE_DEFAULT`), у Docker їх віддає Nginx з кешем на 7 днів;
- `site.js` підключено з `defer` — не блокує відображення сторінки;
- діаграми статистики — на CSS, без бібліотек графіків;
- статистика рахується агрегатними запитами SQL (`COUNT`, `AVG`, `SUM ... GROUP BY`), а не в Python.

## Розробка

```bash
pip install -r requirements-dev.txt     # залежності застосунку + pytest, coverage, ruff
ruff check .                            # стиль і типові помилки
pytest --cov --cov-report=term-missing  # тести й покриття
FLASK_DEBUG=1 flask --app app run       # сервер розробки з автоперезапуском
```

Правила:

- новий SQL — лише в `models.py` і лише з параметрами;
- нові дані форм — через функцію в `validators.py`, яка повертає `(дані, помилки)`;
- кожна POST-форма містить `{{ csrf_field() }}`;
- зміна схеми бази — через `CREATE ... IF NOT EXISTS` або `models.migrate()`, щоб робочі бази оновлювалися без втрати даних;
- кожна виправлена помилка отримує регресійний тест (`tests/test_lab09.py`).

Тести — [TESTING.md](../TESTING.md): 220 тестів, покриття 97%.
