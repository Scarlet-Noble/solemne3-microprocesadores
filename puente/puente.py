"""Puente serie -> MQTT (corre en la Raspberry y en el PC). Rol: Redes y MQTT + Clúster.

Responsabilidades (ver docs/requisitos.md, secciones 2, 3, 6 y 7):
  1. Leer líneas JSON del Arduino por USB serie, agregar "ts" (UTC ISO 8601)
     y publicar en micro/{equipo}/nodo/{id}/telemetria (QoS 1).
  2. Cola local (p. ej. SQLite) si el broker no responde; reenviar en orden
     al volver, sin saltos en "seq" (prueba de caos 3).
  3. Last Will "offline" retenido en micro/{equipo}/nodo/{id}/estado.
  4. Clúster: el líder publica un latido retenido cada 5 s en cluster/lider;
     si falta 15 s, el respaldo asume (prueba de caos 2).
  5. Solo el líder: exportar el dataset a Hugging Face cada 10 min, descargar
     model.json (validar versión, esquema y hash; si falla, seguir con el
     anterior) y descargar decision.json del agente, validarla contra
     politicas.json y publicarla en actuador/{nombre}/cmd.
  6. Reenviar al Arduino las órdenes válidas de su actuador y el latido.

Uso:  python puente/puente.py            (lee .env y proyecto.json)
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PROYECTO = json.loads((RAIZ / "proyecto.json").read_text(encoding="utf-8"))
EQUIPO = os.environ.get("EQUIPO", PROYECTO["equipo"])


def topico(*partes: str) -> str:
    return "/".join(["micro", EQUIPO, *partes])


def con_hora(linea: str) -> dict | None:
    """Convierte una línea del Arduino en telemetría con "ts", o None si no es válida."""
    try:
        msg = json.loads(linea)
    except json.JSONDecodeError:
        return None
    if not isinstance(msg, dict) or "nodo" not in msg or "lecturas" not in msg:
        return None
    msg["ts"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return msg


def main() -> None:
    # TODO(redes): conectar paho-mqtt con usuario "nodo" (MQTT_USER_NODO / MQTT_PASS_NODO),
    #   will_set(topico("nodo", id, "estado"), "offline", qos=1, retain=True).
    # TODO(redes): abrir SERIAL_PORT con pyserial, leer líneas, con_hora(), publicar o encolar.
    # TODO(cluster): latido del líder y elección (cluster.latido_s / cluster.timeout_lider_s).
    # TODO(datos): exportación a Hugging Face cada dataset.exportar_cada_min (solo el líder).
    # TODO(agente): descargar decision.json, validar contra agente/politicas.json, publicar orden.
    raise SystemExit("puente.py: esqueleto — falta implementar (ver docstring)")


if __name__ == "__main__":
    main()
