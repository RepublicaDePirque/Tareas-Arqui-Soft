"""Distancia geodésica (haversine) y filtro de interés del subscriber."""
from math import asin, cos, radians, sin, sqrt

RADIO_TIERRA_KM = 6371.0
UMBRAL_KM = 500.0

CIUDADES = {
    "arica": (-18.4746, -70.29792),
    "coquimbo": (-29.95332, -71.33947),
    "valparaiso": (-33.036, -71.62963),
    "concepcion": (-36.82699, -73.04977),
    "punta_arenas": (-53.16282, -70.90922),
}


def haversine_km(lat1, lon1, lat2, lon2):
    """Distancia de círculo máximo en km entre dos puntos (grados)."""
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = phi2 - phi1
    dlmb = radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(dlmb / 2) ** 2
    return 2 * RADIO_TIERRA_KM * asin(sqrt(a))


def es_de_interes(lat_ciudad, lon_ciudad, lat_sismo, lon_sismo, umbral_km=UMBRAL_KM):
    """Un sismo interesa solo si está a menos de `umbral_km` (estricto)."""
    return haversine_km(lat_ciudad, lon_ciudad, lat_sismo, lon_sismo) < umbral_km
