"""Subscriber de sismos: una imagen, una instancia por ciudad.

Variables de entorno: CIUDAD, LAT, LON, RABBITMQ_URL, API_URL.
Consume el evento mínimo {"id", "latitud", "longitud"} de su cola durable
'sismos.<ciudad>'; si el epicentro está a < 500 km pide el detalle a
GET {API_URL}/sismos/{id}. Ack manual tras procesar (at-least-once).
"""
import json
import os
import sys
import time

import pika
import requests

from geo import UMBRAL_KM, haversine_km

EXCHANGE = "sismos"
REINTENTOS_HTTP = 3

CIUDAD = os.environ["CIUDAD"].strip().lower()
LAT = float(os.environ["LAT"])
LON = float(os.environ["LON"])
RABBITMQ_URL = os.environ.get("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")
API_URL = os.environ.get("API_URL", "http://api:8000").rstrip("/")
COLA = f"sismos.{CIUDAD}"


def log(msg):
    print(f"[{CIUDAD}] {msg}", flush=True)


def conectar():
    params = pika.URLParameters(RABBITMQ_URL)
    for intento in range(1, 31):
        try:
            return pika.BlockingConnection(params)
        except pika.exceptions.AMQPConnectionError:
            log(f"RabbitMQ no disponible, reintentando ({intento}/30)...")
            time.sleep(2)
    log("no se pudo conectar a RabbitMQ, abortando")
    sys.exit(1)


def pedir_detalle(sismo_id):
    """GET al API con reintentos. Retorna el detalle o None (404 / fallo)."""
    url = f"{API_URL}/sismos/{sismo_id}"
    for intento in range(1, REINTENTOS_HTTP + 1):
        try:
            resp = requests.get(url, timeout=5)
        except requests.RequestException as e:
            log(f"error de red consultando {sismo_id} ({intento}/{REINTENTOS_HTTP}): {e}")
            time.sleep(intento)
            continue
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code == 404:
            log(f"ERROR: el sismo {sismo_id} no existe en el API (404)")
            return None
        log(f"respuesta {resp.status_code} para {sismo_id} ({intento}/{REINTENTOS_HTTP})")
        time.sleep(intento)
    log(f"ERROR: no se pudo obtener el detalle de {sismo_id}, se descarta")
    return None


def procesar(evento):
    d = haversine_km(LAT, LON, evento["latitud"], evento["longitud"])
    if d >= UMBRAL_KM:
        log(f"sismo {evento['id']} a {d:.0f} km: no es de interés")
        return
    log(f"sismo {evento['id']} a {d:.0f} km: de interés, pidiendo detalle")
    detalle = pedir_detalle(evento["id"])
    if detalle:
        log(f"detalle de {evento['id']}: {json.dumps(detalle, ensure_ascii=False)}")


def on_message(ch, method, properties, body):
    try:
        evento = json.loads(body)
        procesar(evento)
    except (ValueError, KeyError, TypeError) as e:
        log(f"mensaje inválido descartado ({e}): {body!r}")
    # ack siempre tras procesar: los fallos ya se registraron y reentregar no los arregla
    ch.basic_ack(delivery_tag=method.delivery_tag)


def main():
    connection = conectar()
    channel = connection.channel()
    channel.exchange_declare(exchange=EXCHANGE, exchange_type="fanout", durable=True)
    channel.queue_declare(queue=COLA, durable=True)
    channel.queue_bind(queue=COLA, exchange=EXCHANGE)
    channel.basic_qos(prefetch_count=1)
    channel.basic_consume(queue=COLA, on_message_callback=on_message)
    log(f"escuchando en {COLA} (lat={LAT}, lon={LON})")
    channel.start_consuming()


if __name__ == "__main__":
    main()
