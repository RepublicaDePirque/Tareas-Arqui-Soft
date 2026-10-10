"""Datos Sismos: servicio HTTP con el detalle de cada sismo (modelo pull)."""
import logging
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from datos import SISMOS

logging.basicConfig(level=logging.INFO, format="[api] %(message)s")
log = logging.getLogger("api")

app = FastAPI(title="Datos Sismos")


class DetalleSismo(BaseModel):
    """Calza con contracts/detalle_sismo.schema.json."""
    id: str
    fecha_local: str
    fecha_utc: str
    latitud: float
    longitud: float
    profundidad_km: float
    magnitud: float
    tipo_magnitud: Literal["Ml", "Mw", "Mww"]
    referencia_geografica: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/sismos/{sismo_id}", response_model=DetalleSismo)
def obtener_sismo(sismo_id: str):
    detalle = SISMOS.get(sismo_id)
    if detalle is None:
        log.info("consulta de %s: no encontrado (404)", sismo_id)
        raise HTTPException(status_code=404, detail="Sismo no encontrado")
    log.info("consulta de %s: encontrado (200)", sismo_id)
    return detalle
