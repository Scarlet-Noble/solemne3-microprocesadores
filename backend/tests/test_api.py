"""Pruebas de rutas (se ejecutan en GitHub Actions: .github/workflows/pruebas.yml)."""
import json
from datetime import timedelta

from fastapi.testclient import TestClient

from backend.app import main
from backend.app.main import app
from backend.app.mqtt import procesar_mensaje
from comun.config import ahora_utc, iso, topico

cliente = TestClient(app)
AUTH = {"Authorization": "Bearer token-de-prueba"}


def _telemetria(nodo="n1", seq=1, hum=41.5, temp=24.6, ts=None):
    ts = ts or iso(ahora_utc())
    return json.dumps({"nodo": nodo, "seq": seq, "ts": ts,
                       "lecturas": {"temp_c": hum, "humedad_pct": temp}}).encode()


def test_salud():
    r = cliente.get("/api/salud")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["backend"] == "ok"
    assert cuerpo["base"] == "ok"
    assert cuerpo["broker"] == "desconectado"


def test_lecturas_responde_lista():
    r = cliente.get("/api/lecturas", params={"nodo": "n1"})
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_telemetria_se_guarda_y_filtra_por_nodo():
    ts = iso(ahora_utc())
    assert procesar_mensaje(main.db, topico("nodo", "n1", "telemetria"), _telemetria("n1", 100, ts=ts)) == "guardada"
    assert procesar_mensaje(main.db, topico("nodo", "n2", "telemetria"), _telemetria("n2", 100, ts=ts)) == "guardada"
    r = cliente.get("/api/lecturas", params={"nodo": "n2"})
    assert r.status_code == 200
    assert r.json() and all(l["nodo"] == "n2" for l in r.json())


def test_telemetria_duplicada_no_se_inserta_dos_veces():
    ts = iso(ahora_utc())
    msg = _telemetria("n1", 200, ts=ts)
    assert procesar_mensaje(main.db, topico("nodo", "n1", "telemetria"), msg) == "guardada"
    assert procesar_mensaje(main.db, topico("nodo", "n1", "telemetria"), msg) == "duplicada"
    filas = [l for l in cliente.get("/api/lecturas", params={"nodo": "n1"}).json() if l["seq"] == 200]
    assert len(filas) == 1


def test_telemetria_fuera_de_rango_se_descarta():
    malo = _telemetria("n1", 300, hum=150.0, temp=-40.0)
    assert procesar_mensaje(main.db, topico("nodo", "n1", "telemetria"), malo).startswith("rechazado")
    parcial = _telemetria("n1", 301, hum=150.0, temp=20.0)
    assert procesar_mensaje(main.db, topico("nodo", "n1", "telemetria"), parcial) == "guardada"
    fila = [l for l in cliente.get("/api/lecturas", params={"nodo": "n1"}).json() if l["seq"] == 301][0]
    assert fila["lecturas"] == {"humedad_pct": 20.0}


def test_telemetria_nodo_no_coincide_con_topico():
    assert procesar_mensaje(main.db, topico("nodo", "n2", "telemetria"), _telemetria("n1", 400)).startswith("rechazado")


def test_lecturas_desde_invalido():
    assert cliente.get("/api/lecturas", params={"desde": "ayer"}).status_code == 422


def test_lecturas_desde_filtra():
    viejo = iso(ahora_utc() - timedelta(days=2))
    procesar_mensaje(main.db, topico("nodo", "n1", "telemetria"), _telemetria("n1", 500, ts=viejo))
    desde = iso(ahora_utc() - timedelta(days=1))
    assert all(l["seq"] != 500 for l in cliente.get("/api/lecturas", params={"desde": desde}).json())


def test_estado_muestra_nodos_actuador_y_lider():
    procesar_mensaje(main.db, topico("nodo", "n1", "telemetria"), _telemetria("n1", 600))
    procesar_mensaje(main.db, topico("nodo", "n2", "estado"), b"offline")
    procesar_mensaje(main.db, topico("actuador", "led_alerta", "estado"), b'{"estado": "modo_seguro"}')
    procesar_mensaje(main.db, topico("cluster", "lider"), b'{"lider": "raspberry", "prioridad": 1}')
    r = cliente.get("/api/estado")
    assert r.status_code == 200
    e = r.json()
    assert e["nodos"]["n1"]["en_linea"] is True
    assert e["nodos"]["n2"]["en_linea"] is False
    assert e["lider"]["lider"] == "raspberry" and e["lider"]["vivo"] is True
    assert e["actuador"]["estado"] == "modo_seguro"
    assert e["degradado"] is True
    assert any("n2" in a for a in e["avisos"]) and any("modo seguro" in a for a in e["avisos"])
    assert e["prediccion"]["modo"] == "persistencia"


def test_latido_retenido_no_cuenta_como_vivo():
    procesar_mensaje(main.db, topico("cluster", "lider"), b'{"lider": "pc", "prioridad": 2}', retenido=True)
    assert cliente.get("/api/estado").json()["lider"]["vivo"] is False


def test_decisiones_del_agente():
    dec = {"id": "eqXX-20261201T1016", "accion": "encender", "motivo": "cruza el umbral", "modo": "reglas"}
    assert procesar_mensaje(main.db, topico("agente", "decision"), json.dumps(dec).encode()) == "decision"
    r = cliente.get("/api/decisiones")
    assert r.status_code == 200
    assert r.json()[0]["id"] == dec["id"]


def test_orden_manual_sin_token_rechazada():
    r = cliente.post("/api/actuador/led_alerta", json={"accion": "encender"})
    assert r.status_code == 401


def test_orden_manual_accion_no_permitida():
    r = cliente.post("/api/actuador/led_alerta", json={"accion": "explotar", "duracion_s": 10}, headers=AUTH)
    assert r.status_code == 422


def test_orden_manual_duracion_fuera_de_politica():
    r = cliente.post("/api/actuador/led_alerta", json={"accion": "encender", "duracion_s": 99999}, headers=AUTH)
    assert r.status_code == 422


def test_orden_manual_actuador_desconocido():
    r = cliente.post("/api/actuador/ventilador", json={"accion": "encender", "duracion_s": 10}, headers=AUTH)
    assert r.status_code == 404


def test_orden_manual_sin_broker_queda_registrada(monkeypatch):
    monkeypatch.setattr(main.mqtt, "publicar", lambda *a, **k: False)
    r = cliente.post("/api/actuador/led_alerta", json={"accion": "encender", "duracion_s": 30}, headers=AUTH)
    assert r.status_code == 503
    assert cliente.get("/api/ordenes").json()[0]["publicada"] is False


def test_orden_manual_publicada(monkeypatch):
    enviadas = []
    monkeypatch.setattr(main.mqtt, "publicar", lambda t, p, **k: enviadas.append((t, p)) or True)
    r = cliente.post("/api/actuador/led_alerta", json={"accion": "encender", "duracion_s": 30}, headers=AUTH)
    assert r.status_code == 200
    topic, orden = enviadas[0]
    assert topic == topico("actuador", "led_alerta", "cmd")
    assert orden["origen"] == "manual" and orden["id"] and orden["expira"]
    assert cliente.get("/api/estado").json()["orden_manual_vigente"]["orden"]["id"] == orden["id"]


def test_dashboard_se_sirve():
    r = cliente.get("/")
    assert r.status_code == 200
    assert "<html" in r.text.lower()
