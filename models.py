"""Робота з базою даних SQLite: схема таблиць і функції доступу до даних.

З'єднання створюється один раз на запит, зберігається в об'єкті `g`
і закривається функцією `close_db` (реєструється в app.py).
Усі SQL-запити параметризовані: значення передаються через `?`,
а не вклеюються в рядок, тому SQL-ін'єкції неможливі.
"""
import sqlite3
from datetime import datetime

from flask import current_app, g
from werkzeug.security import check_password_hash, generate_password_hash

# Статуси замовлення послуг. Перший призначається новим замовленням.
ORDER_STATUSES = ["Нове", "В роботі", "Кандидатів надіслано", "Виконано", "Скасовано"]

# Статуси кандидата в базі агентства.
CANDIDATE_STATUSES = ["Новий", "Співбесіда", "Запропоновано клієнту", "Працевлаштований", "Відмова"]

ROLES = ["admin", "client"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin', 'client')),
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS feedback (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL,
    message    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

-- Послуги агентства (аналог «товарів» у навчальному прикладі)
CREATE TABLE IF NOT EXISTS services (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    price       REAL NOT NULL CHECK (price >= 0),
    icon        TEXT NOT NULL DEFAULT '📌'
);

-- Замовлення послуг від компаній. user_id заповнюється, якщо клієнт увійшов у кабінет.
CREATE TABLE IF NOT EXISTS orders (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER,
    company     TEXT NOT NULL,
    email       TEXT NOT NULL,
    phone       TEXT NOT NULL,
    comment     TEXT NOT NULL DEFAULT '',
    total_price REAL NOT NULL,
    status      TEXT NOT NULL,
    date        TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
);

-- Зв'язок «багато-до-багатьох» між замовленнями й послугами.
-- unit_price фіксує ціну на момент замовлення: зміна ціни послуги не псує історію.
CREATE TABLE IF NOT EXISTS order_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL,
    service_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL,
    FOREIGN KEY (order_id)   REFERENCES orders (id)   ON DELETE CASCADE,
    FOREIGN KEY (service_id) REFERENCES services (id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS vacancies (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    company    TEXT NOT NULL,
    city       TEXT NOT NULL,
    salary_min INTEGER NOT NULL CHECK (salary_min >= 0),
    salary_max INTEGER NOT NULL CHECK (salary_max >= salary_min),
    employment TEXT NOT NULL,
    is_active  INTEGER NOT NULL DEFAULT 1,
    description TEXT NOT NULL DEFAULT ''
);

-- Додаткова таблиця предметної області: кандидати (резюме).
-- vacancy_id - вакансія, на яку відгукнувся кандидат (може бути порожнім).
CREATE TABLE IF NOT EXISTS candidates (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name       TEXT NOT NULL,
    email           TEXT NOT NULL,
    phone           TEXT NOT NULL,
    position        TEXT NOT NULL,
    experience      INTEGER NOT NULL CHECK (experience >= 0),
    expected_salary INTEGER NOT NULL CHECK (expected_salary >= 0),
    vacancy_id      INTEGER,
    status          TEXT NOT NULL,
    notes           TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL,
    FOREIGN KEY (vacancy_id) REFERENCES vacancies (id) ON DELETE SET NULL
);

-- Лабораторна 09: історія змін статусу кандидата (хто й коли перевів на наступний етап)
CREATE TABLE IF NOT EXISTS candidate_history (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_id INTEGER NOT NULL,
    old_status   TEXT,
    new_status   TEXT NOT NULL,
    note         TEXT NOT NULL DEFAULT '',
    changed_at   TEXT NOT NULL,
    FOREIGN KEY (candidate_id) REFERENCES candidates (id) ON DELETE CASCADE
);

-- Індекси для полів, за якими найчастіше фільтруємо і з'єднуємо таблиці
CREATE INDEX IF NOT EXISTS idx_vacancies_active_city ON vacancies (is_active, city);
CREATE INDEX IF NOT EXISTS idx_candidates_status ON candidates (status);
CREATE INDEX IF NOT EXISTS idx_candidates_vacancy ON candidates (vacancy_id);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders (user_id);
CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items (order_id);
CREATE INDEX IF NOT EXISTS idx_history_candidate ON candidate_history (candidate_id);
"""

# Найбільше ціле, яке SQLite може зберегти (більші id одразу означають «не знайдено»)
MAX_ID = 2 ** 63 - 1

# Варіанти сортування списку вакансій: ключ у рядку адреси -> підпис і SQL
VACANCY_SORTS = {
    "salary_desc": ("Спершу з вищою зарплатою", "salary_max DESC, id DESC"),
    "salary_asc": ("Спершу з нижчою зарплатою", "salary_min ASC, id DESC"),
    "newest": ("Спершу нові", "id DESC"),
    "title": ("За назвою (А–Я)", "lower_text(title) ASC"),
}


def now() -> str:
    """Поточні дата й час у форматі, який зручно сортувати."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------- з'єднання

def get_db() -> sqlite3.Connection:
    """Повертає з'єднання для поточного запиту (створює, якщо його ще немає)."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row             # рядки читаються як row["name"]
        g.db.execute("PRAGMA foreign_keys = ON")   # SQLite за замовчуванням ігнорує FOREIGN KEY
        # Вбудований LIKE в SQLite не враховує регістр лише для латиниці («бух» не знаходить «Бухгалтер»),
        # тому для пошуку реєструємо власну функцію переведення в нижній регістр, яка знає кирилицю.
        g.db.create_function("lower_text", 1, lambda text: text.lower() if isinstance(text, str) else text,
                             deterministic=True)
    return g.db


def close_db(exception=None) -> None:
    """Закриває з'єднання наприкінці запиту."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    """Створює таблиці, якщо їх ще немає, і оновлює стару схему. Безпечно викликати повторно."""
    db = get_db()
    migrate(db)
    db.executescript(SCHEMA)


def migrate(db: sqlite3.Connection) -> None:
    """Міграція бази, створеної попередніми версіями: додає нові стовпці, не чіпаючи дані."""
    columns = {row["name"] for row in db.execute("PRAGMA table_info(vacancies)")}
    if columns and "description" not in columns:
        with db:
            db.execute("ALTER TABLE vacancies ADD COLUMN description TEXT NOT NULL DEFAULT ''")


def like_pattern(text: str) -> str:
    """Шаблон для LIKE: «%» і «_» з пошукового рядка шукаються буквально, а не як «будь-що»."""
    escaped = text.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# -------------------------------------------------------------- користувачі

def create_user(email: str, name: str, password: str, role: str = "client") -> int:
    """Створює користувача; пароль зберігається лише у вигляді хешу.

    Генерує sqlite3.IntegrityError, якщо такий email уже зареєстровано.
    """
    if role not in ROLES:
        raise ValueError(f"Невідома роль: {role}")
    db = get_db()
    with db:
        cur = db.execute(
            "INSERT INTO users (email, name, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (email.lower(), name, generate_password_hash(password), role, now()),
        )
    return cur.lastrowid


def save_admin(email: str, name: str, password: str) -> bool:
    """Створює адміністратора або, якщо email уже є, робить його адміністратором і змінює пароль.

    Повертає True, якщо користувача створено, і False, якщо оновлено наявного.
    """
    db = get_db()
    with db:
        cur = db.execute("UPDATE users SET name = ?, password_hash = ?, role = 'admin' WHERE email = ?",
                         (name, generate_password_hash(password), email.lower()))
    if cur.rowcount:
        return False
    create_user(email, name, password, "admin")
    return True


def get_user(user_id: int):
    return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def check_login(email: str, password: str):
    """Повертає користувача, якщо email і пароль правильні, інакше None."""
    user = get_db().execute("SELECT * FROM users WHERE email = ?", (email.lower(),)).fetchone()
    if user and check_password_hash(user["password_hash"], password):
        return user
    return None


# ------------------------------------------------------------------ відгуки

def add_feedback(name: str, email: str, message: str) -> None:
    db = get_db()
    with db:  # commit при успіху, rollback при помилці
        db.execute(
            "INSERT INTO feedback (name, email, message, created_at) VALUES (?, ?, ?, ?)",
            (name, email, message, now()),
        )


def get_feedback():
    return get_db().execute("SELECT * FROM feedback ORDER BY id DESC").fetchall()


def delete_feedback(feedback_id: int) -> None:
    db = get_db()
    with db:
        db.execute("DELETE FROM feedback WHERE id = ?", (feedback_id,))


# ------------------------------------------------------------------ послуги

def get_services():
    return get_db().execute("SELECT * FROM services ORDER BY id").fetchall()


def get_service(service_id: int):
    if not 0 < service_id <= MAX_ID:
        return None
    return get_db().execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()


def get_services_by_ids(ids):
    """Послуги за списком id. Кількість `?` будуємо за довжиною списку, значення - параметри."""
    ids = [i for i in ids if isinstance(i, int) and 0 < i <= MAX_ID]
    if not ids:
        return []
    placeholders = ",".join("?" * len(ids))
    return get_db().execute(f"SELECT * FROM services WHERE id IN ({placeholders}) ORDER BY id", ids).fetchall()


def add_service(name: str, description: str, price: float, icon: str) -> int:
    db = get_db()
    with db:
        cur = db.execute(
            "INSERT INTO services (name, description, price, icon) VALUES (?, ?, ?, ?)",
            (name, description, price, icon),
        )
    return cur.lastrowid


def update_service(service_id: int, name: str, description: str, price: float, icon: str) -> None:
    db = get_db()
    with db:
        db.execute(
            "UPDATE services SET name = ?, description = ?, price = ?, icon = ? WHERE id = ?",
            (name, description, price, icon, service_id),
        )


def delete_service(service_id: int) -> None:
    """Видаляє послугу. Якщо вона є в замовленнях, SQLite генерує IntegrityError (ON DELETE RESTRICT)."""
    db = get_db()
    with db:
        db.execute("DELETE FROM services WHERE id = ?", (service_id,))


# --------------------------------------------------------------- замовлення

def order_total(services, cart: dict) -> float:
    """Сума замовлення: ціна кожної послуги з бази, помножена на кількість у заявці."""
    return round(sum(s["price"] * cart[s["id"]] for s in services), 2)


def create_order(company: str, email: str, phone: str, comment: str, cart: dict, user_id=None) -> int:
    """Створює замовлення із заявки `{id послуги: кількість}`.

    Ціни беруться з бази, а не з браузера; замовлення й позиції записуються
    однією транзакцією. Повертає id нового замовлення.
    """
    services = get_services_by_ids(cart.keys())
    if not services:
        raise ValueError("Заявка порожня")
    db = get_db()
    with db:
        cur = db.execute(
            "INSERT INTO orders (user_id, company, email, phone, comment, total_price, status, date) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, company, email, phone, comment, order_total(services, cart), ORDER_STATUSES[0], now()),
        )
        order_id = cur.lastrowid
        db.executemany(
            "INSERT INTO order_items (order_id, service_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
            [(order_id, s["id"], cart[s["id"]], s["price"]) for s in services],
        )
    return order_id


def get_orders(user_id=None):
    """Усі замовлення або лише замовлення одного користувача (історія в кабінеті клієнта)."""
    if user_id is None:
        return get_db().execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    return get_db().execute("SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC", (user_id,)).fetchall()


def get_order_details(order_id: int):
    """Повертає замовлення та його позиції (JOIN з таблицею послуг)."""
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    items = db.execute(
        "SELECT s.name, oi.quantity, oi.unit_price "
        "FROM order_items oi JOIN services s ON oi.service_id = s.id "
        "WHERE oi.order_id = ? ORDER BY oi.id",
        (order_id,),
    ).fetchall()
    return order, items


def update_order_status(order_id: int, status: str) -> None:
    if status not in ORDER_STATUSES:
        raise ValueError(f"Невідомий статус: {status}")
    db = get_db()
    with db:
        db.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))


def delete_order(order_id: int) -> None:
    """Позиції замовлення видаляє сама база (ON DELETE CASCADE)."""
    db = get_db()
    with db:
        db.execute("DELETE FROM orders WHERE id = ?", (order_id,))


# ---------------------------------------------------------------- вакансії

def search_vacancies(query: str = "", city: str = "", min_salary: int = 0, active_only: bool = True,
                     sort: str = "salary_desc"):
    """Пошук вакансій: текст у назві або компанії, місто, мінімальна зарплата; сортування з VACANCY_SORTS."""
    sql = "SELECT * FROM vacancies WHERE salary_max >= ?"
    params: list = [min_salary]
    if active_only:
        sql += " AND is_active = 1"
    if query:
        sql += " AND (lower_text(title) LIKE ? ESCAPE '\\' OR lower_text(company) LIKE ? ESCAPE '\\')"
        params += [like_pattern(query)] * 2
    if city:
        sql += " AND city = ?"
        params.append(city)
    order_by = VACANCY_SORTS.get(sort, VACANCY_SORTS["salary_desc"])[1]   # лише відомі варіанти, без вставки тексту
    return get_db().execute(f"{sql} ORDER BY {order_by}", params).fetchall()


def get_vacancy(vacancy_id: int):
    if not 0 < vacancy_id <= MAX_ID:
        return None
    return get_db().execute("SELECT * FROM vacancies WHERE id = ?", (vacancy_id,)).fetchone()


def similar_vacancies(vacancy, limit: int = 3):
    """Інші активні вакансії в тому ж місті або в тій же компанії (для сторінки вакансії)."""
    return get_db().execute(
        "SELECT * FROM vacancies WHERE is_active = 1 AND id != ? AND (city = ? OR company = ?) "
        "ORDER BY (city = ?) DESC, salary_max DESC LIMIT ?",
        (vacancy["id"], vacancy["city"], vacancy["company"], vacancy["city"], limit),
    ).fetchall()


def get_cities():
    """Міста, у яких є активні вакансії (для фільтра)."""
    rows = get_db().execute("SELECT DISTINCT city FROM vacancies WHERE is_active = 1 ORDER BY city").fetchall()
    return [r["city"] for r in rows]


def add_vacancy(title, company, city, salary_min, salary_max, employment, is_active=1, description="") -> int:
    db = get_db()
    with db:
        cur = db.execute(
            "INSERT INTO vacancies (title, company, city, salary_min, salary_max, employment, is_active, description) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (title, company, city, salary_min, salary_max, employment, is_active, description),
        )
    return cur.lastrowid


def update_vacancy(vacancy_id, title, company, city, salary_min, salary_max, employment, is_active,
                   description="") -> None:
    db = get_db()
    with db:
        db.execute(
            "UPDATE vacancies SET title = ?, company = ?, city = ?, salary_min = ?, salary_max = ?, "
            "employment = ?, is_active = ?, description = ? WHERE id = ?",
            (title, company, city, salary_min, salary_max, employment, is_active, description, vacancy_id),
        )


def delete_vacancy(vacancy_id: int) -> None:
    """Кандидати цієї вакансії залишаються в базі (ON DELETE SET NULL)."""
    db = get_db()
    with db:
        db.execute("DELETE FROM vacancies WHERE id = ?", (vacancy_id,))


# --------------------------------------------------------------- кандидати

def add_candidate(full_name, email, phone, position, experience, expected_salary, vacancy_id=None, notes="") -> int:
    db = get_db()
    with db:
        cur = db.execute(
            "INSERT INTO candidates (full_name, email, phone, position, experience, expected_salary, "
            "vacancy_id, status, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (full_name, email, phone, position, experience, expected_salary, vacancy_id,
             CANDIDATE_STATUSES[0], notes, now()),
        )
        db.execute("INSERT INTO candidate_history (candidate_id, old_status, new_status, note, changed_at) "
                   "VALUES (?, NULL, ?, 'Резюме отримано', ?)", (cur.lastrowid, CANDIDATE_STATUSES[0], now()))
    return cur.lastrowid


def search_candidates(query: str = "", status: str = ""):
    """Кандидати з назвою вакансії (LEFT JOIN: вакансії може й не бути); пошук за ПІБ або посадою."""
    sql = ("SELECT c.*, v.title AS vacancy_title FROM candidates c "
           "LEFT JOIN vacancies v ON c.vacancy_id = v.id WHERE 1 = 1")
    params: list = []
    if query:
        sql += " AND (lower_text(c.full_name) LIKE ? ESCAPE '\\' OR lower_text(c.position) LIKE ? ESCAPE '\\')"
        params += [like_pattern(query)] * 2
    if status:
        sql += " AND c.status = ?"
        params.append(status)
    return get_db().execute(sql + " ORDER BY c.id DESC", params).fetchall()


def get_candidate(candidate_id: int):
    if not 0 < candidate_id <= MAX_ID:
        return None
    return get_db().execute(
        "SELECT c.*, v.title AS vacancy_title FROM candidates c "
        "LEFT JOIN vacancies v ON c.vacancy_id = v.id WHERE c.id = ?",
        (candidate_id,),
    ).fetchone()


def update_candidate(candidate_id: int, status: str, notes: str) -> None:
    if status not in CANDIDATE_STATUSES:
        raise ValueError(f"Невідомий статус: {status}")
    db = get_db()
    with db:
        row = db.execute("SELECT status FROM candidates WHERE id = ?", (candidate_id,)).fetchone()
        db.execute("UPDATE candidates SET status = ?, notes = ? WHERE id = ?", (status, notes, candidate_id))
        if row is not None and row["status"] != status:       # в історію пишемо лише справжню зміну етапу
            db.execute("INSERT INTO candidate_history (candidate_id, old_status, new_status, note, changed_at) "
                       "VALUES (?, ?, ?, ?, ?)", (candidate_id, row["status"], status, notes[:200], now()))


def get_candidate_history(candidate_id: int):
    """Зміни статусу кандидата від найновішої."""
    return get_db().execute("SELECT * FROM candidate_history WHERE candidate_id = ? ORDER BY id DESC",
                            (candidate_id,)).fetchall()


def delete_candidate(candidate_id: int) -> None:
    db = get_db()
    with db:
        db.execute("DELETE FROM candidates WHERE id = ?", (candidate_id,))


def count_by_status(table: str, statuses: list) -> dict:
    """Кількість записів за кожним статусом (для зведення в адмін-панелі)."""
    if table not in ("orders", "candidates"):
        raise ValueError("Невідома таблиця")
    rows = get_db().execute(f"SELECT status, COUNT(*) AS n FROM {table} GROUP BY status").fetchall()
    counts = {r["status"]: r["n"] for r in rows}
    return {s: counts.get(s, 0) for s in statuses}


# -------------------------------------------------------------- статистика

def get_statistics() -> dict:
    """Зведені дані для сторінки статистики в адмін-панелі (лабораторна 09)."""
    db = get_db()
    one = lambda sql: db.execute(sql).fetchone()[0]          # noqa: E731 - коротка допоміжна функція
    hired = one("SELECT COUNT(*) FROM candidates WHERE status = 'Працевлаштований'")
    total_candidates = one("SELECT COUNT(*) FROM candidates")
    return {
        "totals": {
            "vacancies": one("SELECT COUNT(*) FROM vacancies WHERE is_active = 1"),
            "candidates": total_candidates,
            "orders": one("SELECT COUNT(*) FROM orders WHERE status != 'Скасовано'"),
            "revenue": one("SELECT COALESCE(SUM(total_price), 0) FROM orders WHERE status != 'Скасовано'"),
            "hire_rate": round(100 * hired / total_candidates) if total_candidates else 0,
        },
        "candidates_by_status": count_by_status("candidates", CANDIDATE_STATUSES),
        "orders_by_status": count_by_status("orders", ORDER_STATUSES),
        "vacancies_by_city": db.execute(
            "SELECT city AS label, COUNT(*) AS value FROM vacancies WHERE is_active = 1 "
            "GROUP BY city ORDER BY value DESC, city").fetchall(),
        "salary_by_position": db.execute(
            "SELECT position AS label, ROUND(AVG(expected_salary)) AS value, COUNT(*) AS n FROM candidates "
            "GROUP BY position ORDER BY value DESC LIMIT 8").fetchall(),
        "revenue_by_month": db.execute(
            "SELECT substr(date, 1, 7) AS label, SUM(total_price) AS value FROM orders WHERE status != 'Скасовано' "
            "GROUP BY label ORDER BY label DESC LIMIT 6").fetchall()[::-1],
        "popular_vacancies": db.execute(
            "SELECT v.id, v.title, v.company, COUNT(c.id) AS n FROM vacancies v "
            "JOIN candidates c ON c.vacancy_id = v.id GROUP BY v.id ORDER BY n DESC, v.title LIMIT 5").fetchall(),
    }
