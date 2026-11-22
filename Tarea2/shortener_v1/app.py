import asyncio
import logging
import os
import sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from litestar import Litestar, Request, get, post
from litestar.exceptions import NotFoundException, ValidationException
from litestar.response import Redirect

from common.repository import Repository
from common.sqlite_repository import SQLiteRepository
from log_client import LogClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [shortener-v1] %(message)s")

BASE_URL = os.getenv("BASE_URL", "https://localhost:8000")
DB_PATH = os.getenv("DB_PATH", "shortener_v1.db")


def create_app(repo: Repository, log_client) -> Litestar:
    background: set[asyncio.Task] = set()

    @post("/", status_code=201)
    async def create_short(data: dict) -> dict:
        url = data.get("url") if isinstance(data, dict) else None
        parsed = urlparse(url) if isinstance(url, str) else None
        if not parsed or parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValidationException("'url' debe ser una URL http(s) válida")
        entry = await asyncio.to_thread(repo.create, url)
        return {"hash": entry.hash, "short_url": f"{BASE_URL}/{entry.hash}", "long_url": url}

    @get("/{hash:str}")
    async def resolve(hash: str) -> Redirect:
        entry = await asyncio.to_thread(repo.get_by_hash, hash)
        if entry is None:
            raise NotFoundException(f"hash '{hash}' no existe")
        # Evento asíncrono: no bloquea ni afecta la respuesta si Log falla.
        task = asyncio.create_task(log_client.record_hit(entry.long_url))
        background.add(task)
        task.add_done_callback(background.discard)
        return Redirect(path=entry.long_url, status_code=302)

    return Litestar([create_short, resolve])


def build_default_app() -> Litestar:
    return create_app(SQLiteRepository(DB_PATH), LogClient())


app = build_default_app() if os.getenv("SHORTENER_AUTOSTART", "1") == "1" else None
