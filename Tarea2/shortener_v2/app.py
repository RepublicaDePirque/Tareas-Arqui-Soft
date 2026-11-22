import asyncio
import logging
import os
import sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from litestar import Litestar, Request, Response, get, post
from litestar.exceptions import NotFoundException, TooManyRequestsException, ValidationException
from litestar.middleware.rate_limit import RateLimitConfig
from litestar.response import Redirect

from cache import TTLCache
from common.repository import Repository

logging.basicConfig(level=logging.INFO, format="%(asctime)s [shortener-v2] %(message)s")

BASE_URL = os.getenv("BASE_URL", "https://localhost:8443")
RATE_LIMIT_COUNT = int(os.getenv("RATE_LIMIT_COUNT", "10"))
RATE_LIMIT_UNIT = os.getenv("RATE_LIMIT_UNIT", "minute")  # second|minute|hour|day
CACHE_MAXSIZE = int(os.getenv("CACHE_MAXSIZE", "1024"))
CACHE_TTL = float(os.getenv("CACHE_TTL", "300"))
DB_PATH = os.getenv("DB_PATH", "shortener_v2.db")


def too_many_requests(request: Request, exc: TooManyRequestsException) -> Response:
    """LiteStar 2.13 envía RateLimit-Reset pero no Retry-After: lo derivamos de ahí."""
    headers = dict(exc.headers or {})
    headers["Retry-After"] = headers.get("RateLimit-Reset") or headers.get("ratelimit-reset") or "60"
    return Response({"status_code": 429, "detail": exc.detail}, status_code=429, headers=headers)


def create_app(
    repo: Repository,
    cache: TTLCache | None = None,
    rate_limit_count: int = RATE_LIMIT_COUNT,
    rate_limit_unit: str = RATE_LIMIT_UNIT,
    base_url: str = BASE_URL,
) -> Litestar:
    cache = cache if cache is not None else TTLCache(CACHE_MAXSIZE, CACHE_TTL)

    @post("/", status_code=201)
    async def create_short(data: dict) -> dict:
        url = data.get("url") if isinstance(data, dict) else None
        parsed = urlparse(url) if isinstance(url, str) else None
        if not parsed or parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValidationException("'url' debe ser una URL http(s) válida")
        entry = await asyncio.to_thread(repo.create, url)
        # Invalidación al crear: descarta cualquier copia previa del hash.
        await cache.invalidate(entry.hash)
        return {"hash": entry.hash, "short_url": f"{base_url}/{entry.hash}", "long_url": url}

    @get("/{hash:str}")
    async def resolve(hash: str) -> Response:
        long_url = await cache.get(hash)
        status = "HIT"
        if long_url is None:
            status = "MISS"
            entry = await asyncio.to_thread(repo.get_by_hash, hash)
            if entry is None:
                raise NotFoundException(f"hash '{hash}' no existe")  # 404 no se cachea
            long_url = entry.long_url
            await cache.set(hash, long_url)
        return Redirect(path=long_url, status_code=301, headers={"X-Cache": status})

    rate_limit = RateLimitConfig(rate_limit=(rate_limit_unit, rate_limit_count))
    return Litestar([create_short, resolve], middleware=[rate_limit.middleware],
                   exception_handlers={429: too_many_requests})


def build_default_app() -> Litestar:
    # TODO(Integrante C): reemplazar SQLiteRepository por la capa de persistencia
    # definitiva (misma interfaz common.repository.Repository), con DB propia de la v2.
    from common.sqlite_repository import SQLiteRepository

    return create_app(SQLiteRepository(DB_PATH))


app = build_default_app() if os.getenv("SHORTENER_AUTOSTART", "1") == "1" else None
