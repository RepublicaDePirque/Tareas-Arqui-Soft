import sqlite3
from datetime import datetime


class LogStorage:
    def __init__(self, path: str) -> None:
        self.path = path
        with self._conn() as c:
            c.execute(
                "CREATE TABLE IF NOT EXISTS url_hits ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "timestamp TEXT NOT NULL, url TEXT NOT NULL)"
            )

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def add(self, timestamp: datetime, url: str) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT INTO url_hits (timestamp, url) VALUES (?, ?)",
                (timestamp.isoformat(), url),
            )

    def count(self) -> int:
        with self._conn() as c:
            return c.execute("SELECT COUNT(*) FROM url_hits").fetchone()[0]
