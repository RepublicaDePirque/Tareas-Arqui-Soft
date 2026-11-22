"""Pruebas comunes a ambas arquitecturas sobre el repositorio SQLite compartido."""
import importlib.util
import os
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(__file__), "..")
for p in (ROOT, os.path.join(ROOT, "shortener_v1"), os.path.join(ROOT, "shortener_v2")):
    sys.path.insert(0, p)
os.environ["SHORTENER_AUTOSTART"] = "0"

import base62
import pytest
from litestar.testing import AsyncTestClient

from common.repository import FIRST_ID
from common.sqlite_repository import SQLiteRepository


def _load(name, folder):
    # Ambas versiones tienen un módulo 'app': se cargan por ruta con nombres distintos.
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, folder, "app.py"))
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


v1 = _load("shortener_v1_app", "shortener_v1")
v2 = _load("shortener_v2_app", "shortener_v2")


class NoLog:
    async def record_hit(self, url):
        return True


ARQUITECTURAS = {
    "v1": (lambda repo: v1.create_app(repo, NoLog()), 302),
    "v2": (lambda repo: v2.create_app(repo, rate_limit_count=1000), 301),
}
URL = "https://www.usm.cl/informatica/postulaciones-a-postgrado/2025/"


@pytest.fixture(params=ARQUITECTURAS)
def arq(request, tmp_path):
    make, code = ARQUITECTURAS[request.param]
    return make, code, str(tmp_path / "shortener.db")


async def test_post_idempotente_redirige_404_400(arq):
    make, code, db = arq
    async with AsyncTestClient(make(SQLiteRepository(db))) as c:
        r1 = await c.post("/", json={"url": URL})
        r2 = await c.post("/", json={"url": URL})
        assert r1.status_code == 201 and r1.json() == r2.json()
        assert r1.json()["hash"] == base62.encode(FIRST_ID)
        r = await c.get(f"/{r1.json()['hash']}", follow_redirects=False)
        assert r.status_code == code and r.headers["location"] == URL
        assert (await c.get("/noexiste", follow_redirects=False)).status_code == 404
        assert (await c.post("/", json={"url": "usm.cl"})).status_code == 400


async def test_hash_persiste_tras_reinicio(arq):
    make, code, db = arq
    async with AsyncTestClient(make(SQLiteRepository(db))) as c:
        h = (await c.post("/", json={"url": URL})).json()["hash"]
    async with AsyncTestClient(make(SQLiteRepository(db))) as c:  # "reinicio": nueva app y conexión
        r = await c.get(f"/{h}", follow_redirects=False)
        assert r.status_code == code and r.headers["location"] == URL


def test_ids_correlativos_desde_597652313(tmp_path):
    repo = SQLiteRepository(str(tmp_path / "t.db"))
    ids = [repo.create(f"https://usm.cl/{i}").id for i in range(3)]
    assert ids == [FIRST_ID, FIRST_ID + 1, FIRST_ID + 2]


def test_indices_unicos_hash_y_long_url(tmp_path):
    db = str(tmp_path / "t.db")
    e = SQLiteRepository(db).create(URL)
    con = sqlite3.connect(db)
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO urls VALUES (?, ?, ?)", (e.id + 1, e.hash, "https://otra.cl"))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO urls VALUES (?, ?, ?)", (e.id + 1, "otro", URL))


def test_base62_sin_colisiones_100000_ids():
    ids = range(FIRST_ID, FIRST_ID + 100_000)
    hashes = {base62.encode(i) for i in ids}
    assert len(hashes) == len(ids)
    assert all(base62.decode(base62.encode(i)) == i for i in ids[:1000])


def test_creacion_concurrente_sin_ids_repetidos(tmp_path):
    # Dos repositorios (dos conexiones, como dos procesos) creando a la vez sobre la misma BD.
    db = str(tmp_path / "t.db")
    repos = [SQLiteRepository(db), SQLiteRepository(db)]
    urls = [f"https://usm.cl/{i}" for i in range(200)] * 2  # cada URL se pide dos veces
    with ThreadPoolExecutor(16) as pool:
        entries = list(pool.map(lambda iu: repos[iu[0] % 2].create(iu[1]), enumerate(urls)))
    by_url = {}
    for e in entries:
        assert by_url.setdefault(e.long_url, e) == e  # misma URL => misma tupla
    assert sorted(e.id for e in by_url.values()) == list(range(FIRST_ID, FIRST_ID + 200))
    assert len({e.hash for e in by_url.values()}) == 200
