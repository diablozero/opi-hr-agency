# Запуск у Docker

Лабораторна робота 08: контейнеризація вебзастосунку кадрового агентства «Крок».
Автор: Данилюк Павло, група ІПЗ-21; стан проєкту — тег [`lab-08`](../../tree/lab-08).

## Швидкий старт

Потрібен [Docker Desktop](https://www.docker.com/products/docker-desktop) (у Windows працює через WSL 2).

```bash
cp .env.example .env          # Windows PowerShell: Copy-Item .env.example .env
# відкрийте .env і замініть SECRET_KEY, API_KEY, ADMIN_PASSWORD
docker compose up -d --build
```

Сайт: http://localhost:8080 · документація API: http://localhost:8080/apidocs/ · стан: http://localhost:8080/health

Зупинити: `docker compose down` (дані бази зберігаються в томі). Видалити разом з даними: `docker compose down -v`.

## Архітектура

```mermaid
flowchart LR
    user([Браузер]) -->|":8080"| nginx
    subgraph compose["docker compose"]
        nginx["nginx<br/>reverse proxy,<br/>статичні файли"] -->|"web:5000"| web["web<br/>Flask + gunicorn"]
        web --- data[("том db-data<br/>/app/data/db.sqlite")]
        backup["backup<br/>копія бази раз на добу"] --- data
        backup --- copies[("том db-backups<br/>/app/backups")]
    end
```

| Сервіс | Образ | Призначення |
|---|---|---|
| `web` | власний (`Dockerfile`) | Flask-застосунок під керуванням gunicorn, порт 5000 лише всередині мережі compose |
| `nginx` | `nginx:1.27-alpine` | приймає запити на порту 8080, віддає `/static/` сам, решту передає у `web` |
| `backup` | той самий образ, що й `web` | раз на добу робить узгоджену копію бази (`sqlite3.backup`), зберігає 7 останніх |

## Файли

| Файл | Призначення |
|---|---|
| `Dockerfile` | багатоетапна збірка образу |
| `compose.yaml` | production-конфігурація: `web` + `nginx` + `backup`, томи, health check, restart, логи |
| `compose.dev.yaml` | development-доповнення: `flask run --debug`, код з диска, порт 5000 |
| `docker/entrypoint.sh` | перевірка `SECRET_KEY`, тестові дані, запуск основної команди |
| `docker/nginx/default.conf` | налаштування reverse proxy |
| `tools/backup_db.py` | резервне копіювання бази |
| `.dockerignore` | що не потрапляє в образ (віртуальне середовище, тести, звіти, база, `.env`) |
| `.env.example` | зразок змінних середовища |
| `.gitattributes` | скрипти й конфігурація завжди з закінченнями рядків LF |

## Dockerfile

- **Багатоетапна збірка.** Етап `builder` створює віртуальне середовище й встановлює залежності; фінальний образ копіює лише готове `/opt/venv`, без кешу pip і проміжних файлів.
- **Кешування шарів.** Спершу копіюється тільки `requirements.txt` і встановлюються залежності, потім — код. Якщо змінився лише код, Docker бере шар із залежностями з кешу, і збірка триває секунди.
- **Полегшений образ** `python:3.13-slim`.
- **Користувач без прав root** (`appuser`, uid 1000): каталоги `/app/data` і `/app/backups` належать йому, тож SQLite може писати в том.
- **Залежності розділено:** у `requirements.txt` лише те, що потрібно для роботи; pytest і coverage — у `requirements-dev.txt` і в образ не потрапляють.
- **gunicorn** замість вбудованого сервера Flask: кілька процесів (`WORKERS`), журнали запитів у stdout.
- **HEALTHCHECK** звертається до `/health` (застосунок перевіряє запит до бази); у slim-образі немає `curl`, тому використано Python.

## Змінні середовища

| Змінна | Призначення | Значення за замовчуванням |
|---|---|---|
| `SECRET_KEY` | підпис сесій; у production без нього контейнер не стартує | — |
| `API_KEY` | ключ `X-API-Key` для змінювання даних через API | `dev-api-key` |
| `ADMIN_PASSWORD` | пароль адміністратора, якого створює `seed_data.py` | `admin-krok-2026` |
| `SEED_DEMO` | `1` — заповнити порожню базу тестовими даними | `0` |
| `HTTP_PORT` | порт сайту на комп'ютері | `8080` |
| `HTTP_BIND` | адреса прослуховування: `127.0.0.1` — лише цей комп'ютер, `0.0.0.0` — уся мережа | `127.0.0.1` |
| `WORKERS` | процесів gunicorn | `2` |
| `BACKUP_INTERVAL`, `BACKUP_KEEP` | як часто робити копію (секунди) і скільки зберігати | `86400`, `7` |
| `DATABASE`, `BACKUP_DIR` | шляхи всередині контейнера | `/app/data/db.sqlite`, `/app/backups` |

`.env` не потрапляє ні в Git (`.gitignore`), ні в образ (`.dockerignore`): секрети передаються лише під час запуску через `env_file`.

## SQLite у контейнері

- База лежить у **іменованому томі** `db-data`, а не в шарі контейнера: дані переживають `docker compose down`, перезбирання образу й оновлення.
- Сервіси `web` і `backup` монтують один том; SQLite коректно працює з кількома процесами на одному комп'ютері (на відміну від мережевих дисків).
- Резервна копія робиться через `sqlite3.backup`, а не копіюванням файлу: копія узгоджена, навіть якщо в цей момент застосунок пише в базу.

Ручна копія і відновлення:

```bash
docker compose exec web python tools/backup_db.py          # зробити копію зараз
docker compose exec web ls -l /app/backups                  # переглянути копії
docker compose cp web:/app/backups/db-ГГГГММДД-ГГХХСС.sqlite ./restore.sqlite   # забрати копію на диск
```

## Development і production

| | Production (`compose.yaml`) | Development (`+ compose.dev.yaml`) |
|---|---|---|
| Сервер | gunicorn за Nginx | `flask run --debug` |
| Адреса | http://localhost:8080 | http://localhost:5000 |
| Код | скопійовано в образ | змонтовано з диска, зміни видно одразу |
| `SECRET_KEY` | обов'язковий | можна не задавати |
| Тестові дані | за `SEED_DEMO` | завжди |

```bash
docker compose -f compose.yaml -f compose.dev.yaml up --build web
```

## Перезапуск і журнали

- `restart: unless-stopped`: сервіс піднімається після збою чи перезавантаження Docker, але не після ручної зупинки.
- `nginx` і `backup` стартують, лише коли `web` пройшов health check (`depends_on: condition: service_healthy`).
- Журнали: драйвер `json-file`, не більше трьох файлів по 10 МБ на сервіс, щоб диск не переповнився.

```bash
docker compose ps                    # стан і health
docker compose logs -f web           # журнали застосунку (запити gunicorn)
docker compose logs backup           # коли робилися копії
```

## Усунення несправностей

| Проблема | Причина й рішення |
|---|---|
| `ПОМИЛКА: у production задайте власний SECRET_KEY` | не створено `.env` або в ньому значення за замовчуванням — скопіюйте `.env.example` і змініть ключ |
| `Bind for 0.0.0.0:8080 failed: port is already allocated` | порт зайнятий — змініть `HTTP_PORT` у `.env` |
| `web` у стані `unhealthy` | `docker compose logs web`: найчастіше помилка в коді або недоступна база |
| `nginx` не стартує | чекає на здоровий `web` — див. попередній рядок |
| `exec docker/entrypoint.sh: no such file or directory` | скрипт збережено з закінченнями рядків CRLF; `.gitattributes` це виправляє, після зміни — `docker compose build --no-cache` |
| `sqlite3.OperationalError: unable to open database file` | немає прав на том — у образі каталог `/app/data` належить `appuser`; якщо том створено старою версією образу: `docker compose down -v` (дані буде видалено) |
| `pip install` у збірці: `CERTIFICATE_VERIFY_FAILED`, `unable to get local issuer certificate` | HTTPS перехоплює антивірус (наприклад, Avast «Web Shield» з перевіркою HTTPS) або корпоративний проксі: Windows довіряє його кореневому сертифікату, а Linux у контейнері — ні. Експортуйте сертифікат (PowerShell нижче) і додайте в `.env` рядок `EXTRA_CA_FILE=docker/local-ca.pem`. Сертифікат передається як секрет збирання й не потрапляє ні в образ, ні в Git (`.gitignore`); перевірка сертифікатів залишається увімкненою |
| Docker Desktop: `WSL 2 is not installed` | `wsl --install` у PowerShell від адміністратора, потім перезавантаження |

Експорт кореневого сертифіката Avast (назву змініть під свій антивірус чи проксі):

```powershell
$c = Get-ChildItem Cert:\LocalMachine\Root | Where-Object Subject -like '*Avast Web/Mail Shield Root*'
"-----BEGIN CERTIFICATE-----`n" + [Convert]::ToBase64String($c.RawData, 'InsertLineBreaks') + "`n-----END CERTIFICATE-----" |
    Set-Content docker\local-ca.pem -Encoding ascii
```
