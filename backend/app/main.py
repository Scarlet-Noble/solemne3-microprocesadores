"""Backend REST (FastAPI) — corre en la Raspberry y en el PC. Rol: Backend.

- Se suscribe a MQTT (usuario `backend`) y guarda en SQLite: lecturas
  (validadas por esquema y rango), estado de nodos, latido del líder, estado
  del actuador, órdenes y decisiones del agente.
- Expone la API que usa el dashboard (frontend/), servido por este mismo backend.
- Credenciales solo desde variables de entorno (.env).

Ejecutar: uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from comun.config import PROYECTO, RAIZ, ahora_utc, cargar_env, cargar_politicas, equipo, iso, parse_iso, topico
from comun.modelo import cargar_modelo, predecir, remuestrear, ventana_reciente
from comun.validacion import validar_orden

from .db import BaseDatos
from .mqtt import ClienteMQTT

cargar_env()
logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("backend")


def _ruta(var: str, defecto: str) -> Path:
    p = Path(os.environ.get(var, defecto))
    return p if p.is_absolute() else RAIZ / p


db = BaseDatos(_ruta("DB_PATH", "datos/lecturas.db"))
mqtt = ClienteMQTT(db)
ACTUADOR = PROYECTO["actuador"]["nombre"]
VARIABLE = PROYECTO["variable_critica"]


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    if os.environ.get("MQTT_DESACTIVADO") != "1":
        mqtt.iniciar()
    yield
    mqtt.detener()


app = FastAPI(title=f"Micro {equipo()}", lifespan=ciclo_de_vida)
# El dashboard puede consultar el backend de la otra máquina (failover): GET sin credenciales
# y POST solo con el token en la cabecera, así que se permite cualquier origen.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])


# ---------------------------------------------------------------------------
# Lógica de estado (también la usa /api/stream)
# ---------------------------------------------------------------------------
def _modelo() -> dict | None:
    """Modelo validado: el que descargó el puente (datos/model.json) o el del repositorio."""
    for ruta in (_ruta("MODELO_PATH", "datos/model.json"), RAIZ / "modelo" / "model.json"):
        m = cargar_modelo(ruta, VARIABLE)
        if m:
            return m
    return None


def calcular_prediccion() -> dict | None:
    """Predicción de la variable crítica a horizonte_min (promedio de los nodos que la miden)."""
    modelo = _modelo()
    paso = modelo["paso_s"] if modelo else int(PROYECTO.get("modelo", {}).get("paso_s", 60))
    lags = modelo["lags"] if modelo else 1
    desde = time.time() - paso * (lags + 3)
    puntos = [(parse_iso(l["ts"]).timestamp(), l["lecturas"][VARIABLE])
              for l in db.lecturas(desde_epoch=desde, limite=5000) if VARIABLE in l["lecturas"]]
    if not puntos:
        return None
    serie = remuestrear(puntos, paso)
    actual = serie[-1][1]
    base = {"variable": VARIABLE, "actual": round(actual, 2), "horizonte_min": PROYECTO["horizonte_min"]}
    if modelo:
        # La cubeta en curso puede estar incompleta: se usan solo cubetas cerradas si alcanza.
        ventana = ventana_reciente(serie, lags, paso)
        valor = predecir(modelo, ventana) if ventana else None
        if valor is not None:
            return base | {"valor": round(valor, 2), "modo": "modelo", "version": modelo["version"],
                           "metricas": modelo.get("metricas")}
    return base | {"valor": round(actual, 2), "modo": "persistencia", "version": None}


def calcular_estado() -> dict:
    ahora = time.time()
    cfg = PROYECTO["cluster"]
    offline_s = int(cfg.get("nodo_offline_s", 20))
    ultimas = db.ultima_por_nodo()
    estados = db.estados()

    nodos = {}
    for nodo in PROYECTO["nodos"]:
        ult = ultimas.get(nodo)
        reportado = estados.get(f"nodo:{nodo}", {}).get("valor")
        reciente = bool(ult) and ahora - ult["ts_epoch"] < offline_s
        en_linea = reciente and reportado not in ("offline", "sin_arduino")
        nodos[nodo] = {
            "en_linea": en_linea,
            "estado_reportado": reportado,
            "ultima": ult and {"ts": ult["ts"], "seq": ult["seq"], "lecturas": ult["lecturas"]},
            "segundos_sin_datos": None if not ult else round(ahora - ult["ts_epoch"], 1),
        }

    lider = estados.get("lider")
    lider_info = None
    if lider:
        edad = ahora - lider["actualizado"]
        lider_info = {**lider["valor"], "vivo": edad < int(cfg["timeout_lider_s"]),
                      "segundos_desde_latido": round(edad, 1) if lider["actualizado"] else None}

    act = estados.get(f"actuador:{ACTUADOR}")
    actuador = {"nombre": ACTUADOR, **(act["valor"] if act else {"estado": "desconocido"})}

    decs = db.decisiones(limite=1)
    ultima_decision = decs[0] if decs else None

    manual = estados.get("ultima_manual")
    manual_vigente = None
    if manual:
        try:
            hasta = parse_iso(manual["valor"]["creada"]) + timedelta(minutes=int(PROYECTO["orden_manual_manda_min"]))
            if hasta > ahora_utc():
                manual_vigente = {"orden": manual["valor"], "hasta": iso(hasta)}
        except (KeyError, ValueError, TypeError):
            pass

    avisos = []
    for nodo, info in nodos.items():
        if not info["en_linea"]:
            avisos.append(f"Nodo {nodo} fuera de línea")
    if not mqtt.conectado:
        avisos.append("Broker MQTT no disponible desde este backend")
    if not lider_info or not lider_info["vivo"]:
        avisos.append("Sin latido del líder")
    if actuador.get("estado") == "modo_seguro":
        avisos.append(f"Actuador {ACTUADOR} en modo seguro")
    if ultima_decision and ultima_decision.get("modo") == "reglas" and os.environ.get("AVISAR_MODO_REGLAS", "1") == "1":
        avisos.append("Agente en modo reglas (sin LLM)")

    return {
        "equipo": equipo(),
        "maquina": os.environ.get("MAQUINA"),
        "ts": iso(ahora_utc()),
        "nodos": nodos,
        "lider": lider_info,
        "actuador": actuador,
        "prediccion": calcular_prediccion(),
        "umbral": PROYECTO["decision"],
        "ultima_decision": ultima_decision,
        "orden_manual_vigente": manual_vigente,
        "degradado": bool(avisos),
        "avisos": avisos,
    }


# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
@app.get("/api/salud")
def salud() -> dict:
    return {
        "backend": "ok",
        "broker": "conectado" if mqtt.conectado else "desconectado",
        "base": "ok" if db.ok() else "error",
        "equipo": equipo(),
        "maquina": os.environ.get("MAQUINA"),
    }


@app.get("/api/config")
def config() -> dict:
    """Lo que el dashboard necesita saber del proyecto (sin secretos)."""
    return {k: PROYECTO[k] for k in ("equipo", "proyecto", "nodos", "variable_critica", "horizonte_min",
                                     "actuador", "decision", "orden_manual_manda_min")} | {"equipo": equipo()}


@app.get("/api/lecturas")
def lecturas(nodo: str | None = None, desde: str | None = None, limite: int = 1000) -> list[dict]:
    desde_epoch = None
    if desde:
        try:
            desde_epoch = parse_iso(desde).timestamp()
        except ValueError:
            raise HTTPException(status_code=422, detail="desde debe ser ISO 8601, p. ej. 2026-12-01T10:00:00Z")
    return db.lecturas(nodo=nodo, desde_epoch=desde_epoch, limite=max(1, min(limite, 10000)))


@app.get("/api/estado")
def estado() -> dict:
    return calcular_estado()


@app.get("/api/decisiones")
def decisiones(limite: int = 50) -> list[dict]:
    return db.decisiones(limite=max(1, min(limite, 500)))


@app.get("/api/ordenes")
def ordenes(limite: int = 50) -> list[dict]:
    return db.ordenes(limite=max(1, min(limite, 500)))


class OrdenManual(BaseModel):
    accion: str
    duracion_s: int = Field(default=0, ge=0)
    motivo: str = Field(default="orden manual desde el dashboard", max_length=200)


@app.post("/api/actuador/{nombre}")
def orden_manual(nombre: str, cuerpo: OrdenManual, request: Request, authorization: str | None = Header(default=None)) -> dict:
    token = os.environ.get("API_TOKEN")
    if not token or authorization != f"Bearer {token}":
        raise HTTPException(status_code=401, detail="token inválido")
    if nombre != ACTUADOR:
        raise HTTPException(status_code=404, detail="actuador desconocido")
    politicas = cargar_politicas()
    ahora = ahora_utc()
    orden = {
        "id": f"{equipo()}-m{ahora.strftime('%Y%m%dT%H%M%S')}",
        "actuador": nombre,
        "accion": cuerpo.accion,
        "duracion_s": cuerpo.duracion_s,
        "origen": "manual",
        "motivo": cuerpo.motivo,
        "creada": iso(ahora),
        "expira": iso(ahora + timedelta(seconds=int(politicas.get("vencimiento_orden_s", 300)))),
    }
    ok, motivo = validar_orden(orden, politicas, ahora)
    if not ok:
        raise HTTPException(status_code=422, detail=motivo)
    solicitante = request.client.host if request.client else None
    publicada = mqtt.publicar(topico("actuador", nombre, "cmd"), orden)
    db.guardar_orden(orden, publicada=publicada, solicitante=solicitante)  # queda registrada aunque falle
    if not publicada:
        raise HTTPException(status_code=503, detail="broker MQTT no disponible: orden registrada pero no enviada")
    db.poner_estado("ultima_manual", orden)
    log.info("orden manual %s publicada (%s %ss) desde %s", orden["id"], orden["accion"], orden["duracion_s"], solicitante)
    return {"publicada": True, "orden": orden}


@app.get("/api/stream")
async def stream(request: Request, intervalo_s: float = 2.0):
    """Server-Sent Events: `estado` cada intervalo y `lectura` por cada lectura nueva."""
    intervalo_s = max(0.5, min(intervalo_s, 30.0))

    async def eventos():
        ultimo_id = db.ultimo_id_lectura()
        yield "retry: 3000\n\n"
        while not await request.is_disconnected():
            nuevas = db.lecturas(despues_de_id=ultimo_id, limite=500)
            for l in nuevas:
                ultimo_id = max(ultimo_id, l["id"])
                yield f"event: lectura\ndata: {json.dumps(l)}\n\n"
            yield f"event: estado\ndata: {json.dumps(calcular_estado())}\n\n"
            await asyncio.sleep(intervalo_s)

    return StreamingResponse(eventos(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# El dashboard (frontend/) lo sirve el mismo backend en la red del laboratorio.
app.mount("/", StaticFiles(directory=RAIZ / "frontend", html=True), name="frontend")
