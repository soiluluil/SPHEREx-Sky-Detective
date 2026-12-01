"""Durable search metadata store (PostgreSQL in Compose, SQLite for local use)."""
from __future__ import annotations
import json, os, sqlite3
from pathlib import Path
from typing import Any

_URL=os.getenv("DATABASE_URL","")
_SQLITE=Path(os.getenv("TURTLE_DATA_DIR",Path(__file__).resolve().parents[1]/"data"))/"public.sqlite3"

def _pg():
    import psycopg
    return psycopg.connect(_URL,connect_timeout=5)

def ensure():
    if _URL.startswith(("postgresql://","postgres://")):
        with _pg() as db: db.execute("CREATE TABLE IF NOT EXISTS search_requests(id TEXT PRIMARY KEY, data JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now())")
    else:
        _SQLITE.parent.mkdir(parents=True,exist_ok=True)
        with sqlite3.connect(_SQLITE) as db: db.execute("CREATE TABLE IF NOT EXISTS search_requests(id TEXT PRIMARY KEY,data TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")

def save_search(request_id:str,data:dict[str,Any]):
    ensure(); raw=json.dumps(data,separators=(",",":"))
    if _URL.startswith(("postgresql://","postgres://")):
        with _pg() as db: db.execute("INSERT INTO search_requests(id,data) VALUES(%s,%s::jsonb) ON CONFLICT(id) DO UPDATE SET data=EXCLUDED.data",(request_id,raw))
    else:
        with sqlite3.connect(_SQLITE) as db:
            db.execute("INSERT OR REPLACE INTO search_requests(id,data) VALUES(?,?)",(request_id,raw))
            db.execute("DELETE FROM search_requests WHERE id NOT IN (SELECT id FROM search_requests ORDER BY created_at DESC LIMIT 1000)")

def load_search(request_id:str):
    ensure()
    if _URL.startswith(("postgresql://","postgres://")):
        with _pg() as db: row=db.execute("SELECT data FROM search_requests WHERE id=%s",(request_id,)).fetchone()
        if not row:return None
        return json.loads(row[0]) if isinstance(row[0],str) else row[0]
    with sqlite3.connect(_SQLITE) as db: row=db.execute("SELECT data FROM search_requests WHERE id=?",(request_id,)).fetchone()
    return json.loads(row[0]) if row else None

def check():
    ensure()
    if _URL.startswith(("postgresql://","postgres://")):
        with _pg() as db: db.execute("SELECT 1").fetchone()
        return {"status":"ok","backend":"postgresql"}
    with sqlite3.connect(_SQLITE) as db:db.execute("SELECT 1").fetchone()
    return {"status":"ok","backend":"sqlite development fallback"}
