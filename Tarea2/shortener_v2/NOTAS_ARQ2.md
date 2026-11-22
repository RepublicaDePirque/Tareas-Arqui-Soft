# Arquitectura 2 — Shortener v2 (notas del Integrante B)

Un único componente `http_endpoint` "Shortener v2", en su propio nodo, con su propia
"Shortener DB". Sin servicio Log ni gRPC.

- `POST /` `{"url": "https://..."}` → `201` con `{hash, short_url, long_url}`. Misma URL ⇒ mismo hash.
  URL inválida (no http/https o sin host) ⇒ `400`.
- `GET /{hash}` → `301` con `Location: <long_url>` y header `X-Cache: HIT|MISS`; `404` si no existe.
- Rate limiter (táctica *Controlar arribo de eventos*) y caché (*Mantener múltiples copias de datos*).

## Cómo levantarla

```bash
cd Tarea2
./scripts/dev_certs.sh                                  # certificado autofirmado en certs/
docker compose -f docker-compose.v2.yml up --build      # solo arquitectura 2, https://localhost:8443
```

Sin Docker (Python 3.11+):

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r shortener_v2/requirements.txt
cd shortener_v2 && SSL_CERTFILE=../certs/localhost.pem SSL_KEYFILE=../certs/localhost.key python main.py
```

Puerto por defecto **8443** (HTTPS). La v1 usa 8000, así que pueden correr a la vez.
El compose de la v2 es un archivo aparte para no alterar `docker-compose.yml` de la arquitectura 1.

## Variables de entorno

| Variable | Defecto | Descripción |
|---|---|---|
| `PORT` / `HOST` | `8443` / `0.0.0.0` | Dirección de escucha |
| `BASE_URL` | `https://localhost:8443` | Prefijo de `short_url` |
| `DB_PATH` | `shortener_v2.db` | SQLite propia de la v2 |
| `SSL_CERTFILE` / `SSL_KEYFILE` | `certs/localhost.pem` / `certs/localhost.key` | Certificado y llave |
| `RATE_LIMIT_COUNT` | `10` | Peticiones permitidas por IP en la ventana |
| `RATE_LIMIT_UNIT` | `minute` | Ventana: `second`, `minute`, `hour` o `day` |
| `CACHE_MAXSIZE` | `1024` | Máximo de entradas (LRU) |
| `CACHE_TTL` | `300` | Segundos de vida de cada entrada |

## Probar

```bash
curl -sk -X POST https://localhost:8443/ -H 'content-type: application/json' \
     -d '{"url":"https://example.com"}'
# GET mostrando solo headers (301, Location, X-Cache). Se repite: 1º MISS, 2º HIT.
curl -sk -D - -o /dev/null https://localhost:8443/<hash>
curl -sk -D - -o /dev/null https://localhost:8443/<hash>
# Rate limiter: tras 10 peticiones en el minuto llega el 429 (con Retry-After)
for i in $(seq 1 12); do curl -sk -o /dev/null -w "%{http_code} " https://localhost:8443/<hash>; done; echo
```

Nota: `curl -I` envía `HEAD`, que LiteStar no enruta a un handler `GET` (responde 405); por eso se usa `-D - -o /dev/null`.

## Decisiones de implementación

- **Rate limiter:** `RateLimitConfig` integrado de LiteStar 2.13 (por IP del cliente, estado en memoria),
  aplicado a todos los endpoints (GET y POST cuentan). Al exceder responde `429`. LiteStar 2.13
  solo envía `RateLimit-Reset`, así que un exception handler agrega `Retry-After` con ese valor.
  Detrás de un proxy/balanceador la IP vista sería la del proxy (habría que usar `X-Forwarded-For`).
- **Caché:** `shortener_v2/cache.py`, LRU con TTL sobre `hash -> long_url`, protegida con un `asyncio.Lock`.
  `X-Cache: HIT|MISS` en cada redirección.
- **404 no se cachean** (sin *negative caching*): el hash es determinista (base62 del id), así que un
  hash inexistente hoy puede existir tras un POST; cachear el 404 obliga a invalidar y, con varias
  réplicas, serviría 404 falsos hasta el TTL. El costo (consultas a la BD por hashes inexistentes) lo
  acota el rate limiter. Igualmente, **el POST invalida** la entrada del hash creado/devuelto.
- **Persistencia:** reutiliza la interfaz `Repository` de A (`common/repository.py`) sin modificarla; la
  implementación SQLite provisoria está en `common/sqlite_repository.py` (tupla `<id, hash, long_url>`,
  id inicial 597652313, base62, índices únicos en `hash` y `long_url`).
- **HTTPS:** uvicorn con el certificado autofirmado (`-k` en curl).
- **Importante:** la v2 se prueba con `tests/test_shortener_v2.py`.

## Trade-offs (mandante: USM)

**301 vs 302.** Con 301 el navegador cachea la redirección: se gana latencia y se reduce la carga del
servidor. A cambio se pierden los hits (no hay analítica, justo lo que resuelve la arquitectura 1) y
cuesta cambiar o borrar el destino de una URL corta ya entregada, porque los navegadores la recuerdan.

**Rate limiter.** Protege ante abuso y picos de demanda (p. ej. períodos de postulación). Pero puede
rechazar a usuarios legítimos detrás de un mismo NAT (redes de la universidad) y, al guardar su estado
en memoria, no escala a varias réplicas: cada una cuenta por separado (haría falta un store compartido).

**Caché.** Baja la latencia y la carga sobre la BD, pero consume memoria, puede servir datos obsoletos
(hasta el TTL) y, al ser local a cada proceso, no se comparte entre réplicas.

**Interacción entre las dos cachés.** Con 301 muchas peticiones repetidas ni siquiera llegan al servidor
(las resuelve el navegador), lo que reduce el beneficio de la caché del lado del servidor: ésta ayuda
sobre todo a clientes nuevos o sin caché de redirecciones.
