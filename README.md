# Tarea 1 — INF326 Arquitectura de Software

Sistema de notificación de sismos con publish-subscribe (RabbitMQ) y consulta de detalle
por pull a un servicio HTTP (FastAPI). Todo el código está en [`Tarea1/`](Tarea1/).

## Integrantes

| Nombre | Rol USM | Componente |
|---|---|---|
| Giuseppe Queirolo | 202273112-5 | A — Mensajería e infraestructura (RabbitMQ, publisher, compose) |
| Agustín Venegas | 202273104-4 | B — Servicio HTTP y datos (API FastAPI) |
| Pía Correa | 202273042-0 | C — Subscribers, pruebas y documentación |

## Arquitectura

```
Notificador Sismos ──► exchange fanout "sismos" ──► cola sismos.arica        ──► subscriber Arica
   (publisher)             (RabbitMQ)           ├─► cola sismos.coquimbo     ──► subscriber Coquimbo
                                                ├─► cola sismos.valparaiso   ──► subscriber Valparaíso
                                                ├─► cola sismos.concepcion   ──► subscriber Concepción
                                                └─► cola sismos.punta_arenas ──► subscriber Punta Arenas
                                                                                      │ si d < 500 km
                                                                                      ▼
                                                                    GET /sismos/{id}  →  API Datos Sismos
```

1. El **publisher** publica un evento mínimo en el exchange `sismos`.
2. Cada **subscriber** (una imagen, 5 instancias) tiene su propia cola durable. Calcula la
   distancia entre su ciudad y el epicentro; si es **menor a 500 km**, pide el detalle a la API.
3. La **API** responde el detalle desde un diccionario en memoria (200) o 404 si el id no existe.

### Diseño de mensajes

Evento publicado (`Tarea1/contracts/evento_sismo.schema.json`):

```json
{"id": "2026-10-08-1532-valparaiso", "latitud": -33.12, "longitud": -71.85}
```

Solo lleva lo que el subscriber usa: `latitud` y `longitud` para decidir el interés e `id`
para pedir el detalle. Magnitud, hora y profundidad no se envían porque ningún subscriber las
necesita para filtrar; están en el detalle, que se obtiene por pull
(`Tarea1/contracts/detalle_sismo.schema.json`, campos según el informe de sismologia.cl).

## Prerrequisitos

- Docker y Docker Compose v2.
- (Opcional, para los tests) Python 3.11+ con `pytest`, `fastapi` y `httpx`.

## Ejecución

```bash
cd Tarea1
docker compose up --build
```

Esto levanta RabbitMQ, la API, los 5 subscribers y el publisher. Cinco segundos después de
iniciar, el publisher emite 5 eventos de prueba con 3 s entre cada uno y termina; los demás
servicios siguen corriendo. Para ver cada subscriber por separado:

```bash
docker compose logs -f subscriber-valparaiso
```

Para detener todo: `docker compose down`.

- **UI de RabbitMQ:** http://localhost:15672 (guest/guest). Si ese puerto está ocupado:
  `RABBIT_UI_PORT=15673 docker compose up --build`.
- **API:** http://localhost:8000/health y http://localhost:8000/sismos/2026-10-08-1532-valparaiso
  (documentación interactiva en `/docs`).

### Publicar un evento puntual

Con el stack arriba:

```bash
docker compose run --rm publisher --id 2026-10-08-1601-iquique --lat -20.21 --lon -70.15
```

### Resultado esperado de los escenarios de prueba

| Evento | Subscribers interesados | Detalle |
|---|---|---|
| `...-1532-valparaiso` | Valparaíso (23 km), Coquimbo (355), Concepción (426) | 200 |
| `...-1545-talca` | Concepción (199), Valparaíso (266) | 200 |
| `...-1601-iquique` | Arica (194) | 200 |
| `...-1612-antofagasta` | ninguno (Arica queda a 576 km) | no se consulta |
| `...-1620-id-inexistente` | Valparaíso, Coquimbo, Concepción | 404, se registra como ERROR |

### Tests

```bash
cd Tarea1
pytest
```

Cubren las distancias a las 5 ciudades (tolerancia ±5 km), el umbral estricto y los
endpoints de la API (200, 404, `/health`, idempotencia, campos del schema).

## Consideraciones de la implementación

- **Distancia:** fórmula de haversine propia (`subscriber/geo.py`) con radio terrestre
  6371 km. Se eligió por no agregar dependencias; para distancias de cientos de km frente a
  `geopy.distance.geodesic` (elipsoide WGS-84) la diferencia es del orden de 0,5 %, sin
  efecto práctico sobre el umbral de 500 km. El criterio es estricto (`d < 500`).
- **Exchange fanout durable + una cola durable por ciudad:** todos reciben todos los
  eventos y cada uno decide su interés. Los mensajes se publican como persistentes y los
  subscribers usan ack manual (at-least-once). La discusión está en `Tarea1/DISCUSION.md`.
- **Orden de arranque:** los subscribers declaran su cola al iniciar; el publisher espera a
  que estén arriba antes de emitir, para no perder eventos por colas inexistentes.
- **Ack tras errores del API:** si la API responde 404 o no responde tras 3 reintentos, el
  subscriber registra el error y hace ack igualmente (no reencola). Es una limitación
  conocida: ese detalle no se reintenta después.
- **Datos ficticios:** los 4 sismos del dataset en memoria (`api/datos.py`) siguen la
  estructura de sismologia.cl pero no son sismos reales. Sus ids coinciden con los del
  publisher; `...-1620-id-inexistente` no está a propósito, para probar el 404.
- **Sin base de datos:** el estado vive en memoria, como permite el enunciado.
- **Logs** en español por stdout.

## Documentación adicional

- Discusión de trade-offs y Back of the Envelope: [`Tarea1/DISCUSION.md`](Tarea1/DISCUSION.md)
- Contratos de mensajes: [`Tarea1/contracts/`](Tarea1/contracts/)

## Uso de IA

Se usó Claude (chat y Claude Code) como apoyo, principalmente para:

- **Entendimiento:** aclarar conceptos del enunciado (publish-subscribe, modelo pull,
  exchange fanout, ack manual, distancia geodésica) y los trade-offs a discutir.
- **Redacción:** ordenar y revisar los borradores de la documentación (este README y la
  discusión), que el equipo revisó y adaptó.
- **Ayuda general con el código:** revisar la entrega, integrar las ramas, completar
  `docker-compose.yml` y probar el sistema de extremo a extremo.

Todos los integrantes revisaron y entienden el código entregado.
