import asyncio
import time
from collections import OrderedDict
from typing import Awaitable, Callable


class TTLCache:
    """Caché LRU con TTL, segura bajo concurrencia async (un asyncio.Lock).

    Guarda solo valores hash -> long_url encontrados (no cachea 404, ver NOTAS_ARQ2.md).
    """

    def __init__(self, maxsize: int = 1024, ttl: float = 300.0, clock=time.monotonic) -> None:
        self.maxsize = maxsize
        self.ttl = ttl
        self._clock = clock
        self._data: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> str | None:
        async with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            expires, value = item
            if expires <= self._clock():
                del self._data[key]
                return None
            self._data.move_to_end(key)
            return value

    async def set(self, key: str, value: str) -> None:
        async with self._lock:
            self._data[key] = (self._clock() + self.ttl, value)
            self._data.move_to_end(key)
            while len(self._data) > self.maxsize:
                self._data.popitem(last=False)  # expulsa el menos usado recientemente

    async def invalidate(self, key: str) -> None:
        async with self._lock:
            self._data.pop(key, None)

    def __len__(self) -> int:
        return len(self._data)
