"""Salto LoRa punto a punto (LoRa-E5, firmware AT, modo TEST) entre la Raspberry y el PC.

- LoRaTx (Raspberry): toma cada línea de telemetría del Arduino y la manda por el E5.
  Mejor esfuerzo: sin reintentos, para no frenar el puente; el receptor mide lo que se pierde.
- SerieLoRaRx (PC): se comporta como el puerto serie del nodo n2: readline() entrega la
  telemetría recibida, con "nodo" reescrito a n2 y su propia seq, así el resto del puente
  la trata como un nodo más. La pérdida del enlace se mide con la seq de origen.
"""
from __future__ import annotations

import json
import logging
import os
import queue
import threading
import time

log = logging.getLogger("puente.lora")

CONFIG = os.environ.get("LORA_CFG", "915,SF7,125,8,8,14,ON,OFF,OFF")  # igual en ambos lados
PUERTO_BAUD = 9600


def hex_a_json(h: str) -> dict | None:
    try:
        msg = json.loads(bytes.fromhex(h).decode())
    except (ValueError, UnicodeDecodeError):
        return None
    return msg if isinstance(msg, dict) and "lecturas" in msg else None


def extraer_rx(linea: str) -> str | None:
    """'+TEST: RX "4A4B"' -> '4A4B'."""
    if '+TEST: RX "' not in linea:
        return None
    try:
        return linea.split('"')[1]
    except IndexError:
        return None


class _E5:
    def __init__(self, puerto: str):
        import serial

        self.s = serial.Serial(puerto, PUERTO_BAUD, timeout=0.2)
        self.buf = b""

    def linea(self) -> str | None:
        self.buf += self.s.read(self.s.in_waiting or 1)
        if b"\n" not in self.buf:
            return None
        crudo, self.buf = self.buf.split(b"\n", 1)
        return crudo.decode(errors="replace").strip()

    def cmd(self, comando: str, esperar: str, timeout: float = 3) -> None:
        self.s.write((comando + "\r\n").encode())
        fin = time.time() + timeout
        while time.time() < fin:
            l = self.linea()
            if l and esperar in l:
                return
            if l and "ERROR" in l:
                raise RuntimeError(f"{comando} -> {l}")
        raise RuntimeError(f"Sin respuesta a {comando} (esperaba {esperar})")

    def configurar(self) -> None:
        self.cmd("AT", "+AT: OK")
        self.cmd("AT+MODE=TEST", "+MODE: TEST")
        self.cmd(f"AT+TEST=RFCFG,{CONFIG}", "+TEST: RFCFG")


class LoRaTx:
    """Envía telemetría por LoRa en un hilo propio (la transmisión tarda ~0,2 s)."""

    def __init__(self, puerto: str, periodo_s: float = 5.0):
        self.puerto, self.periodo_s = puerto, periodo_s
        self.cola: queue.Queue[str] = queue.Queue(maxsize=1)
        self.ultimo_envio = 0.0
        self.enviados = 0
        self.contador = 0  # numeración propia del enlace ("ls"): sus saltos son paquetes perdidos
        threading.Thread(target=self._hilo, daemon=True).start()

    def enviar(self, linea: str) -> None:
        if time.monotonic() - self.ultimo_envio < self.periodo_s or len(linea.encode()) > 200:
            return
        self.ultimo_envio = time.monotonic()
        try:
            self.cola.put_nowait(linea)
        except queue.Full:
            pass

    def _hilo(self) -> None:
        e5 = None
        while True:
            linea = self.cola.get()
            try:
                msg = json.loads(linea)
                self.contador += 1
                msg["ls"] = self.contador
                linea = json.dumps(msg, separators=(",", ":"))
            except ValueError:
                continue
            try:
                if e5 is None:
                    e5 = _E5(self.puerto)
                    e5.configurar()
                e5.cmd(f'AT+TEST=TXLRPKT,"{linea.encode().hex()}"', "TX DONE", 10)
                self.enviados += 1
            except Exception as e:  # puerto ausente o E5 sin respuesta: reintenta con la próxima
                log.warning("LoRa TX falló: %s", e)
                e5 = None


class SerieLoRaRx:
    """Imita la interfaz mínima de serial.Serial (readline, write, close) sobre un E5 receptor."""

    def __init__(self, puerto: str, nodo: str = "n2"):
        self.nodo = nodo
        self.e5 = _E5(puerto)
        self.e5.configurar()
        self.e5.cmd("AT+TEST=RXLRPKT", "+TEST: RXLRPKT")
        self.seq = 0
        self.seq_origen: int | None = None
        self.perdidos = 0

    def readline(self) -> bytes:
        l = self.e5.linea()
        h = extraer_rx(l) if l else None
        msg = hex_a_json(h) if h else None
        if msg is None:
            return b""
        so = msg.pop("ls", None)  # numeración del enlace puesta por LoRaTx
        if isinstance(so, int):
            if self.seq_origen is not None and so > self.seq_origen + 1:
                self.perdidos += so - self.seq_origen - 1
                log.info("LoRa: faltan %d paquetes (acumulado %d)", so - self.seq_origen - 1, self.perdidos)
            self.seq_origen = so
        self.seq += 1
        msg.update({"nodo": self.nodo, "seq": self.seq})
        return (json.dumps(msg) + "\n").encode()

    def write(self, _datos: bytes) -> int:  # el actuador no está de este lado
        return 0

    def close(self) -> None:
        self.e5.s.close()
