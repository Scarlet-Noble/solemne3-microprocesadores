"""Puente serie -> MQTT (corre en la Raspberry y en el PC). Rol: Redes y MQTT + Clúster.

Responsabilidades (ver docs/requisitos.md, secciones 2, 3, 6 y 7):
  1. Leer líneas JSON del Arduino por USB serie, agregar "ts" (UTC ISO 8601)
     y publicar en micro/{equipo}/nodo/{id}/telemetria (QoS 1).
  2. Cola local en SQLite (puente/almacen.py): todo se guarda antes de enviar y
     se borra tras el PUBACK; si el broker no responde se reenvía en orden al
     volver, sin saltos en "seq" (prueba de caos 3).
  3. Last Will "offline" retenido en micro/{equipo}/nodo/{id}/estado; si se
     desconecta el USB publica "sin_arduino" (prueba de caos 1).
  4. Clúster: el líder publica un latido retenido cada 5 s en cluster/lider;
     si falta 15 s, el respaldo asume (prueba de caos 2). Regla: es líder la
     máquina sana de menor prioridad (raspberry=1, pc=2).
  5. Solo el líder: exporta el dataset a Hugging Face cada 10 min y descarga
     decision.json del agente, la valida contra politicas.json y la publica en
     actuador/{nombre}/cmd. Ambas máquinas descargan model.json (lectura, sin
     efectos) para que los dos backends puedan predecir.
  6. Reenvía al Arduino las órdenes válidas de su actuador y el latido.

Usuarios MQTT (mínimo privilegio, ver broker/acl): `nodo` (telemetría, estados,
lee órdenes y latido), `lider` (latido) y `agente` (publica órdenes y decisiones).

Uso:  python puente/puente.py              (lee .env y proyecto.json)
      python puente/puente.py --simular    (sin Arduino: genera lecturas falsas)
"""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):  # ejecutado como script: importar desde la raíz del repo
    sys.path[0] = str(Path(__file__).resolve().parent.parent)

import argparse
import json
import logging
import math
import os
import random
import threading
import time
from datetime import datetime, timedelta

from comun.config import (PROYECTO, RAIZ, ahora_utc, cargar_env, cargar_politicas, iso,
                          nodos_de_maquina, topico)
from comun.validacion import accion_segura, orden_a_serie, validar_limites, validar_orden
from puente import nube
from puente.almacen import Almacen

log = logging.getLogger("puente")


# ---------------------------------------------------------------------------
# Funciones puras (probadas en tests/test_puente.py)
# ---------------------------------------------------------------------------
def con_hora(linea: str, ahora: datetime | None = None) -> dict | None:
    """Convierte una línea del Arduino en telemetría con "ts", o None si no es telemetría válida."""
    try:
        msg = json.loads(linea)
    except json.JSONDecodeError:
        return None
    if not isinstance(msg, dict) or "nodo" not in msg or "lecturas" not in msg:
        return None
    msg["ts"] = iso(ahora or ahora_utc())
    return msg


def es_lider(mi_prioridad: int, latidos: dict[str, tuple[int, float]], ahora_mono: float,
             timeout_s: float, conectado: bool, yo: str) -> bool:
    """Líder = máquina conectada sin otra de mejor prioridad con latido fresco.

    latidos: {maquina: (prioridad, instante monotónico del último latido EN VIVO)}.
    """
    if not conectado:
        return False
    for maquina, (prio, visto) in latidos.items():
        if maquina != yo and prio < mi_prioridad and ahora_mono - visto < timeout_s:
            return False
    return True


def evaluar_decision(decision: object, politicas: dict, almacen: Almacen, ahora: datetime,
                     ultima_manual: datetime | None) -> tuple[dict | None, dict]:
    """Valida la decision.json del agente. Devuelve (orden_a_publicar | None, registro_para_backend)."""
    if not isinstance(decision, dict) or not isinstance(decision.get("id"), str):
        return None, {"id": f"invalida-{iso(ahora)}", "estado": "rechazada", "motivo_rechazo": "decision.json sin id"}
    registro = {k: decision.get(k) for k in ("id", "accion", "duracion_s", "motivo", "modo", "prediccion",
                                             "valor_actual", "creada", "expira", "actuador")}
    registro["ts"] = iso(ahora)
    if decision.get("accion") in (None, "ninguna"):
        return None, registro | {"estado": "sin_accion"}
    orden = {k: decision.get(k) for k in ("id", "actuador", "accion", "duracion_s", "motivo", "creada", "expira")}
    orden["origen"] = "agente"
    ok, motivo = validar_orden(orden, politicas, ahora, ids_vistos=None)
    if ok:
        previas = almacen.acciones_desde(ahora - timedelta(hours=1))
        ok, motivo = validar_limites(orden, politicas, ahora, previas, ultima_manual)
    if not ok:
        return None, registro | {"estado": "rechazada", "motivo_rechazo": motivo}
    return orden, registro | {"estado": "aceptada"}


# ---------------------------------------------------------------------------
# Puerto serie (real o simulado)
# ---------------------------------------------------------------------------
class SerieSimulada:
    """Imita al Arduino: telemetría cada 2 s y respuesta a órdenes (para probar sin hardware)."""

    def __init__(self, nodo: str):
        self.nodo, self.seq, self.t0 = nodo, 0, time.monotonic()
        self.variables = PROYECTO["nodos"][nodo]["variables"]
        self.salida: list[bytes] = []
        self.proxima = 0.0
        self.encendido_hasta = 0.0
        self.base = {v: (a + b) / 2 for v, (a, b) in self.variables.items()}

    def readline(self) -> bytes:
        if self.salida:
            return self.salida.pop(0)
        ahora = time.monotonic()
        if self.encendido_hasta and ahora >= self.encendido_hasta:  # fin de la acción, como el firmware
            self.encendido_hasta = 0
            return json.dumps({"nodo": self.nodo, "actuador": "apagado"}).encode() + b"\n"
        if ahora < self.proxima:
            time.sleep(min(0.2, self.proxima - ahora))
            return b""
        self.proxima = ahora + 2.0
        self.seq += 1
        lecturas = {}
        for v, (a, b) in self.variables.items():
            # La variable crítica baja lento (se "seca") y el actuador la recupera.
            if v == PROYECTO["variable_critica"]:
                self.base[v] += 0.8 if ahora < self.encendido_hasta else -0.05
                self.base[v] = min(max(self.base[v], a + 1), b - 1)
                val = self.base[v] + random.uniform(-0.3, 0.3)
            else:
                val = (a + b) / 2 + (b - a) * 0.1 * math.sin((ahora - self.t0) / 60)
            lecturas[v] = round(val, 1)
        return (json.dumps({"nodo": self.nodo, "seq": self.seq, "lecturas": lecturas}) + "\n").encode()

    def write(self, datos: bytes) -> None:
        linea = datos.decode().strip()
        if linea.startswith("ORDEN,"):
            _, _id, accion, dur, vence = linea.split(",")
            if int(vence) <= 0:
                return
            if accion == "encender":
                self.encendido_hasta = time.monotonic() + int(dur)
                estado = "encendido"
            else:
                self.encendido_hasta = 0
                estado = "apagado"
            self.salida.append(json.dumps({"nodo": self.nodo, "actuador": estado}).encode() + b"\n")

    def close(self) -> None:
        pass


# ---------------------------------------------------------------------------
# Puente
# ---------------------------------------------------------------------------
class Puente:
    def __init__(self, simular: bool = False):
        self.maquina = os.environ.get("MAQUINA", "raspberry")
        nodos = nodos_de_maquina(self.maquina)
        self.nodo = os.environ.get("NODO") or (nodos[0] if nodos else None)
        if self.nodo not in PROYECTO["nodos"]:
            raise SystemExit(f"No hay nodo para MAQUINA={self.maquina}: revisen proyecto.json o definan NODO")
        cfg = PROYECTO["cluster"]
        self.prioridad = int(cfg.get("prioridad", {}).get(self.maquina, 9))
        self.latido_s = float(cfg["latido_s"])
        self.timeout_lider_s = float(cfg["timeout_lider_s"])
        self.actuador = PROYECTO["nodos"][self.nodo].get("actuador")
        self.simular = simular
        self.almacen = Almacen(Path(os.environ.get("PUENTE_ESTADO_DIR") or RAIZ / "puente" / "cola") / f"{self.maquina}.db")
        self.db_backend = self._ruta(os.environ.get("DB_PATH", "datos/lecturas.db"))
        self.modelo_destino = self._ruta(os.environ.get("MODELO_PATH", "datos/model.json"))
        self.politicas = cargar_politicas()
        self.latidos: dict[str, tuple[int, float]] = {}
        self.ultimo_latido_visto = 0.0  # de cualquier líder (incluido yo)
        self.ultima_manual: datetime | None = None
        self.serie = None
        self.lora_tx = None
        if os.environ.get("LORA_TX_PORT"):  # reenvía la telemetría del Arduino por LoRa
            from puente.lora import LoRaTx

            self.lora_tx = LoRaTx(os.environ["LORA_TX_PORT"], float(os.environ.get("LORA_TX_PERIODO_S", "5")))
        self.serie_lock = threading.Lock()
        self.arduino_ok = False
        self.lider = False
        self.parar = threading.Event()
        self.mqtt_nodo = self.mqtt_lider = self.mqtt_agente = None
        self.conectados = {"nodo": False, "lider": False, "agente": False}

    @staticmethod
    def _ruta(p: str) -> Path:
        return Path(p) if Path(p).is_absolute() else RAIZ / p

    # MQTT -------------------------------------------------------------------
    def _cliente(self, rol: str, will: tuple[str, str] | None = None):
        import paho.mqtt.client as mqtt

        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"puente-{self.maquina}-{rol}", clean_session=False)
        usuario = os.environ.get(f"MQTT_USER_{rol.upper()}", rol)
        c.username_pw_set(usuario, os.environ.get(f"MQTT_PASS_{rol.upper()}") or None)
        if will:
            c.will_set(will[0], will[1], qos=1, retain=True)
        c.reconnect_delay_set(1, 10)
        c.max_queued_messages_set(1000)

        def al_conectar(cli, _u, _f, rc, _p=None):
            self.conectados[rol] = not rc.is_failure
            if rc.is_failure:
                log.error("MQTT %s rechazado: %s", rol, rc)
                return
            log.info("MQTT %s conectado", rol)
            if rol == "nodo":
                cli.subscribe([(topico("cluster", "lider"), 1), (topico("actuador", "+", "cmd"), 1)])
                self.almacen.encolar(topico("nodo", self.nodo, "estado"),
                                     "online" if self.arduino_ok or self.simular else "sin_arduino", retener=True)

        def al_desconectar(_cli, _u, _f, rc, _p=None):
            self.conectados[rol] = False
            log.warning("MQTT %s desconectado: %s", rol, rc)

        c.on_connect, c.on_disconnect = al_conectar, al_desconectar
        if rol == "nodo":
            c.on_message = self._al_mensaje
        c.connect_async(os.environ.get("MQTT_HOST", "localhost"), int(os.environ.get("MQTT_PORT", "1883")), keepalive=10)
        c.loop_start()
        return c

    def _al_mensaje(self, _cli, _u, msg) -> None:
        try:
            if msg.topic == topico("cluster", "lider"):
                if msg.retain:
                    return  # retenido = foto vieja, no prueba que el líder siga vivo
                latido = json.loads(msg.payload)
                ahora = time.monotonic()
                self.latidos[str(latido["lider"])] = (int(latido.get("prioridad", 9)), ahora)
                self.ultimo_latido_visto = ahora
            elif msg.topic.endswith("/cmd"):
                self._orden_recibida(json.loads(msg.payload), msg.topic.split("/")[-2])
        except (ValueError, KeyError, TypeError):
            log.warning("mensaje inválido en %s", msg.topic)

    def _orden_recibida(self, orden: dict, actuador: str) -> None:
        ahora = ahora_utc()
        if isinstance(orden, dict) and orden.get("origen") == "manual":
            self.ultima_manual = ahora
        if actuador != self.actuador:
            return
        ok, motivo = validar_orden(orden, self.politicas, ahora)
        if ok and orden.get("actuador") != actuador:
            ok, motivo = False, "actuador del tópico y de la orden no coinciden"
        if ok and self.almacen.orden_vista(orden["id"]):
            ok, motivo = False, f"id repetido: {orden['id']}"
        if not ok:
            log.warning("orden descartada: %s", motivo)
            return
        self.almacen.marcar_orden(orden["id"], ahora)
        if self._escribir_serie(orden_a_serie(orden, ahora)):
            log.info("orden %s → Arduino (%s %ss, origen %s)", orden["id"], orden["accion"], orden.get("duracion_s"), orden["origen"])

    # Serie ------------------------------------------------------------------
    def _abrir_serie(self):
        if self.simular:
            return SerieSimulada(self.nodo)
        if os.environ.get("LORA_RX_PORT"):  # nodo remoto: la telemetría llega por LoRa
            from puente.lora import SerieLoRaRx

            return SerieLoRaRx(os.environ["LORA_RX_PORT"], self.nodo)
        import serial

        return serial.Serial(os.environ.get("SERIAL_PORT", "/dev/ttyACM0"),
                             int(os.environ.get("SERIAL_BAUD", "115200")), timeout=1)

    def _escribir_serie(self, linea: str) -> bool:
        with self.serie_lock:
            if self.serie is None:
                return False
            try:
                self.serie.write((linea + "\n").encode())
                return True
            except Exception as e:  # serial.SerialException u OSError
                log.warning("no se pudo escribir al Arduino: %s", e)
                return False

    def _marcar_arduino(self, ok: bool) -> None:
        if ok != self.arduino_ok:
            self.arduino_ok = ok
            self.almacen.encolar(topico("nodo", self.nodo, "estado"), "online" if ok else "sin_arduino", retener=True)
            log.info("Arduino %s", "conectado" if ok else "desconectado")

    def hilo_serie(self) -> None:
        sin_datos_desde = time.monotonic()
        while not self.parar.is_set():
            if self.serie is None:
                try:
                    s = self._abrir_serie()
                    with self.serie_lock:
                        self.serie = s
                    log.info("puerto serie abierto%s", " (simulado)" if self.simular else "")
                    sin_datos_desde = time.monotonic()
                except Exception as e:
                    self._marcar_arduino(False)
                    log.debug("puerto serie no disponible: %s", e)
                    self.parar.wait(2)
                    continue
            try:
                crudo = self.serie.readline()
            except Exception as e:
                log.warning("se perdió el puerto serie: %s", e)
                with self.serie_lock:
                    try:
                        self.serie.close()
                    except Exception:
                        pass
                    self.serie = None
                self._marcar_arduino(False)
                continue
            if not crudo:
                if time.monotonic() - sin_datos_desde > 10:
                    self._marcar_arduino(False)
                continue
            self._linea(crudo.decode("utf-8", errors="replace").strip())
            sin_datos_desde = time.monotonic()

    def _linea(self, linea: str) -> None:
        try:
            msg = json.loads(linea)
        except json.JSONDecodeError:
            log.debug("línea no JSON del Arduino: %r", linea[:80])
            return
        if not isinstance(msg, dict) or msg.get("nodo") != self.nodo:
            return
        if "actuador" in msg and self.actuador:
            self._marcar_arduino(True)
            estado = {"estado": str(msg["actuador"]), "nodo": self.nodo, "ts": iso(ahora_utc())}
            self.almacen.encolar(topico("actuador", self.actuador, "estado"), json.dumps(estado), retener=True)
            return
        tel = con_hora(linea)
        if tel is None:
            return
        self._marcar_arduino(True)
        self.almacen.encolar(topico("nodo", self.nodo, "telemetria"), json.dumps(tel))
        if self.lora_tx:
            self.lora_tx.enviar(linea)

    # Cola → broker ----------------------------------------------------------
    def hilo_envio(self) -> None:
        while not self.parar.is_set():
            if not self.conectados["nodo"]:
                self.parar.wait(0.5)
                continue
            lote = self.almacen.siguientes(50)
            if not lote:
                self.parar.wait(0.2)
                continue
            for id_, top, payload, qos, retener in lote:
                info = self.mqtt_nodo.publish(top, payload, qos=qos, retain=retener)
                limite = time.monotonic() + 5
                while not info.is_published() and time.monotonic() < limite and not self.parar.is_set():
                    time.sleep(0.02)
                if not info.is_published():
                    log.warning("sin PUBACK: quedan %d mensajes en cola", self.almacen.pendientes())
                    break  # se reintenta en orden; no se salta ninguno
                self.almacen.borrar(id_)

    # Clúster ----------------------------------------------------------------
    def hilo_cluster(self) -> None:
        # Gracia al arrancar: un respaldo espera un timeout completo escuchando latidos
        # antes de asumir, para no haber dos líderes si ambas máquinas parten juntas.
        mejor = min(PROYECTO["cluster"].get("prioridad", {self.maquina: self.prioridad}).values())
        listo_en = time.monotonic() + (0 if self.prioridad <= mejor else self.timeout_lider_s)
        while not self.parar.is_set():
            ahora = time.monotonic()
            era = self.lider
            self.lider = ahora >= listo_en and es_lider(self.prioridad, self.latidos, ahora, self.timeout_lider_s,
                                                        self.conectados["lider"], self.maquina)
            if self.lider != era:
                log.warning("ROL: %s es ahora %s", self.maquina, "LÍDER" if self.lider else "respaldo")
            if self.lider:
                latido = {"lider": self.maquina, "prioridad": self.prioridad, "nodo": self.nodo, "ts": iso(ahora_utc())}
                self.mqtt_lider.publish(topico("cluster", "lider"), json.dumps(latido), qos=1, retain=True)
                self.ultimo_latido_visto = ahora
            # El Arduino recibe LATIDO solo mientras exista un líder vivo; si no, a los 60 s pasa a modo seguro.
            if ahora - self.ultimo_latido_visto < self.timeout_lider_s:
                self._escribir_serie("LATIDO")
            self.parar.wait(self.latido_s)

    # Tareas con internet ----------------------------------------------------
    def hilo_nube(self) -> None:
        exportar_cada = float(PROYECTO["dataset"]["exportar_cada_min"]) * 60
        cada_modelo = float(os.environ.get("MODELO_CADA_S", "600"))
        cada_decision = float(os.environ.get("DECISION_CADA_S", "30"))
        prox = {"exportar": time.monotonic() + 60, "modelo": time.monotonic() + 5, "decision": time.monotonic() + 10}
        while not self.parar.is_set():
            ahora = time.monotonic()
            if ahora >= prox["modelo"]:
                prox["modelo"] = ahora + cada_modelo
                self._intentar("modelo", lambda: nube.descargar_modelo(self.modelo_destino))
            if self.lider and ahora >= prox["exportar"]:
                prox["exportar"] = ahora + exportar_cada
                self._intentar("exportar", lambda: nube.exportar_dataset(self.db_backend, self.almacen, ahora_utc()))
            if self.lider and ahora >= prox["decision"]:
                prox["decision"] = ahora + cada_decision
                self._intentar("decision", self.revisar_decision)
            self.parar.wait(1)

    def _intentar(self, nombre: str, fn) -> None:
        try:
            r = fn()
            if r not in (None, 0, "sin cambios"):
                log.info("%s: %s", nombre, r)
        except Exception as e:  # sin internet: se sigue en local y se reintenta después (caos 4)
            log.warning("%s falló (se reintenta luego): %s", nombre, e)

    def revisar_decision(self) -> str | None:
        try:
            politicas = nube.leer_drive("politicas.json")
            if isinstance(politicas, dict) and politicas.get("acciones_permitidas"):
                self.politicas = politicas
        except Exception as e:
            log.debug("politicas.json de Drive no disponible, se usa la copia: %s", e)
        decision = nube.leer_drive("decision.json")
        if decision is None:
            return None
        did = decision.get("id") if isinstance(decision, dict) else None
        if did and self.almacen.obtener(f"decision:{did}"):
            return None  # ya procesada
        ahora = ahora_utc()
        orden, registro = evaluar_decision(decision, self.politicas, self.almacen, ahora, self.ultima_manual)
        if did:
            self.almacen.poner(f"decision:{did}", registro["estado"])
        if orden:
            info = self.mqtt_agente.publish(topico("actuador", orden["actuador"], "cmd"), json.dumps(orden), qos=1)
            info.wait_for_publish(5)
            if orden["accion"] != accion_segura(self.politicas):
                self.almacen.registrar_accion(orden["id"], ahora)
        self.mqtt_agente.publish(topico("agente", "decision"), json.dumps(registro), qos=1)
        return f"decisión {registro['id']}: {registro['estado']} {registro.get('motivo_rechazo', '')}".strip()

    # Arranque ---------------------------------------------------------------
    def correr(self) -> None:
        log.info("puente %s · nodo %s · prioridad %d · actuador %s", self.maquina, self.nodo, self.prioridad, self.actuador)
        self.mqtt_nodo = self._cliente("nodo", will=(topico("nodo", self.nodo, "estado"), "offline"))
        self.mqtt_lider = self._cliente("lider")
        self.mqtt_agente = self._cliente("agente")
        hilos = [threading.Thread(target=f, name=f.__name__, daemon=True)
                 for f in (self.hilo_serie, self.hilo_envio, self.hilo_cluster, self.hilo_nube)]
        for h in hilos:
            h.start()
        try:
            while True:
                time.sleep(30)
                log.info("estado: líder=%s arduino=%s cola=%d mqtt=%s", self.lider, self.arduino_ok,
                         self.almacen.pendientes(), self.conectados)
        except KeyboardInterrupt:
            self.parar.set()


def main() -> None:
    cargar_env()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--simular", action="store_true", help="sin Arduino: genera lecturas falsas")
    args = ap.parse_args()
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    Puente(simular=args.simular).correr()


if __name__ == "__main__":
    main()
