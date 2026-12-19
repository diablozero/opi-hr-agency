# Розгортання

Робоча версія: **https://taigazero.pythonanywhere.com** (розгорнуто 19.12.2026, Python 3.13, PythonAnywhere, безкоштовний план; продовжувати раз на місяць до 19.01.2027 і далі).

Обрано **PythonAnywhere**, бо він запускає Flask і SQLite без змін у коді, а файл бази зберігається між перезапусками. На Render (безкоштовний план) файлова система тимчасова, і SQLite-база очищувалася б після кожного перезапуску.

| Платформа | Чому так / чому ні |
|---|---|
| **PythonAnywhere** ✅ | Flask + SQLite без змін, база зберігається, HTTPS на піддомені безкоштовно |
| Render | зручно для Docker-образу з лабораторної 08, але база зникає після перезапуску, а застосунок «засинає» через 15 хв |
| Vercel, Netlify | лише статичні сайти, Flask із SQLite не підходить |

Обмеження безкоштовного плану PythonAnywhere: один вебзастосунок, раз на місяць треба продовжити роботу застосунку кнопкою на вкладці **Web** (інакше його вимкнуть), вихідні запити — лише до дозволених сайтів (GitHub і PyPI дозволені).

## Кроки

### 1. Код і залежності

Вкладка **Consoles → Bash**:

```bash
git clone https://github.com/diablozero/opi-hr-agency.git
cd opi-hr-agency
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Секрети

Там само в консолі створити `.env` (файл є в `.gitignore` і не потрапляє в репозиторій):

```bash
cat > .env <<EOF
SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
API_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(24))")
ADMIN_PASSWORD=$(python -c "import secrets; print(secrets.token_urlsafe(12))")
SESSION_COOKIE_SECURE=1
EOF
chmod 600 .env
cat .env        # запам'ятайте ADMIN_PASSWORD - це пароль адміністратора сайту
```

### 3. База з демонстраційними даними

```bash
mkdir -p data
set -a; source .env; set +a
DATABASE=~/opi-hr-agency/data/db.sqlite python seed_data.py
```

### 4. Вебзастосунок

Вкладка **Web → Add a new web app → Manual configuration → Python 3.13**, далі:

| Поле | Значення |
|---|---|
| Source code | `/home/<логін>/opi-hr-agency` |
| Working directory | `/home/<логін>/opi-hr-agency` |
| Virtualenv | `/home/<логін>/opi-hr-agency/.venv` |
| Static files: URL `/static/` | Directory `/home/<логін>/opi-hr-agency/static` |
| Force HTTPS | Enabled |

Відкрити **WSGI configuration file**, видалити його вміст і вставити вміст [`deploy/pythonanywhere_wsgi.py`](deploy/pythonanywhere_wsgi.py). Натиснути **Reload**.

### 5. Перевірка

- `https://<логін>.pythonanywhere.com/health` → `{"status": "ok"}`;
- головна, вакансії, сторінка вакансії, обрані, форма резюме;
- вхід адміністратора (`admin@krok.example` і пароль з `.env`), статистика, експорт CSV;
- `/apidocs/` — документація API;
- журнали помилок: вкладка **Web → Log files → error log**.

## Власний адміністратор

Пароль `ADMIN_PASSWORD` з `.env` випадковий. Щоб мати свій постійний вхід, створіть власного адміністратора в консолі **Bash**:

```bash
cd ~/opi-hr-agency && source .venv/bin/activate
DATABASE=~/opi-hr-agency/data/db.sqlite flask --app app create-admin
```

Команда запитає email, ім'я і пароль (двічі; символи не показуються). У базі зберігається лише хеш пароля. Обліковий запис не змінюється під час оновлення коду, перезапуску сайту чи нових розгортань. Щоб змінити пароль, запустіть команду ще раз із тим самим email.

## Оновлення

```bash
cd ~/opi-hr-agency && git pull && source .venv/bin/activate && pip install -r requirements.txt
```

Потім **Reload** на вкладці **Web**. Нові стовпці бази додаються автоматично під час запуску (`models.migrate`), дані зберігаються.

## Резервна копія бази

```bash
cd ~/opi-hr-agency && DATABASE=data/db.sqlite BACKUP_DIR=backups python tools/backup_db.py
```

Файл копії можна завантажити на вкладці **Files**. Для щоденної копії: вкладка **Tasks** → та сама команда щодня (у безкоштовному плані — одне завдання).

## Змінні середовища

| Змінна | Призначення |
|---|---|
| `SECRET_KEY` | підпис сесій (обов'язково випадковий) |
| `API_KEY` | ключ `X-API-Key` для змін через API |
| `ADMIN_PASSWORD` | пароль адміністратора для `seed_data.py` |
| `SESSION_COOKIE_SECURE` | `1` — cookie сесії лише через HTTPS |
| `DATABASE` | шлях до бази; у WSGI-файлі за замовчуванням `~/opi-hr-agency/data/db.sqlite` |

Запуск у Docker (локально або на сервері з Docker) описано в [DOCKER.md](DOCKER.md).
