"""WSGI-файл для PythonAnywhere.

Вміст цього файлу вставляється у файл /var/www/<логін>_pythonanywhere_com_wsgi.py
(вкладка Web -> посилання «WSGI configuration file»). Інструкція - у DEPLOY.md.

Секрети не зберігаються в коді: вони читаються з файлу ~/opi-hr-agency/.env,
який створюється на сервері вручну й не потрапляє в Git.
"""
import os
import sys

PROJECT_DIR = os.path.expanduser("~/opi-hr-agency")


def load_env(path: str) -> None:
    """Мінімальний читач .env: рядки KEY=VALUE, коментарі з # ігноруються."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as env_file:
        for line in env_file:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


load_env(os.path.join(PROJECT_DIR, ".env"))
os.environ.setdefault("DATABASE", os.path.join(PROJECT_DIR, "data", "db.sqlite"))
os.makedirs(os.path.dirname(os.environ["DATABASE"]), exist_ok=True)

if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from app import app as application  # noqa: E402, F401  (імпорт після налаштування змінних середовища)
