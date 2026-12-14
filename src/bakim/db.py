import sqlite3
from pathlib import Path

from bakim import config


def salt_okunur_uri(path: Path) -> str:
    return Path(path).resolve().as_uri() + "?mode=ro"


def sertlestir(conn: sqlite3.Connection) -> sqlite3.Connection:
    """ATTACH'i motor seviyesinde kapatır, defensive modu açar ve şemadaki ifadelere güvenmez."""
    conn.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
    conn.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
    conn.setconfig(sqlite3.SQLITE_DBCONFIG_TRUSTED_SCHEMA, False)
    return conn


def connect_readonly(path: Path | None = None) -> sqlite3.Connection:
    db_path = Path(path or config.DB_PATH)
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} yok; önce `uv run python scripts/build_db.py` çalıştırın")
    conn = sqlite3.connect(salt_okunur_uri(db_path), uri=True, check_same_thread=False)
    sertlestir(conn)
    conn.execute("PRAGMA query_only = ON")
    return conn
