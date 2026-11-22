import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
for p in (ROOT, os.path.join(ROOT, "shortener_v2")):
    sys.path.insert(0, p)

import pytest
from litestar.testing import AsyncTestClient

from common.repository import FIRST_ID, InMemoryRepository
from common.sqlite_repository import SQLiteRepository

# Importar la v2 sin que cree la app por defecto (ni la BD en disco).
os.environ["SHORTENER_AUTOSTART"] = "0"
import importlib.util

_spec = importlib.util.spec_from_file_location(
    "shortener_v2_app", os.path.join(ROOT, "shortener_v2", "app.py")
)
v2 = importlib.util.module_from_spec(_spec)
sys.modules["shortener_v2_app"] = v2  # (se carga por ruta: v1 también tiene un módulo 'app')
_spec.loader.exec_module(v2)

from cache import TTLCache  # noqa: E402

URL = "https://example.com/a"


class SpyRepo(InMemoryRepository):
    def __init__(self):
        super().__init__()
        self.get_calls = 0

    def get_by_hash(self, hash):
        self.get_calls += 1
        return super().get_by_hash(hash)


def make_app(repo=None, limit=1000, **kw):
    return v2.create_app(repo or SpyRepo(), rate_limit_count=limit, **kw)


async def test_post_crea_y_repetido_devuelve_mismo_hash():
    async with AsyncTestClient(make_app()) as c:
        r1 = await c.post("/", json={"url": URL})
        r2 = await c.post("/", json={"url": URL})
        assert r1.status_code == 201
        assert r1.json()["hash"] == r2.json()["hash"]
        assert r1.json()["long_url"] == URL


async def test_get_301_location_y_404():
    async with AsyncTestClient(make_app()) as c:
        h = (await c.post("/", json={"url": URL})).json()["hash"]
        r = await c.get(f"/{h}", follow_redirects=False)
        assert r.status_code == 301
        assert r.headers["location"] == URL
        assert (await c.get("/inexistente", follow_redirects=False)).status_code == 404


async def test_post_invalido_400():
    async with AsyncTestClient(make_app()) as c:
        assert (await c.post("/", json={"url": "no-es-url"})).status_code == 400
        assert (await c.post("/", json={"url": "ftp://x.cl"})).status_code == 400


async def test_rate_limit_429_con_retry_after():
    async with AsyncTestClient(make_app(limit=10)) as c:
        for _ in range(10):
            assert (await c.get("/x", follow_redirects=False)).status_code == 404
        r = await c.get("/x", follow_redirects=False)  # la petición 11
        assert r.status_code == 429
        assert "retry-after" in r.headers


async def test_segundo_get_es_hit_y_no_consulta_bd():
    repo = SpyRepo()
    async with AsyncTestClient(make_app(repo)) as c:
        h = (await c.post("/", json={"url": URL})).json()["hash"]
        r1 = await c.get(f"/{h}", follow_redirects=False)
        r2 = await c.get(f"/{h}", follow_redirects=False)
        assert r1.headers["x-cache"] == "MISS"
        assert r2.headers["x-cache"] == "HIT"
        assert r2.headers["location"] == URL
        assert repo.get_calls == 1


async def test_404_no_se_cachea_y_post_invalida():
    # El hash 'futuro' aún no existe: 404 (sin negative caching).
    import base62

    repo = SpyRepo()
    future = base62.encode(FIRST_ID)
    async with AsyncTestClient(make_app(repo)) as c:
        assert (await c.get(f"/{future}", follow_redirects=False)).status_code == 404
        h = (await c.post("/", json={"url": URL})).json()["hash"]
        assert h == future
        r = await c.get(f"/{h}", follow_redirects=False)
        assert r.status_code == 301 and r.headers["x-cache"] == "MISS"


async def test_post_invalida_entrada_cacheada():
    cache = TTLCache(10, 60)
    repo = SpyRepo()
    async with AsyncTestClient(make_app(repo, cache=cache)) as c:
        h = (await c.post("/", json={"url": URL})).json()["hash"]
        await c.get(f"/{h}", follow_redirects=False)
        assert await cache.get(h) == URL
        await c.post("/", json={"url": URL})  # repetir el POST invalida la entrada
        assert await cache.get(h) is None


async def test_cache_lru_y_ttl():
    now = [0.0]
    cache = TTLCache(maxsize=2, ttl=10, clock=lambda: now[0])
    await cache.set("a", "1")
    await cache.set("b", "2")
    await cache.get("a")  # 'a' pasa a ser el más reciente
    await cache.set("c", "3")  # expulsa 'b'
    assert await cache.get("b") is None and await cache.get("a") == "1"
    now[0] = 11
    assert await cache.get("a") is None  # expiró


async def test_sqlite_repository(tmp_path):
    repo = SQLiteRepository(str(tmp_path / "t.db"))
    e = repo.create(URL)
    assert e.id == FIRST_ID and repo.create(URL) == e
    assert repo.create("https://b.cl").id == FIRST_ID + 1
    assert repo.get_by_hash(e.hash).long_url == URL
    assert repo.get_by_hash("zzz") is None
    repo2 = SQLiteRepository(str(tmp_path / "t.db"))  # persiste entre aperturas
    assert repo2.get_by_hash(e.hash) == e
