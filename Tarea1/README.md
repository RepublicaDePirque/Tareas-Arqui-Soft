# Tarea 1 INF326 — Notificación de sismos

Publish-subscribe con RabbitMQ y modelo pull hacia un servicio HTTP (FastAPI).

## Integrantes

| Nombre | Rol |
|---|---|
| _(completar)_ | A — Mensajería e infraestructura (`docker-compose.yml`, `publisher/`) |
| _(completar)_ | B — Servicio HTTP y datos (`api/`) |
| _(completar)_ | C — Subscribers, pruebas y documentación (`subscriber/`, `tests/`, `README.md`) |

## Prerrequisitos

- Docker y Docker Compose
- (solo para los tests) Python 3.11+ y `pytest`

## Ejecución

```bash
docker compose up --build
```

El publisher envía los 5 escenarios de prueba en secuencia (`--demo`). Para publicar un evento puntual:

```bash
docker compose run --rm publisher --id 2026-10-08-1532-valparaiso --lat -33.12 --lon -71.85
```

Tests de distancia:

```bash
pip install pytest && pytest tests
```

## Consideraciones de implementación

**Contrato de mensajes.** El evento publicado solo lleva `id`, `latitud` y `longitud` (`contracts/evento_sismo.schema.json`): lo mínimo para decidir el interés y luego pedir el detalle. Magnitud, fecha, etc. se obtienen con `GET /sismos/{id}` solo si el subscriber está interesado.

**Topología.** Exchange `sismos` (fanout, durable); una cola durable por ciudad (`sismos.arica`, `sismos.coquimbo`, …) ligada al exchange; mensajes persistentes y ack manual (at-least-once).

**Subscriber.** Un único código/imagen (`subscriber/`) instanciado 5 veces con las variables `CIUDAD`, `LAT`, `LON` (más `RABBITMQ_URL` y `API_URL`). Coordenadas del enunciado:

| Ciudad | `CIUDAD` | `LAT` | `LON` |
|---|---|---|---|
| Arica | arica | -18.4746 | -70.29792 |
| Coquimbo | coquimbo | -29.95332 | -71.33947 |
| Valparaíso | valparaiso | -33.036 | -71.62963 |
| Concepción | concepcion | -36.82699 | -73.04977 |
| Punta Arenas | punta_arenas | -53.16282 | -70.90922 |

**Distancia.** Fórmula de haversine propia (`subscriber/geo.py`), radio terrestre 6.371 km. Un sismo es de interés si `d < 500 km` (estricto). Se eligió haversine sobre `geopy.distance.geodesic` para no agregar dependencias; el error frente al elipsoide (~0,5 %) es irrelevante frente a un umbral de 500 km. `tests/test_geo.py` reproduce las distancias de los escenarios con tolerancia de ±5 km.

**Manejo de errores en el subscriber.**
- Id inexistente (404): se registra el error y se hace ack, sin caerse.
- API caída o error de red/5xx: 3 intentos con espera creciente; si fallan, se registra el fallo y se hace ack (reentregar el mismo evento inmediatamente no lo arreglaría y bloquearía la cola).
- Mensaje mal formado: se registra y se hace ack.
- Si RabbitMQ aún no está disponible al arrancar, se reintenta la conexión hasta 30 veces.

**Supuestos.** Los datos de sismos viven en memoria en la API; el procesamiento es idempotente (pedir dos veces el mismo detalle es inofensivo).

## Uso de IA

_(completar según la política del curso: se usó Claude Code para implementar `subscriber/` y `tests/`, y Claude para ordenar ideas de la discusión; el equipo revisó y entiende el código.)_
