import logging
import os
from datetime import datetime, timezone

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

import log_pb2
import log_pb2_grpc

logger = logging.getLogger("shortener.log_client")


class LogClient:
    """Cliente gRPC del servicio Log. Nunca propaga errores al llamador."""

    def __init__(self, address: str | None = None, timeout: float = 2.0) -> None:
        self.address = address or os.getenv("LOG_ADDR", "log:50051")
        self.timeout = timeout
        self._channel = None
        self._stub = None

    def _get_stub(self):
        # Lazy: el canal aio debe crearse dentro del event loop que lo usa.
        if self._stub is None:
            self._channel = grpc.aio.insecure_channel(self.address)
            self._stub = log_pb2_grpc.LogStub(self._channel)
        return self._stub

    async def record_hit(self, url: str) -> bool:
        ts = Timestamp()
        ts.FromDatetime(datetime.now(timezone.utc))
        try:
            ack = await self._get_stub().RegisterHit(
                log_pb2.UrlHit(timestamp=ts, url=url), timeout=self.timeout
            )
            return ack.stored
        except grpc.aio.AioRpcError as e:
            logger.warning("Log no disponible (%s); se pierde el evento de %s", e.code().name, url)
        except Exception:
            logger.exception("Error inesperado al enviar url hit")
        return False

    async def close(self) -> None:
        if self._channel is not None:
            await self._channel.close()
