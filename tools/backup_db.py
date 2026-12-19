"""Резервне копіювання бази SQLite.

Запуск:
    python tools/backup_db.py                 # одна копія
    python tools/backup_db.py --every 86400   # копія раз на добу (сервіс backup у compose.yaml)

Використовується вбудований механізм sqlite3.backup: копія узгоджена навіть тоді,
коли застосунок саме записує дані (простий cp файлу цього не гарантує).
Зберігається KEEP останніх копій, старіші видаляються.
"""
import os
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

DATABASE = os.environ.get("DATABASE", "db.sqlite")
BACKUP_DIR = Path(os.environ.get("BACKUP_DIR", "backups"))
KEEP = int(os.environ.get("BACKUP_KEEP", "7"))


def backup_once() -> Path:
    """Створює одну копію бази й прибирає зайві старі копії. Повертає шлях до нової копії."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = BACKUP_DIR / f"db-{datetime.now():%Y%m%d-%H%M%S}.sqlite"
    # closing(): «with sqlite3.connect()» лише завершує транзакцію, а з'єднання не закриває
    with closing(sqlite3.connect(DATABASE)) as source, closing(sqlite3.connect(target)) as copy:
        source.backup(copy)
    for old in sorted(BACKUP_DIR.glob("db-*.sqlite"))[:-KEEP]:
        old.unlink()
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] резервна копія: {target}", flush=True)
    return target


def main() -> None:
    if "--every" in sys.argv:
        interval = int(sys.argv[sys.argv.index("--every") + 1])
        while True:                       # сервіс працює постійно й робить копію за розкладом
            try:
                backup_once()
            except sqlite3.Error as error:
                print(f"помилка резервного копіювання: {error}", file=sys.stderr, flush=True)
            time.sleep(interval)
    else:
        backup_once()


if __name__ == "__main__":
    main()
