# Tarea 2 — INF326 Arquitectura de Software

Acortador de URLs en dos arquitecturas, ambas con LiteStar y HTTPS:

1. **Arquitectura 1:** shortener v1 (redirección 302) que notifica cada acceso a un servicio
   **Log** por gRPC.
2. **Arquitectura 2:** shortener v2 (redirección 301) con rate limiter y caché.

La discusión de trade-offs y la respuesta al bonus están en [`TRADEOFFS.md`](TRADEOFFS.md).

## Integrantes

| Nombre | Rol USM | Componente |
|---|---|---|
| Pía Correa | 202273042-0 | A — Arquitectura 1 (shortener v1 + servicio Log) |
| Agustín Venegas | 202273104-4 | B — Arquitectura 2 (shortener v2: 301, rate limiter y caché) |
| Giuseppe Queirolo | 202273112-5 | C — Persistencia común, certificados, pruebas comunes y documentación |

## Estructura

```
proto/            contrato gRPC (evento url hit)
common/           interfaz Repository y repositorio SQLite <id, hash, long_url>
log_service/      servicio gRPC Log y su SQLite
shortener_v1/     arquitectura 1: app LiteStar (302) y cliente gRPC
shortener_v2/     arquitectura 2: app LiteStar (301), rate limiter y caché
scripts/          generación del certificado autofirmado
tests/            pruebas de cada arquitectura y pruebas comunes
docker-compose.yml       despliegue de la arquitectura 1
docker-compose.v2.yml    despliegue de la arquitectura 2
TRADEOFFS.md             discusión de trade-offs y bonus
```

## API (común a ambas versiones)

- **`POST /`** con `{"url": "https://..."}` responde `201` con `hash`, `short_url` y `long_url`.
  Rechaza URLs que no sean http(s) con `400`. Una misma URL devuelve siempre el mismo hash.
- **`GET /{hash}`** redirige a la URL original (`302` en v1, `301` en v2), o responde `404`
  si el hash no existe.

## Arquitectura 1

```
POST /  ──► shortener v1 ──► Shortener DB <id, hash, long_url>
GET /{hash} ─► 302 + Location: long_url
                  │ asíncrono (timeout 2 s, errores solo se registran)
                  ▼  gRPC  Log.RegisterHit(UrlHit)
             servicio Log ──► Log DB (url_hits)
```

- **Contrato gRPC** ([`proto/log.proto`](proto/log.proto)): `UrlHit { timestamp, url }` y
  `Log.RegisterHit(UrlHit) returns (LogAck)`.
- Después de resolver el hash, el GET dispara el evento *url hit* sin esperar su resultado.
- **Tolerancia a fallas:** si el servicio Log no responde, el cliente registra un warning y
  el usuario igual es redirigido. El evento se pierde mientras Log esté caído.

## Arquitectura 2

```
POST /  ──► rate limiter ──► shortener v2 ──► Shortener DB (propia)
                                 │ invalida caché[hash]
GET /{hash} ─► rate limiter ─► caché LRU+TTL ──(MISS)──► Shortener DB
                                 └─► 301 + Location: long_url + X-Cache: HIT|MISS
```

- **Rate limiter** (táctica *Controlar arribo de eventos*): `RateLimitConfig` de LiteStar, 10
  peticiones por minuto por IP en todos los endpoints. Al excederse responde `429` con
  `Retry-After`.
- **Caché** (táctica *Mantener múltiples copias de datos*): LRU con TTL sobre `hash → long_url`
  ([`shortener_v2/cache.py`](shortener_v2/cache.py)). El header `X-Cache` indica si hubo HIT o MISS.
  El POST invalida la entrada del hash, y los 404 no se cachean.

## Prerrequisitos

- Docker y Docker Compose v2.
- OpenSSL, para generar el certificado.
- (Opcional, para los tests o para correr sin Docker) Python 3.11–3.13. `grpcio==1.68.1` no
  publica wheels para 3.14.

## Ejecución

### 1. Certificado autofirmado (una vez, para ambas arquitecturas)

```bash
cd Tarea2
./scripts/dev_certs.sh
```

El script genera `certs/localhost.pem` y `certs/localhost.key` (no se versionan), válidos para
`localhost` y `127.0.0.1` durante 365 días. Ambos compose montan `./certs` en `/certs`. Como el
certificado no es reconocido por el navegador, hay que usar `curl -k` o aceptar la advertencia.

### 2. Arquitectura 1

```bash
docker compose up --build
```

Levanta el shortener v1 en **https://localhost:8000** y el servicio Log en el puerto 50051. Cada
uno guarda su base en un volumen propio. Los archivos `*_pb2*.py` se generan al construir las
imágenes. Para detener todo: `docker compose down` (agregar `-v` para borrar las bases).

```bash
curl -k -X POST https://localhost:8000/ -H 'content-type: application/json' \
     -d '{"url":"https://www.usm.cl/informatica/"}'
curl -ki https://localhost:8000/eRgfR     # 302 + Location
docker compose logs log                   # línea url_hit con timestamp y URL
```

### 3. Arquitectura 2

```bash
docker compose -f docker-compose.v2.yml up --build
```

Levanta el shortener v2 en **https://localhost:8443** con su propia base. Usa puertos distintos
a la v1, así que ambas arquitecturas pueden correr a la vez.

```bash
curl -sk -X POST https://localhost:8443/ -H 'content-type: application/json' \
     -d '{"url":"https://www.usm.cl/informatica/"}'
# Dos GET seguidos: 301 con X-Cache MISS y luego HIT.
curl -sk -D - -o /dev/null https://localhost:8443/eRgfR
curl -sk -D - -o /dev/null https://localhost:8443/eRgfR
# Rate limiter: tras 10 peticiones en el minuto responde 429 (con Retry-After).
for i in $(seq 1 12); do curl -sk -o /dev/null -w "%{http_code} " https://localhost:8443/eRgfR; done; echo
```

`curl -I` envía `HEAD`, que LiteStar no enruta a un handler `GET` (responde 405). Por eso se
usa `-D - -o /dev/null`.

### Variables de entorno

| Variable | Servicio | Defecto | Descripción |
|---|---|---|---|
| `BASE_URL` | v1 / v2 | `https://localhost:8000` / `https://localhost:8443` | Prefijo de `short_url` |
| `DB_PATH` | v1 / v2 | `shortener_v1.db` / `shortener_v2.db` | SQLite de cada shortener |
| `LOG_ADDR` | v1 | `log:50051` | Dirección del servicio Log |
| `LOG_DB_PATH` | Log | `/data/log.db` | SQLite del servicio Log |
| `PORT` / `HOST` | v2 | `8443` / `0.0.0.0` | Dirección de escucha |
| `SSL_CERTFILE` / `SSL_KEYFILE` | v2 | `certs/localhost.pem` / `certs/localhost.key` | Certificado y llave |
| `RATE_LIMIT_COUNT` | v2 | `10` | Peticiones permitidas por IP en la ventana |
| `RATE_LIMIT_UNIT` | v2 | `minute` | Ventana: `second`, `minute`, `hour` o `day` |
| `CACHE_MAXSIZE` | v2 | `1024` | Máximo de entradas de la caché |
| `CACHE_TTL` | v2 | `300` | Segundos de vida de cada entrada |

## Pruebas

```bash
cd Tarea2
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r shortener_v1/requirements.txt pytest pytest-asyncio
python -m grpc_tools.protoc -I proto --python_out=shortener_v1 --grpc_python_out=shortener_v1 proto/log.proto
cp shortener_v1/log_pb2*.py log_service/
python -m pytest -q tests
```

`shortener_v1/requirements.txt` incluye todas las dependencias de la v2.

- `tests/test_arquitectura1.py`: POST + GET 302 con el evento llegando a Log, 404/400 y
  redirección con Log caído.
- `tests/test_shortener_v2.py`: GET 301, 429 con `Retry-After`, caché HIT/MISS, LRU/TTL e
  invalidación al crear.
- `tests/test_comun.py`: las mismas pruebas para ambas arquitecturas sobre el repositorio SQLite
  (POST idempotente, redirección, 404, 400 y persistencia tras reiniciar). También verifica
  que los ids son correlativos desde 597652313, los índices únicos, que no hay colisiones de
  base62 en 100.000 ids consecutivos y que la creación concurrente desde dos conexiones no
  repite ids.

## Consideraciones de implementación

- **Persistencia común** ([`common/sqlite_repository.py`](common/sqlite_repository.py)): ambos
  shortener usan el mismo `SQLiteRepository`, cada uno con su propia BD, como en las figuras del
  enunciado. La tabla `urls(id, hash, long_url)` tiene índices únicos sobre `hash` y `long_url`.
  Las arquitecturas solo dependen de la interfaz `Repository` (`common/repository.py`).
  `InMemoryRepository` queda para tests.
- **Ids y hashes:** el primer id es 597652313 (hash `eRgfR`, como el ejemplo del enunciado) y
  cada nuevo id suma 1. El id se calcula como `MAX(id) + 1` dentro de `BEGIN IMMEDIATE`, que
  toma el lock de escritura de SQLite. Así ni dos hilos ni dos procesos pueden asignar el mismo
  id. El hash es `base62(id)` (pybase62), una biyección: ids únicos implican hashes únicos.
- **Idempotencia:** si la `long_url` ya existe, el POST devuelve la tupla existente en vez de
  crear otra.
- **HTTPS:** v1 (uvicorn con `--ssl-*`) y v2 (`shortener_v2/main.py`) usan el mismo certificado
  autofirmado de `scripts/dev_certs.sh`. La conexión gRPC entre v1 y Log es interna al nodo de
  despliegue y va sin TLS.
- **Canal gRPC perezoso:** se crea en el primer uso para quedar atado al event loop de
  uvicorn. Crearlo al importar hacía fallar el envío de eventos.
- **Evento asíncrono:** se lanza con `asyncio.create_task` y no afecta la latencia del 302.
- **Rate limiter y caché en memoria:** son locales al proceso. Con varias réplicas harían falta
  un store compartido (ver [`TRADEOFFS.md`](TRADEOFFS.md)).
- **Volúmenes en Fedora/RHEL:** el montaje de `./certs` usa la opción `z` para que SELinux permita
  leerlo desde el contenedor. En otros sistemas no tiene efecto.

## Uso de IA

Se usó Claude (chat y Claude Code) como apoyo, principalmente para:

- **Planificación:** repartir el trabajo entre los integrantes y definir el orden de las tareas.
- **Código y pruebas:** revisar el repositorio SQLite buscando condiciones de carrera al asignar
  ids, integrarlo en ambas arquitecturas, habilitar HTTPS en la v1 y escribir las pruebas comunes.
- **Redacción:** ordenar y revisar los borradores de este README y de `TRADEOFFS.md`, que el
  equipo revisó y adaptó.

Todos los integrantes revisaron y entienden el código entregado.
