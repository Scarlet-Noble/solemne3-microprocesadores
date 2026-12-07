"""Entrena el modelo de la variable crítica con compuerta contra la persistencia. Rol: Datos y agente.

Corre en GitHub Actions (.github/workflows/entrenamiento.yml). Pasos:
  1. Descargar el dataset del equipo desde Hugging Face (HF_DATASET_REPO), o
     leer CSV locales con --csv (o generar datos de práctica con --sintetico).
  2. Remuestrear cada nodo a paso_s y armar pares (últimas `lags` muestras ->
     valor a horizonte_min de proyecto.json), sin cruzar huecos.
  3. Separar entrenamiento / validación en orden temporal (sin mezclar).
  4. Error de la persistencia: predecir que la variable no cambia.
  5. Entrenar ridge sobre el CAMBIO (futuro − actual), alpha por validación temporal.
  6. COMPUERTA: solo si error_modelo < error_persistencia se escribe model.json
     con version, esquema, coeficientes y hash. Ambos errores quedan en el log.

Uso:
  python modelo/entrenar.py                       # dataset de Hugging Face
  python modelo/entrenar.py --csv datos/*.csv     # CSV locales (mismo formato que exporta el puente)
  python modelo/entrenar.py --sintetico           # datos de práctica (no publicar en la entrega)
"""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path[0] = str(Path(__file__).resolve().parent.parent)

import argparse
import csv
import json
import math
import os
import random
import subprocess
from datetime import datetime, timezone

from comun.config import PROYECTO, RAIZ, equipo, parse_iso
from comun.modelo import FORMATO, caracteristicas, hash_modelo, remuestrear

SALIDA = RAIZ / "modelo" / "model.json"
VARIABLE = PROYECTO["variable_critica"]
CFG = PROYECTO.get("modelo", {})
PASO_S = int(CFG.get("paso_s", 60))
LAGS = int(CFG.get("lags", 10))
HORIZONTE = max(1, round(PROYECTO["horizonte_min"] * 60 / PASO_S))
MIN_EJEMPLOS = int(os.environ.get("MIN_EJEMPLOS", CFG.get("min_ejemplos", 100)))
ALPHAS = [0.01, 0.1, 1.0, 10.0, 100.0, 1000.0]


def mae(reales: list[float], predichos: list[float]) -> float:
    return sum(abs(a - b) for a, b in zip(reales, predichos)) / max(len(reales), 1)


def error_persistencia(serie: list[float], pasos: int) -> float:
    """Error de suponer que el valor dentro de `pasos` muestras es el actual."""
    return mae(serie[pasos:], serie[:-pasos] if pasos else serie)


# ---------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------
def leer_csv(rutas: list[Path]) -> dict[str, list[tuple[float, float]]]:
    """{nodo: [(epoch, valor), ...]} de la variable crítica."""
    series: dict[str, list[tuple[float, float]]] = {}
    vistos: set[tuple[str, float]] = set()
    for ruta in rutas:
        with open(ruta, newline="", encoding="utf-8") as f:
            for fila in csv.DictReader(f):
                valor = fila.get(VARIABLE)
                if not valor:
                    continue
                try:
                    v = float(valor)
                    t = parse_iso(fila["ts"]).timestamp()
                except (ValueError, KeyError):
                    continue
                if math.isfinite(v) and (fila["nodo"], t) not in vistos:  # lecturas repetidas entre archivos
                    vistos.add((fila["nodo"], t))
                    series.setdefault(fila["nodo"], []).append((t, v))
    return series


def descargar_hf() -> list[Path]:
    from huggingface_hub import snapshot_download

    repo = os.environ.get("HF_DATASET_REPO")
    if not repo:
        raise SystemExit("Falta HF_DATASET_REPO (variable del repositorio en GitHub o en .env)")
    carpeta = snapshot_download(repo_id=repo, repo_type="dataset", token=os.environ.get("HF_TOKEN") or None,
                                allow_patterns=[f"data/{equipo()}/*.csv"])
    return sorted(Path(carpeta).glob(f"data/{equipo()}/*.csv"))


def sintetico(horas: float = 12, semilla: int = 7) -> dict[str, list[tuple[float, float]]]:
    """Datos de práctica: la variable baja lento con ruido y sube de golpe cuando se 'riega'."""
    rnd = random.Random(semilla)
    a, b = PROYECTO["nodos"][next(iter(PROYECTO["nodos"]))]["variables"][VARIABLE]
    t0 = datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp()
    series = {}
    for nodo in PROYECTO["nodos"]:
        v, pts = (a + b) / 2, []
        for i in range(int(horas * 3600 / 2)):
            v += -0.02 + rnd.gauss(0, 0.05)
            if v < a + (b - a) * 0.25 and rnd.random() < 0.01:
                v += (b - a) * 0.3
            v = min(max(v, a), b)
            pts.append((t0 + i * 2, v + rnd.gauss(0, 0.3)))
        series[nodo] = pts
    return series


def armar_pares(series: dict[str, list[tuple[float, float]]]) -> list[tuple[float, list[float], float, float]]:
    """[(epoch, x, actual, futuro)] ordenado por tiempo. Solo ventanas sin huecos."""
    pares = []
    for puntos in series.values():
        serie = remuestrear(sorted(puntos), PASO_S)
        por_t = dict(serie)
        for t, _ in serie:
            ventana = [por_t.get(t - k * PASO_S) for k in range(LAGS - 1, -1, -1)]
            futuro = por_t.get(t + HORIZONTE * PASO_S)
            if futuro is None or any(v is None for v in ventana):
                continue
            pares.append((t, caracteristicas(ventana), ventana[-1], futuro))
    pares.sort(key=lambda p: p[0])
    return pares


# ---------------------------------------------------------------------------
# Ridge en Python puro (sin numpy: el mismo cálculo corre en la Raspberry)
# ---------------------------------------------------------------------------
def resolver(a: list[list[float]], b: list[float]) -> list[float]:
    """Eliminación gaussiana con pivoteo parcial."""
    n = len(b)
    m = [fila[:] + [bi] for fila, bi in zip(a, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        if abs(m[c][c]) < 1e-12:
            continue
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                for k in range(c, n + 1):
                    m[r][k] -= f * m[c][k]
    return [m[i][n] / m[i][i] if abs(m[i][i]) > 1e-12 else 0.0 for i in range(n)]


def ajustar(xs: list[list[float]], ys: list[float], alpha: float) -> dict:
    n = len(xs[0])
    media = [sum(x[j] for x in xs) / len(xs) for j in range(n)]
    desv = [math.sqrt(sum((x[j] - media[j]) ** 2 for x in xs) / len(xs)) or 1.0 for j in range(n)]
    zs = [[(x[j] - media[j]) / desv[j] for j in range(n)] for x in xs]
    intercepto = sum(ys) / len(ys)
    yc = [y - intercepto for y in ys]
    ata = [[sum(z[i] * z[j] for z in zs) + (alpha if i == j else 0.0) for j in range(n)] for i in range(n)]
    aty = [sum(z[i] * y for z, y in zip(zs, yc)) for i in range(n)]
    return {"media": media, "desv": desv, "coef": resolver(ata, aty), "intercepto": intercepto}


def aplicar(p: dict, x: list[float], actual: float) -> float:
    z = [(xi - m) / d for xi, m, d in zip(x, p["media"], p["desv"])]
    return actual + p["intercepto"] + sum(c * zi for c, zi in zip(p["coef"], z))


def entrenar(pares: list) -> tuple[dict, float, float, int, int]:
    """Devuelve (parámetros, mae_modelo, mae_persistencia, n_entrenamiento, n_validacion)."""
    corte = int(len(pares) * 0.8)
    ent, val = pares[:corte], pares[corte:]
    # alpha por validación temporal dentro del entrenamiento (último 20 % de `ent`)
    sub = int(len(ent) * 0.8)
    mejor_alpha, mejor = ALPHAS[0], math.inf
    for alpha in ALPHAS:
        p = ajustar([e[1] for e in ent[:sub]], [e[3] - e[2] for e in ent[:sub]], alpha)
        err = mae([e[3] for e in ent[sub:]], [aplicar(p, e[1], e[2]) for e in ent[sub:]])
        if err < mejor:
            mejor_alpha, mejor = alpha, err
    params = ajustar([e[1] for e in ent], [e[3] - e[2] for e in ent], mejor_alpha)
    params["alpha"] = mejor_alpha
    reales = [e[3] for e in val]
    mae_modelo = mae(reales, [aplicar(params, e[1], e[2]) for e in val])
    mae_pers = mae(reales, [e[2] for e in val])
    return params, mae_modelo, mae_pers, len(ent), len(val)


def version() -> str:
    sha = os.environ.get("GITHUB_SHA", "")[:7]
    if not sha:
        try:
            sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=RAIZ).stdout.strip()
        except OSError:
            sha = ""
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + (f"-{sha}" if sha else "")


def construir_modelo(params: dict, mae_modelo: float, mae_pers: float, n_ent: int, n_val: int) -> dict:
    modelo = {
        "formato": FORMATO,
        "version": version(),
        "equipo": equipo(),
        "variable": VARIABLE,
        "paso_s": PASO_S,
        "lags": LAGS,
        "horizonte_pasos": HORIZONTE,
        "horizonte_min": PROYECTO["horizonte_min"],
        "media": [round(v, 6) for v in params["media"]],
        "desv": [round(v, 6) for v in params["desv"]],
        "coef": [round(v, 6) for v in params["coef"]],
        "intercepto": round(params["intercepto"], 6),
        "alpha": params["alpha"],
        "metricas": {"mae_modelo": round(mae_modelo, 4), "mae_persistencia": round(mae_pers, 4),
                     "mejora_pct": round(100 * (1 - mae_modelo / mae_pers), 2) if mae_pers else None,
                     "n_entrenamiento": n_ent, "n_validacion": n_val},
    }
    modelo["sha256"] = hash_modelo(modelo)
    return modelo


def resumen_actions(lineas: list[str]) -> None:
    ruta = os.environ.get("GITHUB_STEP_SUMMARY")
    if ruta:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write("\n".join(lineas) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description="Entrena el modelo con compuerta contra la persistencia")
    ap.add_argument("--csv", nargs="*", type=Path, help="CSV locales en vez de Hugging Face")
    ap.add_argument("--sintetico", action="store_true", help="datos de práctica generados")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    args = ap.parse_args()

    if args.sintetico:
        series, origen = sintetico(), "sintético"
    elif args.csv:
        series, origen = leer_csv(args.csv), f"{len(args.csv)} CSV locales"
    else:
        rutas = descargar_hf()
        series, origen = leer_csv(rutas), f"Hugging Face ({len(rutas)} CSV)"
    pares = armar_pares(series)
    print(f"[datos] origen: {origen} · nodos: {len(series)} · ejemplos: {len(pares)} "
          f"(paso {PASO_S} s, {LAGS} lags, horizonte {HORIZONTE} pasos = {PROYECTO['horizonte_min']} min)")
    if len(pares) < MIN_EJEMPLOS:
        print(f"NO PUBLICADO: faltan datos ({len(pares)} < MIN_EJEMPLOS={MIN_EJEMPLOS})")
        resumen_actions([f"### Entrenamiento: NO PUBLICADO", f"Ejemplos insuficientes: {len(pares)} < {MIN_EJEMPLOS}"])
        return 0

    params, mae_m, mae_p, n_ent, n_val = entrenar(pares)
    print(f"[error] MAE modelo       = {mae_m:.4f}  (ridge, alpha={params['alpha']})")
    print(f"[error] MAE persistencia = {mae_p:.4f}")
    publicar = mae_m < mae_p
    tabla = ["### Entrenamiento", "", "| | MAE |", "|---|---|",
             f"| Modelo (ridge, alpha={params['alpha']}) | {mae_m:.4f} |", f"| Persistencia | {mae_p:.4f} |", ""]
    if publicar:
        modelo = construir_modelo(params, mae_m, mae_p, n_ent, n_val)
        args.salida.write_text(json.dumps(modelo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"PUBLICADO: {args.salida.name} versión {modelo['version']} (mejora {modelo['metricas']['mejora_pct']} %)")
        tabla.append(f"**PUBLICADO** `{modelo['version']}`")
    else:
        print("NO PUBLICADO: el modelo no le gana a la persistencia; se mantiene el model.json anterior")
        tabla.append("**NO PUBLICADO**: la compuerta mantuvo el modelo anterior")
    resumen_actions(tabla)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
