import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "api"))

from main import app  # noqa: E402

client = TestClient(app)
SCHEMA = json.loads((RAIZ / "contracts" / "detalle_sismo.schema.json").read_text())


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_detalle_existente_tiene_todos_los_campos_del_schema():
    r = client.get("/sismos/2026-10-08-1532-valparaiso")
    assert r.status_code == 200
    assert set(r.json()) == set(SCHEMA["required"])


def test_idempotente():
    a = client.get("/sismos/2026-10-08-1601-iquique").json()
    b = client.get("/sismos/2026-10-08-1601-iquique").json()
    assert a == b


def test_404():
    r = client.get("/sismos/2026-10-08-1620-id-inexistente")
    assert r.status_code == 404
    assert r.json() == {"detail": "Sismo no encontrado"}


def test_ids_del_publisher_estan_en_dataset_salvo_el_inexistente():
    src = (RAIZ / "publisher" / "publisher.py").read_text()
    for sid in ["1532-valparaiso", "1545-talca", "1601-iquique", "1612-antofagasta"]:
        assert client.get(f"/sismos/2026-10-08-{sid}").status_code == 200
        assert sid in src
