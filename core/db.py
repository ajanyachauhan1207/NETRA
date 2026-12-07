"""Dual-backend relational store: SQLite (local) or PostgreSQL (multi-node)."""

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from core.config import get_settings

DEFAULT_DB_PATH = Path("memory") / "netra.db"
_WAL_INITIALIZED: set[str] = set()
_WAL_LOCK = threading.Lock()


def is_postgres() -> bool:
    """Return True when NETRA_DATABASE_URL targets PostgreSQL."""
    url = get_settings().database_url.lower()
    return url.startswith("postgres://") or url.startswith("postgresql://")


def _adapt_sql(sql: str, pg: bool) -> str:
    return sql.replace("?", "%s") if pg else sql


class _DBSession:
    def __init__(self, con, pg: bool):
        self._con = con
        self._pg = pg

    def execute(self, sql: str, params: tuple = ()):
        q = _adapt_sql(sql, self._pg)
        if self._pg:
            cur = self._con.cursor()
            cur.execute(q, params)
            return cur
        return self._con.execute(q, params)

    def executemany(self, sql: str, seq):
        q = _adapt_sql(sql, self._pg)
        if self._pg:
            cur = self._con.cursor()
            cur.executemany(q, seq)
            return cur
        return self._con.executemany(q, seq)


@contextmanager
def connect(db_path: Path | None = None):
    """Yield a transactional DB session (PostgreSQL when configured, else SQLite)."""
    if is_postgres():
        import psycopg

        con = psycopg.connect(get_settings().database_url)
        try:
            yield _DBSession(con, pg=True)
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
    else:
        target = db_path or DEFAULT_DB_PATH
        target.parent.mkdir(exist_ok=True)
        con = sqlite3.connect(target, timeout=10.0, check_same_thread=False)
        con.execute("PRAGMA busy_timeout=5000")
        key = str(target.resolve())
        if key not in _WAL_INITIALIZED:
            with _WAL_LOCK:
                if key not in _WAL_INITIALIZED:
                    con.execute("PRAGMA journal_mode=WAL")
                    con.execute("PRAGMA synchronous=NORMAL")
                    con.execute("PRAGMA temp_store=MEMORY")
                    con.execute("PRAGMA cache_size=-16000")
                    _WAL_INITIALIZED.add(key)
        try:
            yield _DBSession(con, pg=False)
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()
