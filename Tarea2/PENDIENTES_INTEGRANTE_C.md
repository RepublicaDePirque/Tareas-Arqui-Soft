# Pendientes para el Integrante C (parte del Integrante B: Arquitectura 2)

## 1. Piezas provisorias a reemplazar

| Pieza | Dónde | Qué hacer |
|---|---|---|
| Persistencia SQLite provisoria | `common/sqlite_repository.py` (clase `SQLiteRepository`) | Reemplazar por la capa definitiva. Debe implementar `common.repository.Repository`: `create(long_url) -> Entry` (idempotente: misma URL ⇒ mismo `Entry`) y `get_by_hash(hash) -> Entry | None`; ids desde 597652313 de a 1, hash = base62(id), índices únicos en `hash` y `long_url`. Es **thread-safe** (la v2 la llama con `asyncio.to_thread`). |
| Punto de enganche en la v2 | `shortener_v2/app.py::build_default_app` (línea ~73) | Cambiar solo el import/constructor ahí; `create_app(repo, ...)` no cambia. La v2 debe seguir con **su propia BD** (`DB_PATH`), distinta de la del v1 (Figura 2). |
| Certificados autofirmados | `scripts/dev_certs.sh` | Reemplazar por el script/certificados definitivos para ambas arquitecturas. Si cambian las rutas, ajustar `SSL_CERTFILE` / `SSL_KEYFILE`. Genera `certs/localhost.{pem,key}` (ignorados en `.gitignore`). |
| Carga de certificados | `shortener_v2/main.py` (líneas ~6-7) | Mantener los nombres de variable o actualizar `docker-compose.v2.yml` (monta `./certs` en `/certs`). |

## 2. Refactors que dejé pendientes (no toqué código de A)

- `shortener_v1/app.py::build_default_app` aún usa `InMemoryRepository` (tiene su propio `TODO` sin etiqueta de C): usar la misma capa definitiva que la v2.
- `InMemoryRepository` de `common/repository.py` queda solo para tests; la v2 y el v1 deberían compartir la implementación definitiva.
- El v1 corre en HTTP (8000); falta HTTPS con los certificados comunes (la v2 ya usa HTTPS en 8443).
- `docker-compose.v2.yml` es un archivo aparte para no alterar el de A; se pueden unir en uno solo (con perfiles) si se prefiere.
- `README.md` de la raíz de Tarea2: la sección "Arquitectura 2" dice "Pendiente (Integrante B)".

## 3. Documentación a copiar

De `shortener_v2/NOTAS_ARQ2.md`:
- Al **README**: "Cómo levantarla", tabla de variables de entorno, sección "Probar" (curl) y "Decisiones de implementación" (rate limiter, caché, 404 sin caché, `Retry-After`, `curl -I` ⇒ 405).
- Al **archivo de trade-offs**: sección "Trade-offs" completa (301 vs 302, rate limiter, caché, interacción de cachés).

## 4. Pruebas de integración comunes a extender

- Ambas arquitecturas: POST idempotente, GET redirige (302 en v1, 301 en v2), 404, 400.
- Contra la BD definitiva: reiniciar el servicio y verificar que los hashes persisten; unicidad de `hash` y `long_url`; primer id 597652313.
- v2 sobre HTTPS real (`curl -k` / `httpx(verify=False)`): `X-Cache` MISS→HIT y 429 tras `RATE_LIMIT_COUNT` peticiones.
- Referencia: `tests/test_shortener_v2.py` (usa `TestClient`, repo espía y límite configurable vía `create_app(rate_limit_count=...)`).

## 5. `TODO(Integrante C)` en el código

```
common/sqlite_repository.py:3     persistencia provisoria
shortener_v2/app.py:73            build_default_app: cambiar el repositorio
shortener_v2/main.py:6            rutas de certificados definitivos
scripts/dev_certs.sh:2            script de certificados provisorio
```
(Regenerar con `grep -rn "TODO(Integrante C)" .`)

## 6. Notas

- No se probó el build de Docker de `docker-compose.v2.yml` (solo se ejecutó la v2 localmente con Python 3.11 y HTTPS real).
- Rate limiter y caché son locales al proceso: no escalan a varias réplicas sin un store compartido (ver trade-offs).
