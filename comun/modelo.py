"""Modelo de la variable crítica en JSON (nunca pickle): validación, hash y predicción.

Formato "micro-ridge-v1": regresión ridge sobre el CAMBIO futuro (valor a
horizonte − valor actual) a partir de las últimas `lags` muestras remuestreadas
cada `paso_s` segundos. Lo entrena modelo/entrenar.py y lo usan el backend
(predicción en el dashboard) y el agente.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

FORMATO = "micro-ridge-v1"
TAMANO_MAX = 200_000  # bytes


def hash_modelo(modelo: dict) -> str:
    """SHA-256 del JSON canónico sin el propio campo sha256."""
    copia = {k: v for k, v in modelo.items() if k != "sha256"}
    canon = json.dumps(copia, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def _numeros(lista: object, largo: int) -> bool:
    return (isinstance(lista, list) and len(lista) == largo
            and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in lista))


def validar_modelo(modelo: object, variable: str | None = None) -> tuple[bool, str]:
    """Valida formato, esquema, que todo sea finito y el hash."""
    if not isinstance(modelo, dict):
        return False, "no es un objeto"
    if modelo.get("formato") != FORMATO:
        return False, f"formato desconocido: {modelo.get('formato')!r}"
    if not isinstance(modelo.get("version"), str) or not modelo["version"]:
        return False, "falta version"
    if variable and modelo.get("variable") != variable:
        return False, f"variable distinta: {modelo.get('variable')!r}"
    for campo in ("paso_s", "lags", "horizonte_pasos"):
        v = modelo.get(campo)
        if not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 10_000:
            return False, f"{campo} inválido"
    n = modelo["lags"]
    if not (_numeros(modelo.get("media"), n) and _numeros(modelo.get("desv"), n) and _numeros(modelo.get("coef"), n)):
        return False, "media/desv/coef inválidos"
    if any(d <= 0 for d in modelo["desv"]):
        return False, "desv debe ser positiva"
    if not _numeros([modelo.get("intercepto")], 1):
        return False, "intercepto inválido"
    if modelo.get("sha256") != hash_modelo(modelo):
        return False, "hash no coincide"
    return True, "ok"


def cargar_modelo(ruta: Path, variable: str | None = None) -> dict | None:
    """Carga y valida un model.json local; None si no existe o no es válido."""
    try:
        if ruta.stat().st_size > TAMANO_MAX:
            return None
        modelo = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    ok, _ = validar_modelo(modelo, variable)
    return modelo if ok else None


def caracteristicas(ventana: list[float]) -> list[float]:
    """De las últimas muestras (la más reciente al final) a las variables del modelo:
    [valor actual, actual − 1 paso atrás, ..., actual − (lags−1) pasos atrás]."""
    actual = ventana[-1]
    return [actual] + [actual - ventana[-1 - k] for k in range(1, len(ventana))]


def predecir(modelo: dict, ventana: list[float]) -> float | None:
    """Predicción a horizonte_pasos. `ventana` = últimas `lags` muestras remuestreadas."""
    n = modelo["lags"]
    if len(ventana) < n:
        return None
    x = caracteristicas(ventana[-n:])
    z = [(xi - m) / d for xi, m, d in zip(x, modelo["media"], modelo["desv"])]
    cambio = modelo["intercepto"] + sum(c * zi for c, zi in zip(modelo["coef"], z))
    return ventana[-1] + cambio


def remuestrear(puntos: list[tuple[float, float]], paso_s: int) -> list[tuple[int, float]]:
    """Promedia (epoch_s, valor) en cubetas de paso_s. Devuelve [(inicio_cubeta, media)] ordenado."""
    cubetas: dict[int, list[float]] = {}
    for t, v in puntos:
        cubetas.setdefault(int(t // paso_s) * paso_s, []).append(v)
    return [(k, sum(vs) / len(vs)) for k, vs in sorted(cubetas.items())]


def ventana_reciente(serie: list[tuple[int, float]], lags: int, paso_s: int) -> list[float] | None:
    """Últimas `lags` cubetas si son contiguas (sin huecos); si no, None."""
    if len(serie) < lags:
        return None
    ult = serie[-lags:]
    for (t0, _), (t1, _) in zip(ult, ult[1:]):
        if t1 - t0 != paso_s:
            return None
    return [v for _, v in ult]
