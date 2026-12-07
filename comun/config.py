"""Configuración: proyecto.json (fuente única), .env y nombres de tópicos MQTT.

Sin dependencias externas: lo usan el puente, el backend, el modelo y el agente.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def cargar_env(ruta: Path | None = None) -> None:
    """Carga un archivo .env simple (CLAVE=valor) sin pisar variables ya definidas."""
    ruta = ruta or RAIZ / ".env"
    if not ruta.exists():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        valor = valor.split(" #", 1)[0].strip().strip('"').strip("'")
        os.environ.setdefault(clave.strip(), valor)


def cargar_proyecto() -> dict:
    return json.loads((RAIZ / "proyecto.json").read_text(encoding="utf-8"))


def cargar_politicas() -> dict:
    return json.loads((RAIZ / "agente" / "politicas.json").read_text(encoding="utf-8"))


PROYECTO = cargar_proyecto()


def equipo() -> str:
    return os.environ.get("EQUIPO") or PROYECTO["equipo"]


def topico(*partes: str) -> str:
    return "/".join(["micro", equipo(), *partes])


def ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(texto: str) -> datetime:
    """Lee una fecha ISO 8601 (acepta sufijo Z). Sin zona horaria se asume UTC."""
    dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def nodos_de_maquina(maquina: str) -> list[str]:
    return [n for n, d in PROYECTO["nodos"].items() if d.get("maquina") == maquina]


def nodo_con_actuador(nombre: str | None = None) -> str | None:
    nombre = nombre or PROYECTO["actuador"]["nombre"]
    for n, d in PROYECTO["nodos"].items():
        if d.get("actuador") == nombre:
            return n
    return None


def rangos() -> dict[str, dict[str, list[float]]]:
    """{nodo: {variable: [min, max]}} según la hoja de datos (proyecto.json)."""
    return {n: d["variables"] for n, d in PROYECTO["nodos"].items()}
