"""Repositorio SQLite de la tupla <id, hash, long_url>.

# TODO(Integrante C): PROVISORIO, escrito por el Integrante B solo para que la
# arquitectura 2 tenga persistencia propia. Reemplazar por la capa de persistencia
# definitiva respetando la interfaz `common.repository.Repository`
# (`create(long_url) -> Entry`, `get_by_hash(hash) -> Entry | None`).
# La v2 solo se acopla a esa interfaz (ver shortener_v2/app.py::build_default_app).
"""
from __future__ import annotations

import sqlite3
import threading

import base62

from common.repository import FIRST_ID, Entry, Repository

_SCHEMA = """
CREATE TABLE IF NOT EXISTS urls (
    id       INTEGER PRIMARY KEY,
    hash     TEXT NOT NULL,
    long_url TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_urls_hash ON urls(hash);
CREATE UNIQUE INDEX IF NOT EXISTS ux_urls_long_url ON urls(long_url);
"""


class SQLiteRepository(Repository):
    def __init__(self, path: str = "shortener_v2.db") -> None:
        self._lock = threading.Lock()
        # isolation_level=None: transacciones manejadas a mano (BEGIN IMMEDIATE).
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.executescript(_SCHEMA)

    def create(self, long_url: str) -> Entry:
        with self._lock:
            # IMMEDIATE toma el lock de escritura: id correlativo seguro entre procesos.
            self._db.execute("BEGIN IMMEDIATE")
            try:
                row = self._db.execute(
                    "SELECT id, hash, long_url FROM urls WHERE long_url = ?", (long_url,)
                ).fetchone()
                if row is None:
                    (last,) = self._db.execute("SELECT MAX(id) FROM urls").fetchone()
                    new_id = FIRST_ID if last is None else last + 1
                    row = (new_id, base62.encode(new_id), long_url)
                    self._db.execute("INSERT INTO urls (id, hash, long_url) VALUES (?, ?, ?)", row)
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise
            return Entry(*row)

    def get_by_hash(self, hash: str) -> Entry | None:
        with self._lock:
            row = self._db.execute(
                "SELECT id, hash, long_url FROM urls WHERE hash = ?", (hash,)
            ).fetchone()
        return Entry(*row) if row else None
