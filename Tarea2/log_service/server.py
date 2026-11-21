import logging
import os
from concurrent import futures
from datetime import timezone

import grpc

import log_pb2
import log_pb2_grpc
from storage import LogStorage

logging.basicConfig(level=logging.INFO, format="%(asctime)s [log] %(message)s")
logger = logging.getLogger("log")


class LogService(log_pb2_grpc.LogServicer):
    def __init__(self, storage: LogStorage) -> None:
        self.storage = storage

    def RegisterHit(self, request, context):
        ts = request.timestamp.ToDatetime(tzinfo=timezone.utc)
        self.storage.add(ts, request.url)
        logger.info("url_hit ts=%s url=%s", ts.isoformat(), request.url)
        return log_pb2.LogAck(stored=True)


def build_server(storage: LogStorage, address: str) -> tuple[grpc.Server, int]:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    log_pb2_grpc.add_LogServicer_to_server(LogService(storage), server)
    port = server.add_insecure_port(address)
    return server, port


def main() -> None:
    storage = LogStorage(os.getenv("LOG_DB_PATH", "/data/log.db"))
    server, _ = build_server(storage, os.getenv("LOG_ADDR", "0.0.0.0:50051"))
    server.start()
    logger.info("servicio Log escuchando")
    server.wait_for_termination()


if __name__ == "__main__":
    main()
