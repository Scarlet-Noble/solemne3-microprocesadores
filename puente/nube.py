"""Tareas del puente que salen a internet (siempre conexiones salientes).

- exportar_dataset: solo el líder, CSV diario determinista a Hugging Face.
- descargar_modelo: valida versión, esquema y hash de model.json; si falla, sigue con el anterior.
- leer_drive: lee un archivo de la carpeta del agente vía el Apps Script con clave.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import os
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from comun.config import PROYECTO, equipo
from comun.modelo import TAMANO_MAX, validar_modelo

log = logging.getLogger("puente.nube")
TIMEOUT = 15


def variables_proyecto() -> list[str]:
    vs = set()
    for d in PROYECTO["nodos"].values():
        vs.update(d["variables"])
    return sorted(vs)


def generar_csv(db_path: Path, dia: date) -> bytes:
    """CSV de un día UTC desde la SQLite del backend. Mismo contenido → mismos bytes en cualquier máquina."""
    inicio = datetime(dia.year, dia.month, dia.day, tzinfo=timezone.utc)
    fin = inicio + timedelta(days=1)
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        filas = con.execute(
            "SELECT ts, nodo, seq, datos FROM lecturas WHERE ts_epoch >= ? AND ts_epoch < ? ORDER BY ts, nodo, seq",
            (inicio.timestamp(), fin.timestamp()),
        ).fetchall()
    finally:
        con.close()
    variables = variables_proyecto()
    salida = io.StringIO()
    w = csv.writer(salida, lineterminator="\n")
    w.writerow(["ts", "nodo", "seq", *variables])
    for ts, nodo, seq, datos in filas:
        lect = json.loads(datos)
        w.writerow([ts, nodo, seq, *[("" if lect.get(v) is None else lect[v]) for v in variables]])
    return salida.getvalue().encode("utf-8")


def exportar_dataset(db_path: Path, almacen, ahora: datetime) -> int:
    """Sube el CSV de hoy (y el de ayer, para cerrarlo) si cambió su SHA-256. Devuelve archivos subidos."""
    token, repo = os.environ.get("HF_TOKEN"), os.environ.get("HF_DATASET_REPO")
    if not token or not repo:
        log.info("exportación omitida: faltan HF_TOKEN / HF_DATASET_REPO")
        return 0
    if not db_path.exists():
        log.info("exportación omitida: aún no existe %s", db_path)
        return 0
    from huggingface_hub import HfApi

    api = HfApi(token=token)
    if not almacen.obtener("hf_repo_listo"):
        api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
        almacen.poner("hf_repo_listo", True)
    subidos = 0
    hoy = ahora.astimezone(timezone.utc).date()
    for dia in (hoy - timedelta(days=1), hoy):
        contenido = generar_csv(db_path, dia)
        if contenido.count(b"\n") <= 1:
            continue  # solo encabezado
        huella = hashlib.sha256(contenido).hexdigest()
        maquina = os.environ.get("MAQUINA", "raspberry")
        clave = f"hf_sha:{maquina}:{dia.isoformat()}"
        if almacen.obtener(clave) == huella:
            continue
        # Un archivo por máquina: si el respaldo asume como líder con una base más corta, no pisa el del otro.
        ruta = f"data/{equipo()}/{dia.isoformat()}-{maquina}.csv"
        api.upload_file(path_or_fileobj=contenido, path_in_repo=ruta, repo_id=repo, repo_type="dataset",
                        commit_message=f"{equipo()}: dataset {dia.isoformat()} ({huella[:8]})")
        almacen.poner(clave, huella)
        subidos += 1
        log.info("dataset exportado: %s (%d bytes)", ruta, len(contenido))
    return subidos


def url_modelo() -> str | None:
    if os.environ.get("MODELO_URL"):
        return os.environ["MODELO_URL"]
    repo = os.environ.get("GITHUB_REPO")
    return f"https://raw.githubusercontent.com/{repo}/main/modelo/model.json" if repo else None


def descargar_modelo(destino: Path) -> str:
    """Descarga y valida model.json. Solo reemplaza el local si es válido y de otra versión."""
    import requests

    url = url_modelo()
    if not url:
        return "sin MODELO_URL ni GITHUB_REPO"
    r = requests.get(url, timeout=TIMEOUT)
    if r.status_code != 200:
        return f"HTTP {r.status_code}"
    if len(r.content) > TAMANO_MAX:
        return "model.json demasiado grande: se mantiene el anterior"
    try:
        modelo = json.loads(r.content)
    except ValueError:
        return "model.json no es JSON: se mantiene el anterior"
    ok, motivo = validar_modelo(modelo, PROYECTO["variable_critica"])
    if not ok:
        log.warning("model.json rechazado (%s): se mantiene el anterior", motivo)
        return f"rechazado: {motivo}"
    try:
        actual = json.loads(destino.read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError):
        actual = None
    if actual == modelo["version"]:
        return "sin cambios"
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".tmp")
    tmp.write_bytes(r.content)
    tmp.replace(destino)  # reemplazo atómico: el backend nunca lee un archivo a medias
    log.info("modelo %s instalado (antes: %s)", modelo["version"], actual)
    return f"instalado {modelo['version']}"


def leer_drive(archivo: str) -> object | None:
    """Lee un JSON de la carpeta del agente en Drive. None si no hay endpoint o el archivo no existe."""
    import requests

    url, clave = os.environ.get("DRIVE_ENDPOINT_URL"), os.environ.get("DRIVE_ENDPOINT_KEY")
    if not url or not clave:
        return None
    r = requests.get(url, params={"clave": clave, "archivo": archivo}, timeout=TIMEOUT)
    r.raise_for_status()
    respuesta = r.json()
    if not respuesta.get("ok"):
        if respuesta.get("error") == "no existe":
            return None
        raise RuntimeError(f"Drive: {respuesta.get('error')}")
    contenido = respuesta.get("contenido")
    return json.loads(contenido) if isinstance(contenido, str) and contenido.strip() else None
