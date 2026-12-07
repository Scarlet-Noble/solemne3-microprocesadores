"""Suscripción MQTT del backend (usuario `backend`: lee micro/<equipo>/# y publica órdenes manuales)."""
from __future__ import annotations

import json
import logging
import os
import threading
import time

from comun.config import parse_iso, topico
from comun.validacion import validar_telemetria

from .db import BaseDatos

log = logging.getLogger("backend.mqtt")


def procesar_mensaje(db: BaseDatos, topic: str, payload: bytes, retenido: bool = False) -> str:
    """Interpreta un mensaje MQTT y lo guarda. Devuelve una etiqueta de lo que hizo (útil en pruebas)."""
    partes = topic.split("/")
    if len(partes) < 3 or partes[0] != "micro":
        return "ignorado"
    resto = partes[2:]
    texto = payload.decode("utf-8", errors="replace")

    if len(resto) == 3 and resto[0] == "nodo" and resto[2] == "telemetria":
        try:
            crudo = json.loads(texto)
        except ValueError:
            return "rechazado: JSON inválido"
        msg, motivo = validar_telemetria(crudo)
        if msg is None or msg["nodo"] != resto[1]:
            log.warning("telemetría rechazada (%s): %s", motivo, texto[:200])
            return f"rechazado: {motivo}"
        nueva = db.guardar_lectura(msg, parse_iso(msg["ts"]).timestamp())
        return "guardada" if nueva else "duplicada"

    if len(resto) == 3 and resto[0] == "nodo" and resto[2] == "estado":
        db.poner_estado(f"nodo:{resto[1]}", texto.strip())
        return "estado_nodo"

    if resto == ["cluster", "lider"]:
        try:
            latido = json.loads(texto)
        except ValueError:
            return "rechazado: latido inválido"
        # Un latido retenido puede ser de un líder ya caído: no prueba que esté vivo.
        db.poner_estado("lider", latido, actualizado=0 if retenido else None)
        return "latido"

    if len(resto) == 3 and resto[0] == "actuador" and resto[2] == "estado":
        try:
            valor = json.loads(texto)
        except ValueError:
            valor = {"estado": texto.strip()}
        if not isinstance(valor, dict):
            valor = {"estado": str(valor)}
        db.poner_estado(f"actuador:{resto[1]}", valor)
        return "estado_actuador"

    if len(resto) == 3 and resto[0] == "actuador" and resto[2] == "cmd":
        try:
            orden = json.loads(texto)
        except ValueError:
            return "rechazado: orden inválida"
        if isinstance(orden, dict) and isinstance(orden.get("id"), str):
            db.guardar_orden(orden, publicada=True)
            if orden.get("origen") == "manual":
                db.poner_estado("ultima_manual", orden)
            return "orden"
        return "rechazado: orden inválida"

    if resto == ["agente", "decision"]:
        try:
            decision = json.loads(texto)
        except ValueError:
            return "rechazado: decisión inválida"
        if isinstance(decision, dict) and decision.get("id"):
            db.guardar_decision(decision)
            return "decision"
        return "rechazado: decisión inválida"

    return "ignorado"


class ClienteMQTT:
    def __init__(self, db: BaseDatos):
        self.db = db
        self.conectado = False
        self.ultimo_error: str | None = None
        self._cliente = None
        self._lock = threading.Lock()

    def iniciar(self) -> None:
        import paho.mqtt.client as mqtt

        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"backend-{os.environ.get('MAQUINA', 'x')}-{os.getpid()}")
        usuario = os.environ.get("MQTT_USER_BACKEND", "backend")
        c.username_pw_set(usuario, os.environ.get("MQTT_PASS_BACKEND") or None)
        c.reconnect_delay_set(1, 10)
        c.on_connect = self._al_conectar
        c.on_disconnect = self._al_desconectar
        c.on_message = self._al_mensaje
        host = os.environ.get("MQTT_HOST", "localhost")
        puerto = int(os.environ.get("MQTT_PORT", "1883"))
        c.connect_async(host, puerto, keepalive=15)
        c.loop_start()
        self._cliente = c
        log.info("MQTT: conectando a %s:%s como %s", host, puerto, usuario)

    def detener(self) -> None:
        if self._cliente is not None:
            self._cliente.loop_stop()
            self._cliente.disconnect()

    def _al_conectar(self, cliente, _userdata, _flags, reason_code, _props=None) -> None:
        if reason_code.is_failure:
            self.conectado = False
            self.ultimo_error = str(reason_code)
            log.error("MQTT rechazó la conexión: %s", reason_code)
            return
        self.conectado = True
        self.ultimo_error = None
        cliente.subscribe(topico("#"), qos=1)
        log.info("MQTT conectado y suscrito a %s", topico("#"))

    def _al_desconectar(self, _cliente, _userdata, _flags, reason_code, _props=None) -> None:
        self.conectado = False
        self.ultimo_error = str(reason_code)
        log.warning("MQTT desconectado: %s", reason_code)

    def _al_mensaje(self, _cliente, _userdata, msg) -> None:
        try:
            procesar_mensaje(self.db, msg.topic, msg.payload, bool(msg.retain))
        except Exception:  # un mensaje malo no debe tumbar el hilo de MQTT
            log.exception("error procesando %s", msg.topic)

    def publicar(self, topic: str, payload: dict, retain: bool = False, espera_s: float = 5.0) -> bool:
        """Publica con QoS 1 y espera el PUBACK. Devuelve True si el broker lo confirmó."""
        if self._cliente is None or not self.conectado:
            return False
        with self._lock:
            info = self._cliente.publish(topic, json.dumps(payload), qos=1, retain=retain)
        inicio = time.monotonic()
        while not info.is_published() and time.monotonic() - inicio < espera_s:
            time.sleep(0.05)
        return info.is_published()
