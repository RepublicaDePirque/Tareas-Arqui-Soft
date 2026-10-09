"""Dataset en memoria del servicio Datos Sismos.

DATOS FICTICIOS DE PRUEBA: no son sismos reales. Solo siguen la estructura de
los informes de sismologia.cl. Los ids calzan con los de publisher/publisher.py;
'2026-10-08-1620-id-inexistente' no está a propósito (escenario 404).
"""

SISMOS = {
    "2026-10-08-1532-valparaiso": {
        "id": "2026-10-08-1532-valparaiso",
        "fecha_local": "2026-10-08T15:32:10-03:00",
        "fecha_utc": "2026-10-08T18:32:10Z",
        "latitud": -33.12,
        "longitud": -71.85,
        "profundidad_km": 35.0,
        "magnitud": 5.4,
        "tipo_magnitud": "Mw",
        "referencia_geografica": "25 km al O de Valparaíso",
    },
    "2026-10-08-1545-talca": {
        "id": "2026-10-08-1545-talca",
        "fecha_local": "2026-10-08T15:45:02-03:00",
        "fecha_utc": "2026-10-08T18:45:02Z",
        "latitud": -35.43,
        "longitud": -71.67,
        "profundidad_km": 48.0,
        "magnitud": 4.8,
        "tipo_magnitud": "Mw",
        "referencia_geografica": "18 km al SE de Talca",
    },
    "2026-10-08-1601-iquique": {
        "id": "2026-10-08-1601-iquique",
        "fecha_local": "2026-10-08T16:01:37-03:00",
        "fecha_utc": "2026-10-08T19:01:37Z",
        "latitud": -20.21,
        "longitud": -70.15,
        "profundidad_km": 22.0,
        "magnitud": 5.1,
        "tipo_magnitud": "Mw",
        "referencia_geografica": "12 km al S de Iquique",
    },
    "2026-10-08-1612-antofagasta": {
        "id": "2026-10-08-1612-antofagasta",
        "fecha_local": "2026-10-08T16:12:54-03:00",
        "fecha_utc": "2026-10-08T19:12:54Z",
        "latitud": -23.65,
        "longitud": -70.40,
        "profundidad_km": 30.0,
        "magnitud": 3.9,
        "tipo_magnitud": "Ml",
        "referencia_geografica": "20 km al N de Antofagasta",
    },
}
