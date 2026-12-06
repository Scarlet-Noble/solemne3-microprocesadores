"""Estado local del puente en SQLite: cola de salida, órdenes vistas y acciones del agente.

La cola guarda cada mensaje en disco ANTES de publicarlo y solo lo borra tras
el PUBACK (QoS 1): si el broker cae, nada se pierde y al volver se reenvía en
orden, sin saltos en `seq` (prueba de caos 3).
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

from comun.config import iso, parse_iso

ESQUEMA = """
CREATE TABLE IF NOT EXISTS cola (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  topico TEXT NOT NULL, payload TEXT NOT NULL, qos INTEGER NOT NULL, retener INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS ordenes_vistas (id TEXT PRIMARY KEY, ts TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS acciones_agente (id TEXT PRIMARY KEY, ts TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS kv (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
"""


class Almacen:
    def __init__(self, ruta: Path):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._con = sqlite3.connect(ruta, check_same_thread=False)
        with self._lock:
            self._con.execute("PRAGMA journal_mode=WAL")
            self._con.executescript(ESQUEMA)
            self._con.commit()

    def _x(self, sql: str, args: tuple = ()) -> list[tuple]:
        with self._lock:
            filas = self._con.execute(sql, args).fetchall()
            self._con.commit()
            return filas

    # Cola de salida ---------------------------------------------------------
    def encolar(self, topico: str, payload: str, qos: int = 1, retener: bool = False) -> None:
        self._x("INSERT INTO cola (topico, payload, qos, retener) VALUES (?, ?, ?, ?)", (topico, payload, qos, int(retener)))

    def siguientes(self, n: int = 50) -> list[tuple[int, str, str, int, bool]]:
        return [(f[0], f[1], f[2], f[3], bool(f[4]))
                for f in self._x("SELECT id, topico, payload, qos, retener FROM cola ORDER BY id LIMIT ?", (n,))]

    def borrar(self, id_: int) -> None:
        self._x("DELETE FROM cola WHERE id = ?", (id_,))

    def pendientes(self) -> int:
        return self._x("SELECT COUNT(*) FROM cola")[0][0]

    # Órdenes ya vistas (descartar repetidas) --------------------------------
    def orden_vista(self, id_: str) -> bool:
        return bool(self._x("SELECT 1 FROM ordenes_vistas WHERE id = ?", (id_,)))

    def marcar_orden(self, id_: str, ts: datetime) -> None:
        self._x("INSERT OR IGNORE INTO ordenes_vistas (id, ts) VALUES (?, ?)", (id_, iso(ts)))

    # Acciones correctivas publicadas por el agente (guardarraíles) ----------
    def registrar_accion(self, id_: str, ts: datetime) -> None:
        self._x("INSERT OR IGNORE INTO acciones_agente (id, ts) VALUES (?, ?)", (id_, iso(ts)))

    def acciones_desde(self, desde: datetime) -> list[datetime]:
        filas = self._x("SELECT ts FROM acciones_agente WHERE ts >= ?", (iso(desde),))
        return [parse_iso(f[0]) for f in filas]

    # Valores sueltos (hash del último CSV subido, etc.) ---------------------
    def obtener(self, clave: str, defecto=None):
        filas = self._x("SELECT valor FROM kv WHERE clave = ?", (clave,))
        return json.loads(filas[0][0]) if filas else defecto

    def poner(self, clave: str, valor) -> None:
        self._x("INSERT INTO kv (clave, valor) VALUES (?, ?) ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor",
                (clave, json.dumps(valor)))
