import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .config import SHOP_SQL


def build_db(dest) -> str:
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        dest.unlink()
    sql = SHOP_SQL.read_text(encoding="utf-8")
    con = sqlite3.connect(dest)
    try:
        con.executescript(sql)
        con.commit()
    finally:
        con.close()
    return str(dest)


def connect(path) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


@contextmanager
def transaction(con):
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
