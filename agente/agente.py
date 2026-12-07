"""Agente del proyecto (reglas, sin LLM obligatorio). Rol: Datos y agente.

Se define y recuerda en Google Drive (carpeta Agente_eq01/: agente.md,
politicas.json, memoria.jsonl, informes/). Corre en GitHub Actions
(workflow_dispatch) o en el PC. Ciclo:
  1. Observar: datos recientes (Hugging Face, el backend local o CSV) +
     predicción de model.json + su memoria.
  2. Proyectar la tendencia de la variable crítica (pendiente de los últimos 30 min).
  3. Decidir con reglas (proyecto.json -> decision): ¿cruza el umbral antes de anticipacion_min?
  4. Respetar los guardarraíles de politicas.json (acciones permitidas,
     acciones/hora, minutos entre acciones, alertas/hora).
  5. Actuar: escribir decision.json en su carpeta de Drive (vía el Apps Script
     con clave, DRIVE_ENDPOINT_URL / DRIVE_ENDPOINT_KEY). El puente del líder la
     descarga, la valida y publica la orden.
  6. Avisar (Telegram, opcional), dejar un informe con id determinista
     (equipo + hora del último dato) y anotar en memoria.jsonl si la decisión
     anterior acertó.
  Sin internet / sin Drive: guarda en caché local y sincroniza en la próxima corrida (caos 4).
  LLM opcional (Gemini) solo para redactar el informe; si la clave falla,
  sigue en modo reglas (caos 7). Nunca cambia firmware ni umbrales: solo los propone.

Uso:
  python agente/agente.py                              # origen automático (backend si BACKEND_URL, si no HF)
  python agente/agente.py --origen backend --backend http://localhost:8000
  python agente/agente.py --origen hf --sin-llm
  python agente/agente.py --origen csv --csv datos/2026-12-01.csv --sin-drive
"""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path[0] = str(Path(__file__).resolve().parent.parent)

import argparse
import json
import logging
import os
from datetime import datetime, timedelta, timezone

from comun.config import PROYECTO, RAIZ, cargar_env, cargar_politicas, equipo, iso, parse_iso
from comun.modelo import cargar_modelo, predecir, remuestrear, ventana_reciente
from comun.validacion import accion_segura

log = logging.getLogger("agente")
CACHE = Path(os.environ.get("AGENTE_CACHE_DIR") or RAIZ / "agente" / "cache")
VARIABLE = PROYECTO["variable_critica"]
ACTUADOR = PROYECTO["actuador"]["nombre"]
TIMEOUT = 20


# ---------------------------------------------------------------------------
# Drive (Apps Script con clave). Si falla, todo queda en caché local.
# ---------------------------------------------------------------------------
class Drive:
    def __init__(self, url: str | None, clave: str | None, activo: bool = True):
        self.url, self.clave = url, clave
        self.activo = bool(activo and url and clave)
        self.pendientes = CACHE / "pendientes.jsonl"

    def leer(self, archivo: str) -> str | None:
        if not self.activo:
            return None
        import requests

        r = requests.get(self.url, params={"clave": self.clave, "archivo": archivo}, timeout=TIMEOUT)
        r.raise_for_status()
        resp = r.json()
        if not resp.get("ok"):
            if resp.get("error") == "no existe":
                return None
            raise RuntimeError(resp.get("error"))
        return resp.get("contenido")

    def _enviar(self, op: dict) -> None:
        import requests

        r = requests.post(self.url, data=json.dumps({"clave": self.clave, **op}),
                          headers={"Content-Type": "text/plain"}, timeout=TIMEOUT)
        r.raise_for_status()
        resp = r.json()
        if not resp.get("ok"):
            raise RuntimeError(resp.get("error"))

    def escribir(self, archivo: str, contenido: str, modo: str = "reemplazar", id_linea: str | None = None) -> bool:
        """Escribe en Drive; si no se puede, lo deja en caché para la próxima corrida."""
        op = {"accion": modo, "archivo": archivo, "contenido": contenido, "id": id_linea}
        if self.activo:
            try:
                self._enviar(op)
                return True
            except Exception as e:
                log.warning("Drive no disponible (%s): queda en caché local", e)
        CACHE.mkdir(parents=True, exist_ok=True)
        with self.pendientes.open("a", encoding="utf-8") as f:
            f.write(json.dumps(op, ensure_ascii=False) + "\n")
        return False

    def sincronizar_cache(self) -> int:
        """Reenvía lo que quedó en caché en corridas anteriores (en orden)."""
        if not self.activo or not self.pendientes.exists():
            return 0
        ops = [json.loads(l) for l in self.pendientes.read_text(encoding="utf-8").splitlines() if l.strip()]
        enviados = 0
        for op in ops:
            try:
                self._enviar(op)
                enviados += 1
            except Exception as e:
                log.warning("caché: Drive sigue sin responder (%s)", e)
                break
        resto = ops[enviados:]
        if resto:
            self.pendientes.write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in resto), encoding="utf-8")
        else:
            self.pendientes.unlink()
        return enviados


# ---------------------------------------------------------------------------
# Observar
# ---------------------------------------------------------------------------
def datos_backend(url: str, horas: float = 3) -> list[tuple[float, float, str]]:
    import requests

    desde = iso(datetime.now(timezone.utc) - timedelta(hours=horas))
    r = requests.get(f"{url.rstrip('/')}/api/lecturas", params={"desde": desde, "limite": 10000}, timeout=TIMEOUT)
    r.raise_for_status()
    return [(parse_iso(l["ts"]).timestamp(), l["lecturas"][VARIABLE], l["nodo"]) for l in r.json() if VARIABLE in l["lecturas"]]


def datos_csv(rutas: list[Path]) -> list[tuple[float, float, str]]:
    import csv

    puntos, vistos = [], set()
    for ruta in rutas:
        with open(ruta, newline="", encoding="utf-8") as f:
            for fila in csv.DictReader(f):
                try:
                    p = (parse_iso(fila["ts"]).timestamp(), float(fila[VARIABLE]), fila["nodo"])
                except (KeyError, ValueError):
                    continue
                if (p[0], p[2]) not in vistos:  # las dos máquinas exportan las mismas lecturas
                    vistos.add((p[0], p[2]))
                    puntos.append(p)
    return puntos


def datos_hf() -> list[tuple[float, float, str]]:
    from huggingface_hub import snapshot_download

    repo = os.environ.get("HF_DATASET_REPO")
    if not repo:
        raise RuntimeError("falta HF_DATASET_REPO")
    hoy = datetime.now(timezone.utc).date()
    patrones = [f"data/{equipo()}/{(hoy - timedelta(days=d)).isoformat()}*.csv" for d in (0, 1)]
    carpeta = snapshot_download(repo_id=repo, repo_type="dataset", token=os.environ.get("HF_TOKEN") or None,
                                allow_patterns=patrones)
    return datos_csv(sorted(Path(carpeta).glob(f"data/{equipo()}/*.csv")))


def leer_memoria(texto: str | None) -> list[dict]:
    if not texto:
        return []
    salida = []
    for linea in texto.splitlines():
        try:
            salida.append(json.loads(linea))
        except ValueError:
            continue
    return salida


# ---------------------------------------------------------------------------
# Proyectar y decidir (funciones puras, probadas en tests/test_agente.py)
# ---------------------------------------------------------------------------
def pendiente_por_min(serie: list[tuple[int, float]], minutos: int = 30) -> float | None:
    """Pendiente (unidades por minuto) por mínimos cuadrados de los últimos `minutos`."""
    if len(serie) < 3:
        return None
    t_fin = serie[-1][0]
    pts = [(t, v) for t, v in serie if t >= t_fin - minutos * 60]
    if len(pts) < 3:
        return None
    mt = sum(t for t, _ in pts) / len(pts)
    mv = sum(v for _, v in pts) / len(pts)
    den = sum((t - mt) ** 2 for t, _ in pts)
    return 0.0 if den == 0 else sum((t - mt) * (v - mv) for t, v in pts) / den * 60


def cruza(valor: float, umbral: float, sentido: str) -> bool:
    return valor <= umbral if sentido == "bajo" else valor >= umbral


def proyectar(actual: float, pendiente: float | None, prediccion: float | None, cfg: dict) -> dict:
    """¿La variable cruza el umbral antes de anticipacion_min? Devuelve el detalle."""
    umbral, sentido, antic = float(cfg["umbral"]), cfg.get("sentido", "bajo"), float(cfg["anticipacion_min"])
    minutos = None
    if cruza(actual, umbral, sentido):
        minutos = 0.0
    elif pendiente:
        hacia = (umbral - actual) / pendiente
        if hacia > 0:
            minutos = round(hacia, 1)
    por_modelo = prediccion is not None and cruza(prediccion, umbral, sentido)
    riesgo = (minutos is not None and minutos <= antic) or por_modelo
    return {"minutos_para_cruzar": minutos, "cruza_por_modelo": por_modelo, "riesgo": riesgo,
            "umbral": umbral, "sentido": sentido, "anticipacion_min": antic, "pendiente": pendiente}


def decidir(proy: dict, actual: float, memoria: list[dict], politicas: dict, ahora: datetime) -> dict:
    """Reglas + guardarraíles. Devuelve {accion, duracion_s, motivo, bloqueo}."""
    correctiva = PROYECTO["actuador"].get("accion_correctiva", PROYECTO["actuador"]["acciones"][0])
    segura = accion_segura(politicas)
    dur = int(min(politicas.get("duracion_max_s", 60), PROYECTO["actuador"]["duracion_max_s"]))
    ultima = next((m for m in reversed(memoria) if m.get("accion") not in (None, "ninguna")), None)
    sentido_txt = "bajo" if proy["sentido"] == "bajo" else "sobre"

    if proy["riesgo"]:
        if proy["minutos_para_cruzar"] == 0:
            motivo = f"{VARIABLE} = {actual:.1f}, ya {sentido_txt} el umbral {proy['umbral']}"
        elif proy["minutos_para_cruzar"] is not None:
            motivo = f"la tendencia cruza el umbral {proy['umbral']} en {proy['minutos_para_cruzar']} min (< {proy['anticipacion_min']:.0f})"
        else:
            motivo = f"el modelo predice cruzar el umbral {proy['umbral']} en {PROYECTO['horizonte_min']} min"
        accion = correctiva
    else:
        # "Volvió a lo normal": lejos del umbral Y la tendencia ya se alejó de él (la acción hizo efecto).
        margen = abs(proy["umbral"]) * 0.1 + 1
        pend = proy.get("pendiente") or 0.0
        if proy["sentido"] == "bajo":
            normal = actual > proy["umbral"] + margen and pend > 0
        else:
            normal = actual < proy["umbral"] - margen and pend < 0
        if ultima and ultima.get("accion") == correctiva and normal:
            return {"accion": segura, "duracion_s": 0, "motivo": f"{VARIABLE} volvió a lo normal ({actual:.1f})", "bloqueo": None}
        return {"accion": "ninguna", "duracion_s": 0, "motivo": f"sin riesgo: {VARIABLE} = {actual:.1f}", "bloqueo": None}

    # Guardarraíles (el puente del líder los vuelve a verificar)
    permitidas = politicas.get("acciones_permitidas", {}).get(ACTUADOR, [])
    hechas = [parse_iso(m["ts"]) for m in memoria if m.get("accion") == correctiva and m.get("ts")]
    ult_hora = [t for t in hechas if ahora - t < timedelta(hours=1)]
    bloqueo = None
    if accion not in permitidas:
        bloqueo = f"acción {accion!r} no permitida por politicas.json"
    elif len(ult_hora) >= int(politicas.get("acciones_por_hora", 2)):
        bloqueo = f"límite de {politicas.get('acciones_por_hora')} acciones por hora"
    elif hechas and ahora - max(hechas) < timedelta(minutes=int(politicas.get("min_entre_acciones_min", 15))):
        bloqueo = f"faltan minutos para cumplir {politicas.get('min_entre_acciones_min')} min entre acciones"
    if bloqueo:
        return {"accion": "ninguna", "duracion_s": 0, "motivo": f"{motivo}; acción bloqueada: {bloqueo}", "bloqueo": bloqueo}
    return {"accion": accion, "duracion_s": dur, "motivo": motivo, "bloqueo": None}


def evaluar_anterior(memoria: list[dict], serie: list[tuple[int, float]], paso_s: int) -> dict | None:
    """Compara lo que predijo la corrida anterior con lo que pasó de verdad."""
    previa = next((m for m in reversed(memoria) if m.get("objetivo_ts") and m.get("prediccion") is not None), None)
    if not previa or not serie:
        return None
    objetivo = parse_iso(previa["objetivo_ts"]).timestamp()
    cercanos = [(abs(t - objetivo), v) for t, v in serie if abs(t - objetivo) <= paso_s]
    if not cercanos:
        return {"corrida": previa.get("id"), "estado": "aún sin dato real"}
    real = min(cercanos)[1]
    err_m = abs(previa["prediccion"] - real)
    err_p = abs(previa["valor_actual"] - real)
    return {"corrida": previa.get("id"), "predijo": previa["prediccion"], "persistencia": previa["valor_actual"],
            "real": round(real, 2), "error_modelo": round(err_m, 2), "error_persistencia": round(err_p, 2),
            "acerto": "modelo" if err_m <= err_p else "persistencia"}


# ---------------------------------------------------------------------------
# Avisar e informar
# ---------------------------------------------------------------------------
def redactar_llm(contexto: dict) -> str | None:
    """Párrafo del informe redactado por Gemini. Cualquier falla → None (modo reglas)."""
    clave = os.environ.get("GEMINI_API_KEY")
    if not clave:
        return None
    import requests

    modelo = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    prompt = ("Eres el agente de una estación IoT. Redacta en español, en 3 frases, un resumen para el informe. "
              "No inventes datos ni propongas acciones distintas a la decidida. Datos:\n" + json.dumps(contexto, ensure_ascii=False))
    try:
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
                          headers={"x-goog-api-key": clave}, timeout=TIMEOUT,
                          json={"contents": [{"parts": [{"text": prompt}]}]})
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        log.warning("LLM no disponible (%s): modo reglas", type(e).__name__)
        return None


def alertar(texto: str) -> bool:
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    import requests

    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": texto}, timeout=TIMEOUT)
        return r.ok
    except Exception as e:
        log.warning("alerta no enviada: %s", type(e).__name__)
        return False


def informe_md(c: dict) -> str:
    p = c["proyeccion"]
    ev = c.get("evaluacion_anterior") or {}
    lineas = [
        f"# Informe {c['id']}",
        "",
        f"- **Equipo:** {equipo()} · **Proyecto:** {PROYECTO['proyecto']}",
        f"- **Corrida:** {c['corrida_ts']} · **Último dato:** {c['ts']} · **Modo:** {c['modo']}",
        f"- **Origen de datos:** {c['origen']} ({c['n_lecturas']} lecturas)",
        "",
        "## Observar y proyectar",
        f"- {VARIABLE} actual: **{c['valor_actual']}** (umbral {p['umbral']}, sentido «{p['sentido']}»)",
        f"- Tendencia 30 min: {c['pendiente_por_min']} por min · cruza en: {p['minutos_para_cruzar']} min",
        f"- Predicción a {PROYECTO['horizonte_min']} min: **{c['prediccion']}** ({c['modo_prediccion']}"
        + (f", modelo {c['modelo_version']}" if c.get("modelo_version") else "") + ")",
        "",
        "## Decisión",
        f"- Acción: **{c['accion']}**" + (f" por {c['duracion_s']} s" if c["duracion_s"] else ""),
        f"- Motivo: {c['motivo']}",
        f"- Alerta: {'enviada' if c['alerta'] else 'no'}",
    ]
    if c.get("propuesta"):
        lineas.append(f"- Propuesta (no se aplica sola): {c['propuesta']}")
    lineas += ["", "## Memoria: ¿acertó la corrida anterior?"]
    if ev.get("real") is not None:
        lineas.append(f"- Corrida {ev['corrida']}: predijo {ev['predijo']}, persistencia {ev['persistencia']}, "
                      f"real {ev['real']} → acertó **{ev['acerto']}** (error {ev['error_modelo']} vs {ev['error_persistencia']})")
    else:
        lineas.append(f"- {ev.get('estado', 'sin corrida anterior evaluable')}")
    if c.get("resumen_llm"):
        lineas += ["", "## Resumen (LLM)", c["resumen_llm"]]
    return "\n".join(lineas) + "\n"


# ---------------------------------------------------------------------------
# Ciclo
# ---------------------------------------------------------------------------
def correr(args) -> dict:
    ahora = datetime.now(timezone.utc)
    drive = Drive(os.environ.get("DRIVE_ENDPOINT_URL"), os.environ.get("DRIVE_ENDPOINT_KEY"), activo=not args.sin_drive)
    if drive.activo:
        try:
            n = drive.sincronizar_cache()
            if n:
                print(f"[recordar]  caché: {n} escrituras pendientes sincronizadas con Drive")
        except Exception as e:
            log.warning("no se pudo sincronizar la caché: %s", e)

    # Políticas y memoria: Drive manda; si no responde, copia local / caché.
    politicas = cargar_politicas()
    memoria_txt = None
    try:
        p = drive.leer("politicas.json")
        if p:
            politicas = json.loads(p)
        memoria_txt = drive.leer("memoria.jsonl")
    except Exception as e:
        log.warning("Drive no disponible para leer (%s): políticas locales y memoria en caché", e)
    memoria_local = CACHE / "memoria.jsonl"
    if memoria_txt is None and memoria_local.exists():
        memoria_txt = memoria_local.read_text(encoding="utf-8")
    memoria = leer_memoria(memoria_txt)

    # 1. Observar
    origen = args.origen
    if origen == "auto":
        origen = "backend" if (args.backend or os.environ.get("BACKEND_URL")) else "hf"
    if origen == "backend":
        puntos = datos_backend(args.backend or os.environ.get("BACKEND_URL", "http://localhost:8000"))
    elif origen == "csv":
        puntos = datos_csv(args.csv or [])
    else:
        puntos = datos_hf()
    modelo = cargar_modelo(args.modelo, VARIABLE) or cargar_modelo(RAIZ / "datos" / "model.json", VARIABLE)
    paso = modelo["paso_s"] if modelo else int(PROYECTO.get("modelo", {}).get("paso_s", 60))
    print(f"[percibir]  {len(puntos)} lecturas de {origen} · modelo {modelo['version'] if modelo else 'ninguno (persistencia)'}"
          f" · memoria {len(memoria)} corridas")
    if not puntos:
        raise SystemExit("[percibir]  sin datos: no se decide nada (revisar el dataset / backend)")

    serie = remuestrear([(t, v) for t, v, _ in puntos], paso)
    ultimo_ts = datetime.fromtimestamp(max(t for t, _, _ in puntos), timezone.utc)
    recientes = [v for t, v, _ in puntos if t >= ultimo_ts.timestamp() - 2 * paso]
    actual = round(sum(recientes) / len(recientes), 2)

    # 2. Proyectar
    pend = pendiente_por_min(serie)
    pred, modo_pred = None, "persistencia"
    if modelo:
        ventana = ventana_reciente(serie, modelo["lags"], paso)
        if ventana:
            pred, modo_pred = predecir(modelo, ventana), "modelo"
    if pred is None:
        pred = actual
    pred = round(pred, 2)
    proy = proyectar(actual, pend, pred if modo_pred == "modelo" else None, PROYECTO["decision"])
    print(f"[predecir]  {VARIABLE} {actual} · a {PROYECTO['horizonte_min']} min: {pred} ({modo_pred}) · "
          f"tendencia {None if pend is None else round(pend, 3)}/min · cruza en {proy['minutos_para_cruzar']} min")

    # 3-4. Decidir con guardarraíles
    dec = decidir(proy, actual, memoria, politicas, ahora)
    id_ = f"{equipo()}-{ultimo_ts.strftime('%Y%m%dT%H%M')}"  # determinista: mismos datos → mismo id
    repetida = any(m.get("id") == id_ for m in memoria)
    alertas_hora = [m for m in memoria if m.get("alerta") and m.get("ts") and ahora - parse_iso(m["ts"]) < timedelta(hours=1)]
    quiere_alerta = proy["riesgo"]
    puede_alertar = len(alertas_hora) < int(politicas.get("alertas_por_hora", 4))
    propuesta = None
    if dec["bloqueo"] and "por hora" in dec["bloqueo"]:
        propuesta = (f"el umbral {proy['umbral']} se alcanza seguido: revisar el umbral o la duración "
                     f"(el agente no los cambia, solo lo propone)")
    print(f"[decidir]   {dec['accion']}" + (f" {dec['duracion_s']} s" if dec["duracion_s"] else "") + f" · {dec['motivo']}")

    contexto = {
        "id": id_, "ts": iso(ultimo_ts), "corrida_ts": iso(ahora), "origen": origen, "n_lecturas": len(puntos),
        "valor_actual": actual, "prediccion": pred, "modo_prediccion": modo_pred,
        "modelo_version": modelo["version"] if modelo else None,
        "pendiente_por_min": None if pend is None else round(pend, 4), "proyeccion": proy,
        "accion": dec["accion"], "duracion_s": dec["duracion_s"], "motivo": dec["motivo"], "propuesta": propuesta,
        "evaluacion_anterior": evaluar_anterior(memoria, serie, paso),
    }
    resumen = None if args.sin_llm else redactar_llm({k: contexto[k] for k in ("valor_actual", "prediccion", "accion", "motivo", "proyeccion")})
    contexto["modo"] = "llm" if resumen else "reglas"
    contexto["resumen_llm"] = resumen

    # 5. Actuar
    alerta = False
    if quiere_alerta and puede_alertar and not repetida:
        alerta = alertar(f"[{equipo()}] {dec['motivo']} → {dec['accion']}")
    contexto["alerta"] = alerta
    decision = {
        "id": id_, "actuador": ACTUADOR, "accion": dec["accion"], "duracion_s": dec["duracion_s"],
        "origen": "agente", "motivo": dec["motivo"], "modo": contexto["modo"], "valor_actual": actual,
        "prediccion": pred, "creada": iso(ahora),
        "expira": iso(ahora + timedelta(seconds=int(politicas.get("vencimiento_orden_s", 300)))),
    }
    if repetida:  # no se publica otra orden ni se reescribe el informe de la corrida original
        print(f"[actuar]    corrida repetida ({id_}): mismo id, no se publica otra orden ni se duplica nada")
    else:
        drive.escribir("decision.json", json.dumps(decision, ensure_ascii=False, indent=2))
        drive.escribir(f"informes/{id_}.md", informe_md(contexto))
        print(f"[actuar]    decision.json e informe {id_} → {'Drive' if drive.activo else 'caché local'}"
              + (" · alerta enviada" if alerta else ""))

    # 6. Recordar
    if not repetida:
        linea = {"id": id_, "ts": iso(ahora), "ultimo_dato": iso(ultimo_ts), "modo": contexto["modo"],
                 "valor_actual": actual, "prediccion": pred, "modo_prediccion": modo_pred,
                 "objetivo_ts": iso(ultimo_ts + timedelta(minutes=PROYECTO["horizonte_min"])),
                 "accion": dec["accion"], "motivo": dec["motivo"], "alerta": alerta,
                 "evaluacion_anterior": contexto["evaluacion_anterior"]}
        texto = json.dumps(linea, ensure_ascii=False)
        drive.escribir("memoria.jsonl", texto + "\n", modo="agregar", id_linea=id_)
        CACHE.mkdir(parents=True, exist_ok=True)
        with memoria_local.open("a", encoding="utf-8") as f:
            f.write(texto + "\n")
    ev = contexto["evaluacion_anterior"]
    print(f"[recordar]  memoria.jsonl actualizada · anterior: "
          + (f"acertó {ev['acerto']} (real {ev['real']})" if ev and ev.get("real") is not None else "sin evaluación"))
    return {"decision": decision, "contexto": contexto, "repetida": repetida}


def main() -> None:
    cargar_env()
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "WARNING"), format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description="Un ciclo del agente: observa → proyecta → decide → actúa → recuerda")
    ap.add_argument("--origen", choices=["auto", "hf", "backend", "csv"], default="auto")
    ap.add_argument("--backend", help="URL del backend (origen backend)")
    ap.add_argument("--csv", nargs="*", type=Path, help="CSV locales (origen csv)")
    ap.add_argument("--modelo", type=Path, default=RAIZ / "modelo" / "model.json")
    ap.add_argument("--sin-llm", action="store_true", help="fuerza modo reglas")
    ap.add_argument("--sin-drive", action="store_true", help="no escribe en Drive (todo a caché local)")
    correr(ap.parse_args())


if __name__ == "__main__":
    main()
