# Tarea 2 — INF326 Arquitectura de Software

Acortador de URLs en dos arquitecturas, ambas con LiteStar:

1. **Arquitectura 1:** shortener v1 (redirección 302) que notifica cada acceso a un servicio
   **Log** por gRPC.
2. **Arquitectura 2:** shortener v2 (redirección 301) con rate limiter y caché.

Todo el código está en [`Tarea2/`](.).

## Integrantes

| Nombre | Rol USM | Componente |
|---|---|---|
| Pía Correa | 202273042-0 | A — Arquitectura 1 (shortener v1 + servicio Log) |

## Arquitectura 1

```
POST /  ──► shortener v1 ──► repositorio <id, hash, long_url>
GET /{hash} ─► 302 + Location: long_url
                  │ asíncrono (timeout 2 s, errores solo se registran)
                  ▼  gRPC  Log.RegisterHit(UrlHit)
             servicio Log ──► SQLite propia (url_hits)
```

- **`POST /`** con `{"url": "https://..."}` responde `201` con `hash`, `short_url` y `long_url`.
  Rechaza URLs que no sean http(s) con `400`. Una misma URL devuelve siempre el mismo hash.
- **`GET /{hash}`** responde `302` hacia la URL original, o `404` si el hash no existe.
  Después de resolverlo dispara el evento *url hit* sin esperar su resultado.
- **Contrato gRPC** ([`proto/log.proto`](proto/log.proto)): `UrlHit { timestamp, url }` y
  `Log.RegisterHit(UrlHit) returns (LogAck)`.
- **Tolerancia a fallas:** si el servicio Log no responde, el cliente registra un warning y
  el usuario igual es redirigido; el evento se pierde mientras Log esté caído.

### Estructura

```
proto/            contrato gRPC
common/           interfaz Repository (+ implementación en memoria provisoria)
log_service/      servicio gRPC Log y su SQLite
shortener_v1/     app LiteStar y cliente gRPC
tests/            pruebas de la arquitectura 1
docker-compose.yml
```

## Arquitectura 2

_Pendiente (Integrante B): GET con 301, rate limiter (429) y caché con invalidación al crear._

## Prerrequisitos

- Docker y Docker Compose v2.
- (Opcional, para los tests) Python 3.11+.

## Ejecución

```bash
cd Tarea2
docker compose up --build
```

Levanta el shortener en http://localhost:8000 y el servicio Log en el puerto 50051. Cada uno
guarda su base en un volumen propio. Los archivos `*_pb2*.py` se generan al construir las
imágenes. Para detener todo: `docker compose down` (agregar `-v` para borrar las bases).

Probar:

```bash
curl -X POST localhost:8000/ -H 'content-type: application/json' -d '{"url":"https://example.com"}'
curl -i localhost:8000/<hash>
docker compose logs log
```

El último comando muestra la línea `url_hit` con timestamp y URL.

## Pruebas

```bash
cd Tarea2
python -m venv .venv && . .venv/bin/activate
pip install -r shortener_v1/requirements.txt pytest pytest-asyncio
python -m grpc_tools.protoc -I proto --python_out=shortener_v1 --grpc_python_out=shortener_v1 proto/log.proto
cp shortener_v1/log_pb2*.py log_service/
python -m pytest -q tests
```

Los 4 tests cubren POST + GET 302 con el evento llegando a Log, id inicial 597652313, 404/400
y redirección con Log caído.

## Consideraciones de implementación

- **Persistencia provisoria:** el shortener usa `InMemoryRepository` detrás de la interfaz
  `Repository` (`common/repository.py`). Se reemplazará por la capa SQLite compartida
  (índices únicos sobre `hash` y `long_url`, id inicial 597652313, hash en base62). Los datos
  del shortener no persisten entre reinicios hasta entonces.
- **Canal gRPC perezoso:** se crea en el primer uso para quedar atado al event loop de
  uvicorn; crearlo al importar hacía fallar el envío de eventos.
- **Evento asíncrono:** se lanza con `asyncio.create_task` y no afecta la latencia del 302.

## Uso de IA

(completar)
