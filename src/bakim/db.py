import sqlite3
from pathlib import Path

from bakim import config


def connect_readonly(path: Path | None = None) -> sqlite3.Connection:
    db_path = Path(path or config.DB_PATH)
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} yok; önce `uv run python scripts/build_db.py` çalıştırın")
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, check_same_thread=False)
    conn.execute("PRAGMA query_only = ON")
    return conn
