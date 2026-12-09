"""Pruebas del modelo (compuerta, JSON con hash) y de las reglas del agente."""
import json
from datetime import timedelta

from agente import agente
from comun.config import ahora_utc, cargar_politicas, iso
from comun.modelo import hash_modelo, predecir, validar_modelo
from modelo import entrenar

POL = cargar_politicas()
CFG = {"umbral": 30.0, "sentido": "bajo", "anticipacion_min": 30}


def test_error_persistencia():
    assert entrenar.error_persistencia([1, 2, 3, 4], 1) == 1.0


def test_entrenamiento_sintetico_pasa_la_compuerta(tmp_path):
    pares = entrenar.armar_pares(entrenar.sintetico(horas=6))
    params, mae_m, mae_p, n_ent, n_val = entrenar.entrenar(pares)
    assert n_ent > n_val > 0
    assert mae_m < mae_p
    modelo = entrenar.construir_modelo(params, mae_m, mae_p, n_ent, n_val)
    assert validar_modelo(modelo, entrenar.VARIABLE) == (True, "ok")
    assert predecir(modelo, [40.0] * modelo["lags"]) is not None


def test_modelo_alterado_se_rechaza():
    pares = entrenar.armar_pares(entrenar.sintetico(horas=3))
    modelo = entrenar.construir_modelo(*entrenar.entrenar(pares))
    modelo["coef"][0] += 1
    assert validar_modelo(modelo)[1] == "hash no coincide"
    modelo["coef"][0] = float("nan")
    modelo["sha256"] = hash_modelo(modelo)
    assert validar_modelo(modelo)[0] is False


def test_proyeccion_detecta_cruce():
    p = agente.proyectar(40.0, -0.5, None, CFG)  # baja 0.5/min → cruza 30 en 20 min
    assert p["riesgo"] and p["minutos_para_cruzar"] == 20.0
    assert not agente.proyectar(40.0, 0.1, None, CFG)["riesgo"]
    assert agente.proyectar(29.0, None, None, CFG)["minutos_para_cruzar"] == 0.0
    assert agente.proyectar(40.0, 0.0, 28.0, CFG)["cruza_por_modelo"]


def test_decidir_acciona_y_respeta_guardarrailes():
    ahora = ahora_utc()
    proy = agente.proyectar(29.0, -0.2, None, CFG)
    d = agente.decidir(proy, 29.0, [], POL, ahora)
    assert d["accion"] == "encender" and 0 < d["duracion_s"] <= POL["duracion_max_s"]
    memoria = [{"accion": "encender", "ts": iso(ahora - timedelta(minutes=2))}]  # ficha: mín. 5 min entre acciones
    d = agente.decidir(proy, 29.0, memoria, POL, ahora)
    assert d["accion"] == "ninguna" and d["bloqueo"]


def test_decidir_apaga_al_normalizar():
    ahora = ahora_utc()
    proy = agente.proyectar(60.0, 0.1, None, CFG)
    memoria = [{"accion": "encender", "ts": iso(ahora - timedelta(minutes=20))}]
    assert agente.decidir(proy, 60.0, memoria, POL, ahora)["accion"] == "apagar"
    assert agente.decidir(proy, 60.0, [], POL, ahora)["accion"] == "ninguna"
    # Lejos del umbral pero todavía bajando: la acción aún no hace efecto, no se apaga.
    bajando = agente.proyectar(49.0, -0.2, None, CFG)
    assert agente.decidir(bajando, 49.0, memoria, POL, ahora)["accion"] == "ninguna"


def test_evaluar_anterior():
    memoria = [{"id": "c1", "objetivo_ts": "2026-12-01T10:10:00Z", "prediccion": 35.0, "valor_actual": 40.0}]
    t = entrenar.parse_iso("2026-12-01T10:10:00Z").timestamp()
    ev = agente.evaluar_anterior(memoria, [(int(t), 34.0)], 60)
    assert ev["acerto"] == "modelo" and ev["error_modelo"] == 1.0


def test_ciclo_completo_sin_drive(tmp_path, monkeypatch):
    """Corrida de punta a punta con CSV local, sin LLM y sin Drive: todo queda en caché."""
    monkeypatch.setattr(agente, "CACHE", tmp_path / "cache")
    for var in ("DRIVE_ENDPOINT_URL", "GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    base = ahora_utc() - timedelta(minutes=40)
    csv = tmp_path / "d.csv"
    filas = ["ts,nodo,seq,temp_c,humedad_pct"]
    for i in range(240):  # baja de 45 a 33 en 40 min → cruza 30 pronto
        filas.append(f"{iso(base + timedelta(seconds=10 * i))},n1,{i},{45 - i * 0.05:.2f},22")
    csv.write_text("\n".join(filas) + "\n")

    class Args:
        origen, backend, csv_, modelo, sin_llm, sin_drive = "csv", None, None, tmp_path / "no.json", True, True
    args = Args()
    args.csv = [csv]
    r = agente.correr(args)
    assert r["decision"]["accion"] == "encender" and r["contexto"]["modo"] == "reglas"
    pendientes = (tmp_path / "cache" / "pendientes.jsonl").read_text().splitlines()
    assert {json.loads(l)["archivo"] for l in pendientes} >= {"decision.json", "memoria.jsonl"}
    # Segunda corrida con los mismos datos: mismo id, no se duplica.
    r2 = agente.correr(args)
    assert r2["repetida"] and r2["decision"]["id"] == r["decision"]["id"]


def test_csv_de_dos_maquinas_no_duplica_lecturas(tmp_path):
    from modelo import entrenar

    fila = "2026-12-07T17:00:00Z,n1,1,50.0,94.5,28.0\n"
    for m in ("raspberry", "pc"):
        (tmp_path / f"2026-12-07-{m}.csv").write_text("ts,nodo,seq,humedad_pct,presion_kpa,temp_c\n" + fila)
    series = entrenar.leer_csv(sorted(tmp_path.glob("*.csv")))
    assert len(series["n1"]) == 1
