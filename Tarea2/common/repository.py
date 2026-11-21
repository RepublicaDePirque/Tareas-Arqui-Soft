"""Interfaz de persistencia de la tupla <id, hash, long_url>.

La implementación real (SQLite con índices únicos) la entrega el Integrante C;
mientras tanto `InMemoryRepository` permite desarrollar y probar el shortener v1.
Ambas arquitecturas deben depender solo de `Repository`.
"""
from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass

import base62

FIRST_ID = 597652313


@dataclass(frozen=True)
class Entry:
    id: int
    hash: str
    long_url: str


class Repository(ABC):
    @abstractmethod
    def create(self, long_url: str) -> Entry:
        """Crea la equivalencia (o devuelve la existente si long_url ya estaba)."""

    @abstractmethod
    def get_by_hash(self, hash: str) -> Entry | None:
        """Busca por hash; None si no existe."""


class InMemoryRepository(Repository):
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._next_id = FIRST_ID
        self._by_hash: dict[str, Entry] = {}
        self._by_url: dict[str, Entry] = {}

    def create(self, long_url: str) -> Entry:
        with self._lock:
            if long_url in self._by_url:
                return self._by_url[long_url]
            entry = Entry(self._next_id, base62.encode(self._next_id), long_url)
            self._next_id += 1
            self._by_hash[entry.hash] = entry
            self._by_url[long_url] = entry
            return entry

    def get_by_hash(self, hash: str) -> Entry | None:
        return self._by_hash.get(hash)
