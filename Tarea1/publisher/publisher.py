"""Notificador de Sismos: publica eventos de sismo en el exchange fanout 'sismos'.

Mensaje publicado (contrato en contracts/evento_sismo.schema.json):
    {"id": str, "latitud": float, "longitud": float}
"""
import argparse
import json
import os
import sys
import time

import pika

EXCHANGE = "sismos"

# Escenarios de prueba de la planificación: cubren varias ciudades interesadas,
# una sola, ninguna, y un id que no existe en la API (para probar el 404).
ESCENARIOS_DEMO = [
    {"id": "2026-10-08-1532-valparaiso", "latitud": -33.12, "longitud": -71.85},
    {"id": "2026-10-08-1545-talca", "latitud": -35.43, "longitud": -71.67},
    {"id": "2026-10-08-1601-iquique", "latitud": -20.21, "longitud": -70.15},
    {"id": "2026-10-08-1612-antofagasta", "latitud": -23.65, "longitud": -70.40},
    {"id": "2026-10-08-1620-id-inexistente", "latitud": -33.12, "longitud": -71.85},
]


def conectar():
    url = os.environ.get("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")
    params = pika.URLParameters(url)
    for intento in range(1, 31):
        try:
            return pika.BlockingConnection(params)
        except pika.exceptions.AMQPConnectionError:
            print(f"[publisher] RabbitMQ no disponible, reintentando ({intento}/30)...", flush=True)
            time.sleep(2)
    print("[publisher] no se pudo conectar a RabbitMQ, abortando", flush=True)
    sys.exit(1)


def publicar(channel, evento):
    channel.basic_publish(
        exchange=EXCHANGE,
        routing_key="",
        body=json.dumps(evento),
        properties=pika.BasicProperties(content_type="application/json", delivery_mode=2),
    )
    print(f"[publisher] evento publicado: {evento}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Notificador de sismos")
    parser.add_argument("--id")
    parser.add_argument("--lat", type=float)
    parser.add_argument("--lon", type=float)
    parser.add_argument("--demo", action="store_true", help="publica los escenarios de prueba en secuencia")
    parser.add_argument("--delay", type=float, default=3.0, help="segundos entre eventos en --demo")
    parser.add_argument("--espera", type=float, default=0.0, help="segundos a esperar antes de publicar")
    args = parser.parse_args()

    connection = conectar()
    channel = connection.channel()
    channel.exchange_declare(exchange=EXCHANGE, exchange_type="fanout", durable=True)

    if args.espera:
        time.sleep(args.espera)

    if args.demo:
        for evento in ESCENARIOS_DEMO:
            publicar(channel, evento)
            time.sleep(args.delay)
    elif args.id and args.lat is not None and args.lon is not None:
        publicar(channel, {"id": args.id, "latitud": args.lat, "longitud": args.lon})
    else:
        parser.error("usa --demo, o bien --id --lat --lon para un evento puntual")

    connection.close()


if __name__ == "__main__":
    main()
