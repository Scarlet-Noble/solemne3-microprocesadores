"""Pruebas de comun/validacion.py: qué telemetría y qué órdenes se aceptan o se descartan.

Respaldan la prueba de caos 5 (orden vencida) y el requisito del firmware de
descartar órdenes vencidas o repetidas.
"""
from datetime import datetime, timedelta, timezone

from comun.config import cargar_politicas, iso
from comun.validacion import validar_orden, validar_telemetria

POL = cargar_politicas()  # agente/politicas.json: led_alerta, encender/apagar, máx. 300 s
AHORA = datetime(2026, 12, 1, 10, 16, tzinfo=timezone.utc)  # hora fija: la prueba da siempre lo mismo


def _telemetria(**lecturas):
    """Mensaje como el que publica el puente del nodo n1."""
    return {"nodo": "n1", "seq": 7, "ts": "2026-12-01T10:15:30Z", "lecturas": lecturas}


def _orden(**cambios):
    """Orden válida al LED; cada prueba cambia solo el campo que quiere romper."""
    orden = {"id": "eq01-20261201T1016", "actuador": "led_alerta", "accion": "encender",
             "duracion_s": 120, "origen": "agente", "expira": iso(AHORA + timedelta(minutes=5))}
    orden.update(cambios)
    return orden


# ---------- Telemetría ----------

def test_telemetria_valida_se_acepta():
    limpio, motivo = validar_telemetria(_telemetria(temp_c=24.6, humedad_pct=41.5))
    assert motivo == "ok"
    assert limpio["lecturas"] == {"temp_c": 24.6, "humedad_pct": 41.5}


def test_telemetria_descarta_nan_y_fuera_de_rango():
    # El NaN y los 500 °C (fuera de -40..120 del HTS221) se descartan; la humedad sigue.
    limpio, _ = validar_telemetria(_telemetria(temp_c=float("nan"), humedad_pct=41.5))
    assert limpio["lecturas"] == {"humedad_pct": 41.5}
    limpio, _ = validar_telemetria(_telemetria(temp_c=500, humedad_pct=41.5))
    assert limpio["lecturas"] == {"humedad_pct": 41.5}


def test_telemetria_sin_lecturas_validas_se_rechaza():
    limpio, motivo = validar_telemetria(_telemetria(temp_c=float("nan")))
    assert limpio is None and motivo == "ninguna lectura válida"


def test_telemetria_de_nodo_desconocido_se_rechaza():
    msg = _telemetria(temp_c=24.6)
    msg["nodo"] = "n9"
    limpio, motivo = validar_telemetria(msg)
    assert limpio is None and "nodo desconocido" in motivo


# ---------- Órdenes al actuador ----------

def test_orden_valida_se_acepta():
    assert validar_orden(_orden(), POL, AHORA) == (True, "ok")


def test_orden_vencida_se_rechaza():
    # Caos 5: la orden expiró hace 1 minuto.
    vencida = _orden(expira=iso(AHORA - timedelta(minutes=1)))
    assert validar_orden(vencida, POL, AHORA) == (False, "orden vencida")


def test_orden_repetida_se_rechaza():
    # El mismo id ya se aplicó una vez: no se vuelve a aplicar.
    ok, motivo = validar_orden(_orden(), POL, AHORA, ids_vistos={"eq01-20261201T1016"})
    assert not ok and "id repetido" in motivo


def test_accion_o_actuador_no_permitido_se_rechaza():
    ok, motivo = validar_orden(_orden(accion="parpadear"), POL, AHORA)
    assert not ok and "acción no permitida" in motivo
    ok, motivo = validar_orden(_orden(actuador="bomba"), POL, AHORA)
    assert not ok and "actuador no permitido" in motivo


def test_duracion_fuera_de_politica_se_rechaza():
    # politicas.json permite como máximo 300 s encendido.
    ok, motivo = validar_orden(_orden(duracion_s=3000), POL, AHORA)
    assert not ok and "duracion_s fuera de política" in motivo


def test_apagar_no_necesita_duracion():
    # Ir al estado seguro (apagar) siempre se permite, aunque venga sin duración.
    assert validar_orden(_orden(accion="apagar", duracion_s=0), POL, AHORA) == (True, "ok")
