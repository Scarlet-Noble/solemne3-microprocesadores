"""SQLite del backend: lecturas, estados, decisiones del agente y órdenes.

Idempotente: una lectura repetida (QoS 1 puede duplicar) tiene el mismo
(nodo, seq, ts) y INSERT OR IGNORE la descarta.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS lecturas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nodo TEXT NOT NULL, seq INTEGER NOT NULL, ts TEXT NOT NULL, ts_epoch REAL NOT NULL,
  datos TEXT NOT NULL,
  UNIQUE (nodo, seq, ts)
);
CREATE INDEX IF NOT EXISTS lecturas_ts ON lecturas (ts_epoch);
CREATE INDEX IF NOT EXISTS lecturas_nodo_ts ON lecturas (nodo, ts_epoch);
CREATE TABLE IF NOT EXISTS estados (
  clave TEXT PRIMARY KEY, valor TEXT NOT NULL, actualizado REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS decisiones (
  id TEXT PRIMARY KEY, ts TEXT NOT NULL, recibido REAL NOT NULL, datos TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ordenes (
  id TEXT PRIMARY KEY, ts TEXT NOT NULL, origen TEXT NOT NULL, datos TEXT NOT NULL,
  publicada INTEGER NOT NULL DEFAULT 0, solicitante TEXT
);
"""


class BaseDatos:
    def __init__(self, ruta: Path):
        ruta.parent.mkdir(parents=True, exist_ok=True)
        self.ruta = ruta
        self._lock = threading.Lock()
        self._con = sqlite3.connect(ruta, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        with self._lock:
            self._con.execute("PRAGMA journal_mode=WAL")
            self._con.executescript(ESQUEMA)
            self._con.commit()

    def _ejecutar(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._con.execute(sql, args)
            self._con.commit()
            return cur

    def _consultar(self, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._con.execute(sql, args).fetchall()

    def ok(self) -> bool:
        try:
            self._consultar("SELECT 1")
            return True
        except sqlite3.Error:
            return False

    # Lecturas -------------------------------------------------------------
    def guardar_lectura(self, msg: dict, ts_epoch: float) -> bool:
        cur = self._ejecutar(
            "INSERT OR IGNORE INTO lecturas (nodo, seq, ts, ts_epoch, datos) VALUES (?, ?, ?, ?, ?)",
            (msg["nodo"], msg["seq"], msg["ts"], ts_epoch, json.dumps(msg["lecturas"])),
        )
        return cur.rowcount == 1

    def lecturas(self, nodo: str | None = None, desde_epoch: float | None = None,
                 limite: int = 1000, despues_de_id: int | None = None) -> list[dict]:
        sql, args = "SELECT * FROM lecturas WHERE 1=1", []
        if nodo:
            sql += " AND nodo = ?"
            args.append(nodo)
        if desde_epoch is not None:
            sql += " AND ts_epoch >= ?"
            args.append(desde_epoch)
        if despues_de_id is not None:
            sql += " AND id > ?"
            args.append(despues_de_id)
        # Las más recientes primero para respetar el límite; se devuelven en orden temporal.
        sql += " ORDER BY ts_epoch DESC, id DESC LIMIT ?"
        args.append(limite)
        filas = self._consultar(sql, tuple(args))
        return [
            {"id": f["id"], "nodo": f["nodo"], "seq": f["seq"], "ts": f["ts"], "lecturas": json.loads(f["datos"])}
            for f in reversed(filas)
        ]

    def ultima_por_nodo(self) -> dict[str, dict]:
        filas = self._consultar(
            "SELECT l.* FROM lecturas l JOIN (SELECT nodo, MAX(ts_epoch) m FROM lecturas GROUP BY nodo) u "
            "ON l.nodo = u.nodo AND l.ts_epoch = u.m"
        )
        return {f["nodo"]: {"seq": f["seq"], "ts": f["ts"], "ts_epoch": f["ts_epoch"], "lecturas": json.loads(f["datos"])}
                for f in filas}

    def ultimo_id_lectura(self) -> int:
        filas = self._consultar("SELECT COALESCE(MAX(id), 0) AS m FROM lecturas")
        return int(filas[0]["m"])

    # Estados (clave → valor JSON) -----------------------------------------
    def poner_estado(self, clave: str, valor: object, actualizado: float | None = None) -> None:
        self._ejecutar(
            "INSERT INTO estados (clave, valor, actualizado) VALUES (?, ?, ?) "
            "ON CONFLICT (clave) DO UPDATE SET valor = excluded.valor, actualizado = excluded.actualizado",
            (clave, json.dumps(valor), time.time() if actualizado is None else actualizado),
        )

    def estados(self, prefijo: str = "") -> dict[str, dict]:
        filas = self._consultar("SELECT * FROM estados WHERE clave LIKE ?", (prefijo + "%",))
        return {f["clave"]: {"valor": json.loads(f["valor"]), "actualizado": f["actualizado"]} for f in filas}

    # Decisiones del agente y órdenes --------------------------------------
    def guardar_decision(self, decision: dict) -> bool:
        cur = self._ejecutar(
            "INSERT OR IGNORE INTO decisiones (id, ts, recibido, datos) VALUES (?, ?, ?, ?)",
            (str(decision.get("id")), str(decision.get("ts") or decision.get("creada") or ""), time.time(), json.dumps(decision)),
        )
        return cur.rowcount == 1

    def decisiones(self, limite: int = 50) -> list[dict]:
        filas = self._consultar("SELECT datos FROM decisiones ORDER BY recibido DESC LIMIT ?", (limite,))
        return [json.loads(f["datos"]) for f in filas]

    def guardar_orden(self, orden: dict, publicada: bool, solicitante: str | None = None) -> None:
        self._ejecutar(
            "INSERT OR REPLACE INTO ordenes (id, ts, origen, datos, publicada, solicitante) VALUES (?, ?, ?, ?, ?, ?)",
            (orden["id"], orden.get("creada", ""), orden.get("origen", ""), json.dumps(orden), int(publicada), solicitante),
        )

    def ordenes(self, limite: int = 50) -> list[dict]:
        filas = self._consultar("SELECT * FROM ordenes ORDER BY rowid DESC LIMIT ?", (limite,))
        return [dict(json.loads(f["datos"]), publicada=bool(f["publicada"]), solicitante=f["solicitante"]) for f in filas]
