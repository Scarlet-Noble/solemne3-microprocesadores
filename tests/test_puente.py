"""Pruebas del puente: telemetría, cola, elección de líder y validación de órdenes del agente."""
import json
from datetime import timedelta

from comun.config import ahora_utc, cargar_politicas, iso
from comun.validacion import orden_a_serie, validar_orden
from puente.almacen import Almacen
from puente.puente import SerieSimulada, con_hora, es_lider, evaluar_decision

POL = cargar_politicas()


def _decision(id_="eq01-20261201T1016", accion="encender", dur=60, expira_s=300):
    ahora = ahora_utc()
    return {"id": id_, "actuador": "led_alerta", "accion": accion, "duracion_s": dur, "origen": "agente",
            "motivo": "prueba", "creada": iso(ahora), "expira": iso(ahora + timedelta(seconds=expira_s))}


def test_con_hora_agrega_ts():
    msg = con_hora('{"nodo":"n1","seq":3,"lecturas":{"temp_c":40}}')
    assert msg["ts"].endswith("Z") and msg["seq"] == 3


def test_con_hora_rechaza_basura():
    assert con_hora("hola") is None
    assert con_hora('{"seq": 1}') is None


def test_cola_mantiene_orden_y_persiste(tmp_path):
    a = Almacen(tmp_path / "c.db")
    for i in range(5):
        a.encolar("t", json.dumps({"seq": i}))
    primero = a.siguientes(1)[0]
    a.borrar(primero[0])
    b = Almacen(tmp_path / "c.db")  # "reinicio" del puente: la cola sigue en disco
    assert [json.loads(p[2])["seq"] for p in b.siguientes()] == [1, 2, 3, 4]


def test_lider_por_prioridad():
    # El PC (prioridad 2) es respaldo mientras la Raspberry (1) late.
    lat = {"raspberry": (1, 100.0)}
    assert es_lider(2, lat, 105.0, 15, True, "pc") is False
    # 15 s sin latido: el PC asume.
    assert es_lider(2, lat, 116.0, 15, True, "pc") is True
    # La Raspberry siempre es líder si está conectada.
    assert es_lider(1, {"pc": (2, 100.0)}, 101.0, 15, True, "raspberry") is True
    # Sin conexión al broker nadie es líder.
    assert es_lider(1, {}, 0, 15, False, "raspberry") is False


def test_decision_valida_se_acepta(tmp_path):
    orden, reg = evaluar_decision(_decision(), POL, Almacen(tmp_path / "a.db"), ahora_utc(), None)
    assert orden and orden["origen"] == "agente" and reg["estado"] == "aceptada"


def test_decision_fuera_de_politica_se_rechaza(tmp_path):
    orden, reg = evaluar_decision(_decision(dur=3000), POL, Almacen(tmp_path / "a.db"), ahora_utc(), None)
    assert orden is None and reg["estado"] == "rechazada" and "duracion" in reg["motivo_rechazo"]


def test_decision_vencida_se_rechaza(tmp_path):
    orden, reg = evaluar_decision(_decision(expira_s=-5), POL, Almacen(tmp_path / "a.db"), ahora_utc(), None)
    assert orden is None and "vencida" in reg["motivo_rechazo"]


def test_limites_de_acciones(tmp_path):
    a = Almacen(tmp_path / "a.db")
    ahora = ahora_utc()
    a.registrar_accion("x1", ahora - timedelta(minutes=2))  # ficha: mín. 5 min entre acciones
    orden, reg = evaluar_decision(_decision("eq01-2"), POL, a, ahora, None)
    assert orden is None and "tiempo mínimo" in reg["motivo_rechazo"]
    a2 = Almacen(tmp_path / "b.db")
    for i, minutos in enumerate((50, 38, 26, 14)):  # ficha: 4 acciones por hora
        a2.registrar_accion(f"x{i}", ahora - timedelta(minutes=minutos))
    orden, reg = evaluar_decision(_decision("eq01-3"), POL, a2, ahora, None)
    assert orden is None and "por hora" in reg["motivo_rechazo"]


def test_apagar_siempre_permitido(tmp_path):
    a = Almacen(tmp_path / "a.db")
    a.registrar_accion("x1", ahora_utc() - timedelta(minutes=1))
    orden, _ = evaluar_decision(_decision(accion="apagar", dur=0), POL, a, ahora_utc(), None)
    assert orden is not None


def test_orden_manual_manda_sobre_el_agente(tmp_path):
    ahora = ahora_utc()
    orden, reg = evaluar_decision(_decision(), POL, Almacen(tmp_path / "a.db"), ahora, ahora - timedelta(minutes=3))
    assert orden is None and "manual" in reg["motivo_rechazo"]


def test_decision_sin_accion(tmp_path):
    orden, reg = evaluar_decision(_decision(accion="ninguna"), POL, Almacen(tmp_path / "a.db"), ahora_utc(), None)
    assert orden is None and reg["estado"] == "sin_accion"


def test_orden_repetida_y_formato_serie():
    d = _decision()
    assert validar_orden(d, POL, ahora_utc(), {d["id"]}) == (False, f"id repetido: {d['id']}")
    linea = orden_a_serie(d, ahora_utc())
    assert linea.startswith(f"ORDEN,{d['id']},encender,60,") and 295 <= int(linea.split(",")[-1]) <= 300


def test_serie_simulada_responde_a_ordenes():
    s = SerieSimulada("n2")
    tel = json.loads(s.readline())
    assert tel["nodo"] == "n2" and tel["seq"] == 1
    s.write(b"ORDEN,x1,encender,30,100\n")
    assert json.loads(s.readline()) == {"nodo": "n2", "actuador": "encendido"}
