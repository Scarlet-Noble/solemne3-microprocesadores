"""Validación de telemetría y de órdenes al actuador (la usan puente, backend y agente).

Toda orden se valida antes de aplicarse, en tres lugares: el puente del líder
(decision.json del agente), el puente del nodo con actuador y el firmware.
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta

from .config import PROYECTO, parse_iso, rangos

ORIGENES = ("agente", "manual")
ID_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,39}$")  # cabe en el búfer de 40 bytes del firmware


def validar_telemetria(msg: object) -> tuple[dict | None, str]:
    """Valida esquema y rangos. Devuelve (mensaje_limpio, motivo).

    Las variables fuera del rango de la hoja de datos se descartan; si no queda
    ninguna, el mensaje completo se rechaza.
    """
    if not isinstance(msg, dict):
        return None, "no es un objeto JSON"
    nodo = msg.get("nodo")
    limites = rangos().get(nodo) if isinstance(nodo, str) else None
    if limites is None:
        return None, f"nodo desconocido: {nodo!r}"
    seq = msg.get("seq")
    if not isinstance(seq, int) or isinstance(seq, bool) or seq < 0:
        return None, "seq inválido"
    ts = msg.get("ts")
    try:
        parse_iso(ts)
    except (TypeError, ValueError, AttributeError):
        return None, "ts inválido"
    lecturas = msg.get("lecturas")
    if not isinstance(lecturas, dict):
        return None, "faltan lecturas"
    limpias = {}
    for var, valor in lecturas.items():
        if var not in limites or isinstance(valor, bool) or not isinstance(valor, (int, float)):
            continue
        minimo, maximo = limites[var]
        if math.isfinite(valor) and minimo <= valor <= maximo:
            limpias[var] = float(valor)
    if not limpias:
        return None, "ninguna lectura válida"
    return {"nodo": nodo, "seq": seq, "ts": ts, "lecturas": limpias}, "ok"


def accion_segura(politicas: dict) -> str:
    """Acción que lleva el actuador a su estado seguro (no cuenta para los límites)."""
    return politicas.get("accion_segura", "apagar")


def validar_orden(orden: object, politicas: dict, ahora: datetime, ids_vistos: set[str] | None = None) -> tuple[bool, str]:
    """Reglas que no dependen del historial: forma, acción permitida, duración, vencimiento e id."""
    if not isinstance(orden, dict):
        return False, "la orden no es un objeto"
    oid = orden.get("id")
    if not isinstance(oid, str) or not ID_RE.match(oid):
        return False, "id inválido"
    if ids_vistos is not None and oid in ids_vistos:
        return False, f"id repetido: {oid}"
    actuador = orden.get("actuador")
    permitidas = politicas.get("acciones_permitidas", {})
    if actuador not in permitidas:
        return False, f"actuador no permitido: {actuador!r}"
    accion = orden.get("accion")
    if accion not in permitidas[actuador]:
        return False, f"acción no permitida: {accion!r}"
    dur = orden.get("duracion_s", 0)
    if isinstance(dur, bool) or not isinstance(dur, int):
        return False, "duracion_s debe ser entero"
    maximo = int(politicas.get("duracion_max_s", PROYECTO["actuador"]["duracion_max_s"]))
    if accion != accion_segura(politicas) and not 1 <= dur <= maximo:
        return False, f"duracion_s fuera de política (1..{maximo})"
    if orden.get("origen") not in ORIGENES:
        return False, "origen inválido"
    try:
        expira = parse_iso(orden["expira"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return False, "expira inválido"
    if expira <= ahora:
        return False, "orden vencida"
    if expira - ahora > timedelta(seconds=int(politicas.get("vencimiento_orden_s", 300)) * 2):
        return False, "vencimiento demasiado lejano"
    return True, "ok"


def validar_limites(orden: dict, politicas: dict, ahora: datetime, acciones_previas: list[datetime],
                    ultima_manual: datetime | None = None, manual_manda_min: int | None = None) -> tuple[bool, str]:
    """Guardarraíles que dependen del historial (solo para órdenes del agente).

    acciones_previas: momentos de las acciones correctivas del agente ya publicadas.
    """
    if manual_manda_min is None:
        manual_manda_min = int(PROYECTO.get("orden_manual_manda_min", 10))
    if ultima_manual is not None and ahora - ultima_manual < timedelta(minutes=manual_manda_min):
        return False, f"orden manual vigente (manda {manual_manda_min} min sobre el agente)"
    if orden.get("accion") == accion_segura(politicas):
        return True, "ok"  # ir al estado seguro siempre se permite
    ultima_hora = [t for t in acciones_previas if ahora - t < timedelta(hours=1)]
    if len(ultima_hora) >= int(politicas.get("acciones_por_hora", 2)):
        return False, "límite de acciones por hora alcanzado"
    minimo = timedelta(minutes=int(politicas.get("min_entre_acciones_min", 15)))
    if acciones_previas and ahora - max(acciones_previas) < minimo:
        return False, "no ha pasado el tiempo mínimo entre acciones"
    return True, "ok"


def orden_a_serie(orden: dict, ahora: datetime) -> str:
    """Línea que el puente envía al Arduino: ORDEN,<id>,<accion>,<duracion_s>,<vence_en_s>.

    El Arduino no tiene reloj: en vez de la fecha recibe los segundos que le quedan.
    """
    vence_en = max(0, int((parse_iso(orden["expira"]) - ahora).total_seconds()))
    return f"ORDEN,{orden['id']},{orden['accion']},{int(orden.get('duracion_s', 0))},{vence_en}"
