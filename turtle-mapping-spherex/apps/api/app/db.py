"""Small SQLite/PostgreSQL connection adapter used by administration and jobs."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path


class HybridRow(dict):
    """Dictionary row that also supports SQLite-style positional access."""
    def __init__(self, keys, values):
        super().__init__(zip(keys, values))
        self._values = tuple(values)

    def __getitem__(self, key):
        return self._values[key] if isinstance(key, int) else super().__getitem__(key)


class PostgresConnection:
    def __init__(self, url: str):
        import psycopg
        from psycopg.rows import tuple_row
        self._db = psycopg.connect(url, connect_timeout=5, row_factory=tuple_row)

    def execute(self, sql, params=()):
        sql = sql.replace("?", "%s")
        sql = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
        sql = {
            "INSERT OR REPLACE INTO settings(key,value) VALUES(%s,%s)": "INSERT INTO settings(key,value) VALUES(%s,%s) ON CONFLICT(key) DO UPDATE SET value=EXCLUDED.value",
            "INSERT OR REPLACE INTO auth_attempts(identity,failures,window_started) VALUES(%s,%s,%s)": "INSERT INTO auth_attempts(identity,failures,window_started) VALUES(%s,%s,%s) ON CONFLICT(identity) DO UPDATE SET failures=EXCLUDED.failures,window_started=EXCLUDED.window_started",
        }.get(sql, sql)
        if "PRAGMA table_info(admins)" in sql:
            sql = "SELECT ordinal_position,column_name FROM information_schema.columns WHERE table_name='admins' ORDER BY ordinal_position"
        cur = self._db.execute(sql, params)
        if cur.description:
            keys = [col.name for col in cur.description]
            rows = cur.fetchall()
            cur.close()
            return Result([HybridRow(keys, row) for row in rows])
        return cur

    def executescript(self, script: str):
        for statement in script.split(";"):
            statement = statement.strip()
            if statement:
                self.execute(statement)

    def commit(self): self._db.commit()
    def close(self): self._db.close()
    def __enter__(self): return self
    def __exit__(self, exc_type, exc, tb):
        if exc_type is None: self._db.commit()
        else: self._db.rollback()
        self._db.close()


class Result:
    def __init__(self, rows): self._rows = rows
    def fetchone(self): return self._rows[0] if self._rows else None
    def fetchall(self): return self._rows


def connect(sqlite_path: Path):
    url = os.getenv("DATABASE_URL", "")
    if url.startswith(("postgres://", "postgresql://")):
        return PostgresConnection(url)
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(sqlite_path, timeout=10)
    db.row_factory = sqlite3.Row
    return db


def postgres_enabled() -> bool:
    return os.getenv("DATABASE_URL", "").startswith(("postgres://", "postgresql://"))
