import os
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(__file__), "..")
for p in (ROOT, os.path.join(ROOT, "shortener_v1"), os.path.join(ROOT, "log_service")):
    sys.path.insert(0, p)

import pytest
from litestar.testing import AsyncTestClient

from app import create_app
from common.repository import FIRST_ID, InMemoryRepository
from log_client import LogClient
from server import build_server
from storage import LogStorage


class DeadLog(LogClient):
    def __init__(self):
        super().__init__(address="localhost:1", timeout=0.5)


@pytest.fixture
def log_server():
    db = os.path.join(tempfile.mkdtemp(), "log.db")
    storage = LogStorage(db)
    server, port = build_server(storage, "127.0.0.1:0")
    server.start()
    yield storage, f"127.0.0.1:{port}"
    server.stop(0)


async def test_post_get_302_y_evento(log_server):
    storage, addr = log_server
    app = create_app(InMemoryRepository(), LogClient(addr))
    async with AsyncTestClient(app) as c:
        r = await c.post("/", json={"url": "https://example.com/a"})
        assert r.status_code == 201
        h = r.json()["hash"]
        r = await c.get(f"/{h}", follow_redirects=False)
        assert r.status_code == 302
        assert r.headers["location"] == "https://example.com/a"
        for _ in range(50):
            if storage.count() == 1:
                break
            import asyncio
            await asyncio.sleep(0.1)
        assert storage.count() == 1


async def test_primer_id_y_url_repetida():
    repo = InMemoryRepository()
    assert repo.create("https://a.cl").id == FIRST_ID
    assert repo.create("https://a.cl").id == FIRST_ID


async def test_get_inexistente_404_y_post_invalido_400():
    app = create_app(InMemoryRepository(), DeadLog())
    async with AsyncTestClient(app) as c:
        assert (await c.get("/nope", follow_redirects=False)).status_code == 404
        assert (await c.post("/", json={"url": "no-es-url"})).status_code == 400


async def test_log_caido_no_afecta_redireccion():
    app = create_app(InMemoryRepository(), DeadLog())
    async with AsyncTestClient(app) as c:
        h = (await c.post("/", json={"url": "https://example.com"})).json()["hash"]
        r = await c.get(f"/{h}", follow_redirects=False)
        assert r.status_code == 302
