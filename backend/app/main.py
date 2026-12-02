"""Backend REST (FastAPI) — corre en la Raspberry y en el PC. Rol: Backend.

Ver docs/requisitos.md, sección 4. Falta: suscripción MQTT (usuario backend),
guardado en SQLite (lecturas, estados, decisiones, órdenes), validación de
esquema y rangos, y las rutas marcadas con TODO. /api/salud ya responde.
Ejecutar: uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
"""
import json
import os
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles

RAIZ = Path(__file__).resolve().parents[2]
PROYECTO = json.loads((RAIZ / "proyecto.json").read_text(encoding="utf-8"))

app = FastAPI(title=f"Micro {PROYECTO['equipo']}")


@app.get("/api/salud")
def salud() -> dict:
    # TODO: estado real del broker (conexión MQTT) y de la base SQLite.
    return {"backend": "ok", "broker": "desconocido", "base": "desconocida", "equipo": PROYECTO["equipo"]}


@app.get("/api/lecturas")
def lecturas(nodo: str | None = None, desde: str | None = None) -> list[dict]:
    # TODO: lecturas desde SQLite filtradas por nodo y fecha (ISO 8601).
    return []


@app.get("/api/estado")
def estado() -> dict:
    # TODO: nodos en línea, líder, estado del actuador y última predicción.
    return {"nodos": {}, "lider": None, "actuador": None, "prediccion": None}


@app.get("/api/decisiones")
def decisiones() -> list[dict]:
    # TODO: últimas decisiones del agente con su motivo.
    return []


@app.post("/api/actuador/{nombre}")
def orden_manual(nombre: str, orden: dict, authorization: str | None = Header(default=None)) -> dict:
    token = os.environ.get("API_TOKEN")
    if not token or authorization != f"Bearer {token}":
        raise HTTPException(status_code=401, detail="token inválido")
    if nombre != PROYECTO["actuador"]["nombre"]:
        raise HTTPException(status_code=404, detail="actuador desconocido")
    # TODO: validar la orden, registrarla en SQLite y publicarla (QoS 1) con id, origen y expira.
    raise HTTPException(status_code=501, detail="por implementar")


@app.get("/api/stream")
def stream():
    # TODO: Server-Sent Events (StreamingResponse) o WebSocket con datos en tiempo real.
    raise HTTPException(status_code=501, detail="por implementar")


# El dashboard (frontend/) lo sirve el mismo backend en la red del laboratorio.
app.mount("/", StaticFiles(directory=RAIZ / "frontend", html=True), name="frontend")
