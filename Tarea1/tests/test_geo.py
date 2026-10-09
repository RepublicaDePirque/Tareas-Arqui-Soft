"""Distancias a las 5 ciudades según la tabla de escenarios (tolerancia ±5 km)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "subscriber"))
from geo import CIUDADES, UMBRAL_KM, es_de_interes, haversine_km  # noqa: E402

TOL_KM = 5

# (epicentro, {ciudad: distancia esperada km}) para las ciudades con d < 500 km
ESCENARIOS_CERCANAS = [
    ((-33.12, -71.85), {"valparaiso": 23, "coquimbo": 355, "concepcion": 426}),
    ((-35.43, -71.67), {"concepcion": 199, "valparaiso": 266}),
    ((-20.21, -70.15), {"arica": 194}),
]
# (epicentro, ciudad excluida, distancia esperada km)
ESCENARIOS_LEJANAS = [
    ((-35.43, -71.67), "coquimbo", 610),
    ((-23.65, -70.40), "arica", 576),
]


@pytest.mark.parametrize("epicentro,esperadas", ESCENARIOS_CERCANAS)
def test_ciudades_interesadas(epicentro, esperadas):
    for ciudad, esperado in esperadas.items():
        lat, lon = CIUDADES[ciudad]
        assert haversine_km(lat, lon, *epicentro) == pytest.approx(esperado, abs=TOL_KM)
    interesadas = {c for c, (lat, lon) in CIUDADES.items() if es_de_interes(lat, lon, *epicentro)}
    assert interesadas == set(esperadas)


@pytest.mark.parametrize("epicentro,ciudad,esperado", ESCENARIOS_LEJANAS)
def test_ciudades_excluidas(epicentro, ciudad, esperado):
    lat, lon = CIUDADES[ciudad]
    assert haversine_km(lat, lon, *epicentro) == pytest.approx(esperado, abs=TOL_KM)
    assert not es_de_interes(lat, lon, *epicentro)


def test_antofagasta_no_interesa_a_nadie():
    assert not any(es_de_interes(lat, lon, -23.65, -70.40) for lat, lon in CIUDADES.values())


def test_umbral_estricto():
    assert not es_de_interes(0, 0, 0, 0, umbral_km=0)
    assert UMBRAL_KM == 500
