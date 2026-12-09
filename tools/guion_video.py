#!/usr/bin/env python3
"""Guion automático para grabar el video de respaldo (≤ 5 min) desde el PC.

Pone un título en pantalla por escena y ejecuta los comandos en vivo, en el orden de docs/guion-demo.md.
Solo hay que dar ENTER una vez y grabar la pantalla (Cmd+Shift+5). Las acciones físicas (calentar el sensor,
desconectar el USB) se anuncian con una cuenta regresiva.

Antes de grabar:
  1. python tools/guion_video.py --ensayo        (muestra el plan y comprueba que todo responde; no cambia nada)
  2. Deja pasar ≥ 10 min desde cualquier prueba anterior: la orden manual manda 10 min sobre el agente y entre
     acciones del agente deben pasar 5 min (docs/ficha.md).
  3. Pon la Terminal a la izquierda y el navegador (se abre solo) a la derecha.

Uso:
  python tools/guion_video.py                    # todas las escenas
  python tools/guion_video.py --escenas 1,2,3    # solo algunas
  python tools/guion_video.py --con-caos3        # agrega el corte de Mosquitto (pide la clave sudo de la Raspberry)
  python tools/guion_video.py --seco             # imprime lo que haría, sin ejecutar nada
  python tools/guion_video.py --demo-corta       # solo el ciclo completo (escenas 3, 5 y 6), ≈ 1 min 40 s: la demo corta de la defensa

Variables opcionales: PI (por defecto kali.local), PI_SUDO (clave sudo de la Raspberry; si falta y se usa --con-caos3, se pregunta).
No guarda ni imprime claves; lee API_TOKEN y las credenciales MQTT del .env local.
"""
import argparse, getpass, json, os, shlex, subprocess, sys, time, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PI = os.environ.get("PI", "kali.local")
WEB_PC, WEB_PI = "http://localhost:8000", f"http://{PI}:8000"
NEG, ROJO, VERDE, GRIS, AZUL, FIN = "\033[1m", "\033[31m", "\033[32m", "\033[90m", "\033[36m", "\033[0m"
SECO = False
ENV: dict[str, str] = {}


def cargar_env():
    for linea in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            k, v = linea.split("=", 1)
            ENV[k.strip()] = v.split("  #")[0].strip()


def tarjeta(num, titulo, texto="", seg=3.0):
    print("\033[2J\033[H", end="")
    print(f"\n\n  {ROJO}{NEG}ESCENA {num}{FIN}")
    print(f"  {NEG}{titulo}{FIN}")
    if texto:
        print(f"  {GRIS}{texto}{FIN}")
    print()
    time.sleep(seg)


def cmd_visible(texto):
    print(f"{AZUL}$ {texto}{FIN}", flush=True)


def correr(texto, shell_cmd, timeout=60, filtro=None):
    """Muestra el comando y su salida. El comando mostrado oculta claves."""
    cmd_visible(texto)
    if SECO:
        return ""
    try:
        r = subprocess.run(shell_cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        salida = (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        salida = "(tiempo agotado)"
    if filtro:
        salida = filtro(salida)
    print(salida, flush=True)
    return salida


def ssh(remoto, **kw):
    return f"ssh -o BatchMode=yes -o ConnectTimeout=6 kali@{PI} {shlex.quote(remoto)}"


def api(url, metodo="GET", cuerpo=None, token=None):
    req = urllib.request.Request(url, method=metodo, data=json.dumps(cuerpo).encode() if cuerpo else None)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    return json.load(urllib.request.urlopen(req, timeout=8))


def estado(url=WEB_PC):
    try:
        return api(url + "/api/estado")
    except Exception:
        return None


def resumen_estado(url=WEB_PC):
    d = estado(url)
    if not d:
        return "dashboard sin respuesta"
    n = {k: ("en línea" if v["en_linea"] else "FUERA DE LÍNEA") for k, v in d["nodos"].items()}
    l = d["lider"]
    t = d["nodos"]["n1"].get("ultima", {}).get("lecturas", {}).get("temp_c")
    return (f"líder = {l['lider']} (latido hace {l['segundos_desde_latido']} s) · n1 {n['n1']} · n2 {n['n2']} · "
            f"temp_c = {t} °C · LED = {d['actuador']['estado']} · predicción a 10 min = {d['prediccion']['valor']} ({d['prediccion']['modo']})")


def cuenta(texto, segundos):
    """Cuenta regresiva grande para acciones físicas."""
    for s in range(segundos, 0, -1):
        print(f"\r  {ROJO}{NEG}>>> {texto}  {s:2d} s {FIN}   ", end="", flush=True)
        if not SECO:
            time.sleep(1)
    print()


def esperar_temp(minimo, tope_s):
    if SECO:
        return
    t0 = time.time()
    while time.time() - t0 < tope_s:
        d = estado(WEB_PI)
        t = d and d["nodos"]["n1"].get("ultima", {}).get("lecturas", {}).get("temp_c")
        print(f"\r  temp_c = {t} °C (umbral 30)   ", end="", flush=True)
        if t is not None and t >= minimo:
            break
        time.sleep(2)
    print()


AGENTE = ("cd ~/solemne3 && set -a && . ./.env && set +a && {pre} .venv/bin/python agente/agente.py "
          "--origen backend --backend http://localhost:8000 --modelo datos/model.json {flags} 2>&1 | cut -c1-200 | tail -9")


# ---------------------------------------------------------------- escenas
def e1():
    tarjeta(1, "Arquitectura", "Nano → puente → Mosquitto → backend · bridge Raspberry↔PC · salto LoRa · agente en Drive", 2)
    cmd_visible("open docs/diagrama-arquitectura.png")
    if not SECO:
        subprocess.run(["open", str(RAIZ / "docs/diagrama-arquitectura.png")])
    time.sleep(0 if SECO else 12)


def e2():
    tarjeta(2, "Medir", "El Nano 33 lee temperatura, humedad y presión; el puente agrega la hora y publica por MQTT")
    cmd_visible("curl -s '$PI/api/lecturas?nodo=n1&desde=<hace 10 s>'  # lecturas del Nano (JSON por USB serie)")
    if not SECO:
        desde = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 10))
        d = api(f"{WEB_PI}/api/lecturas?nodo=n1&desde={desde}&limite=3")
        d = d if isinstance(d, list) else d.get("lecturas", d)
        for x in d[-3:]:
            print(json.dumps(x, ensure_ascii=False))
    time.sleep(0 if SECO else 3)


def e3():
    tarjeta(3, "Transmitir, guardar y mostrar", "Dos máquinas, cada una con su backend y SQLite; líder = Raspberry; n2 llega por LoRa")
    if not SECO:
        subprocess.run(["open", WEB_PC]); subprocess.run(["open", WEB_PI])
    cmd_visible("curl -s localhost:8000/api/estado   # resumen del dashboard del PC")
    print(resumen_estado(WEB_PC)); time.sleep(0 if SECO else 3)
    cmd_visible("curl -s $PI:8000/api/salud    # dashboard de la Raspberry")
    if not SECO:
        print(api(WEB_PI + "/api/salud"))
    time.sleep(0 if SECO else 6)


def e4():
    tarjeta(4, "Predecir", "El modelo se entrena en GitHub Actions y solo se publica si le gana a la persistencia")
    def solo_mae(s):
        return "\n".join(l.split("Z ", 1)[-1] for l in s.splitlines() if any(k in l for k in ("MAE", "PUBLICADO", "ejemplos")) and "echo" not in l)[:700]
    correr("gh run view --log (último workflow «entrenamiento»)",
           "gh run list --repo Scarlet-Noble/solemne3-microprocesadores --workflow entrenamiento --limit 1 --json databaseId --jq '.[0].databaseId'"
           " | xargs -I{} gh run view {} --repo Scarlet-Noble/solemne3-microprocesadores --log 2>/dev/null | grep -E 'MAE|PUBLICADO|ejemplos'",
           timeout=40, filtro=solo_mae)
    time.sleep(0 if SECO else 5)


def e5():
    tarjeta(5, "Decidir y actuar", "El agente proyecta la tendencia de temp_c; si cruza 30 °C en < 30 min, enciende el LED y deja un informe")
    cuenta("CALIENTA EL SENSOR DEL NANO (mano o secador)", 5)
    esperar_temp(30.0, 75)
    correr("ssh kali@$PI 'python agente/agente.py …'   # una corrida del agente",
           ssh(AGENTE.format(pre="", flags="--sin-llm")), timeout=90)
    time.sleep(0 if SECO else 6)
    print(resumen_estado(WEB_PC)); time.sleep(0 if SECO else 5)
    cuenta("SUELTA EL SENSOR", 3)


def e6():
    tarjeta(6, "Orden manual", "Desde el dashboard o la API (exige token). La orden manual manda 10 min sobre el agente")
    tok = ENV.get("API_TOKEN", "")
    cmd_visible("curl -X POST $PI:8000/api/actuador/led_alerta -H 'Authorization: Bearer ***' -d '{\"accion\":\"encender\",\"duracion_s\":8}'")
    if not SECO:
        print(json.dumps(api(WEB_PI + "/api/actuador/led_alerta", "POST",
                             {"accion": "encender", "duracion_s": 8, "motivo": "demostración (video)"}, tok), ensure_ascii=False)[:300])
    time.sleep(0 if SECO else 10)


def e7():
    tarjeta(7, "Prueba 5 · ACL y orden vencida", "El broker rechaza una orden del usuario «nodo»; luego una orden vencida con el usuario correcto es descartada")
    corpo = ('set -a; . ~/solemne3/.env; set +a; T=micro/eq01/actuador/led_alerta/cmd; '
             'echo "# 1) usuario nodo (solo lee las órdenes):"; '
             'mosquitto_pub -V mqttv5 -q 1 -d -h localhost -u $MQTT_USER_NODO -P $MQTT_PASS_NODO -t $T '
             '-m \'{"id":"eq01-video-a","actuador":"led_alerta","accion":"encender","duracion_s":10,"origen":"agente","expira":"2099-01-01T00:00:00Z"}\' 2>&1 | grep -iE "puback|not auth"; '
             'echo "# 2) usuario backend, orden vencida:"; '
             'mosquitto_pub -V mqttv5 -q 1 -d -h localhost -u $MQTT_USER_BACKEND -P $MQTT_PASS_BACKEND -t $T '
             '-m \'{"id":"eq01-video-b","actuador":"led_alerta","accion":"encender","duracion_s":10,"origen":"agente","expira":"2026-01-01T00:00:00Z"}\' 2>&1 | grep -iE "puback"; '
             'sleep 2; journalctl -u micro-puente --since "-15s" --no-pager | grep -i "descartada" | cut -c40-200')
    correr("ssh kali@$PI  mosquitto_pub …", ssh(corpo), timeout=40)
    time.sleep(0 if SECO else 6)


def e8():
    tarjeta(8, "Prueba 7 · clave del LLM inválida", "Con una clave falsa de Gemini el agente cae a modo reglas y decide igual")
    correr("GEMINI_API_KEY=clave-invalida python agente/agente.py …",
           ssh(AGENTE.format(pre="GEMINI_API_KEY=clave-invalida-video", flags="")), timeout=90)
    time.sleep(0 if SECO else 6)


def e9():
    tarjeta(9, "Prueba 1 · desconectar el USB de un Arduino", "n1 debe quedar fuera de línea en menos de 30 s; el sistema se recupera solo al reconectar")
    cuenta("DESCONECTA EL USB DEL NANO (en la Raspberry)", 10)
    t0 = time.time()
    while not SECO and time.time() - t0 < 40:
        d = estado(WEB_PC)
        if d and not d["nodos"]["n1"]["en_linea"]:
            print(f"  {VERDE}{NEG}n1 fuera de línea en el dashboard (+{time.time()-t0:.0f} s tras el aviso){FIN}")
            break
        time.sleep(1)
    time.sleep(0 if SECO else 3)
    cuenta("VUELVE A CONECTAR EL USB", 8)
    t0 = time.time()
    while not SECO and time.time() - t0 < 40:
        d = estado(WEB_PC)
        if d and d["nodos"]["n1"]["en_linea"]:
            print(f"  {VERDE}{NEG}n1 en línea otra vez (+{time.time()-t0:.0f} s){FIN}")
            break
        time.sleep(1)
    time.sleep(0 if SECO else 3)


def e10():
    tarjeta(10, "Prueba 3 · detener Mosquitto 20 s", "El puente guarda en cola y reenvía al volver, sin saltos en seq", 2)
    clave = os.environ.get("PI_SUDO", "")
    correr("sudo systemctl stop mosquitto   # en la Raspberry", ssh(f'echo {shlex.quote(clave)} | sudo -S -p "" systemctl stop mosquitto; date +%T'))
    time.sleep(0 if SECO else 20)
    correr("journalctl -u micro-puente | grep cola", ssh('journalctl -u micro-puente --since "-20s" --no-pager | grep -o "cola=[0-9]*" | tail -1'))
    correr("sudo systemctl start mosquitto", ssh(f'echo {shlex.quote(clave)} | sudo -S -p "" systemctl start mosquitto; date +%T'))
    time.sleep(0 if SECO else 35)
    correr("revisar saltos en seq (API de la Raspberry)",
           f"curl -s -m 8 '{WEB_PI}/api/lecturas?nodo=n1&limite=40' | python3 -c \"import sys,json;d=json.load(sys.stdin);d=d if isinstance(d,list) else d.get('lecturas',d);"
           "s=sorted(x['seq'] for x in d);print(len(s),'lecturas, seq',s[0],'->',s[-1],'| saltos:',[(a,b) for a,b in zip(s,s[1:]) if b-a!=1] or 'ninguno')\"")
    time.sleep(0 if SECO else 3)


def e11():
    tarjeta(11, "Cierre", "Repositorio con tag v1.0 · carpeta Agente_eq01/ en Drive · informe en docs/ · 7 pruebas de caos con evidencia", 6)
    print(f"\n  {NEG}github.com/Scarlet-Noble/solemne3-microprocesadores{FIN}\n")
    time.sleep(0 if SECO else 5)


ESCENAS = {1: e1, 2: e2, 3: e3, 4: e4, 5: e5, 6: e6, 7: e7, 8: e8, 9: e9, 10: e10, 11: e11}
BASE = [1, 2, 3, 4, 5, 6, 7, 8, 9, 11]
DURACION = {1: 17, 2: 12, 3: 24, 4: 15, 5: 60, 6: 17, 7: 18, 8: 25, 9: 50, 10: 90, 11: 12}


def ensayo():
    print(f"{NEG}Comprobaciones previas{FIN}")
    ok = True
    for nombre, url in (("PC", WEB_PC), ("Raspberry", WEB_PI)):
        d = estado(url)
        marca = f"{VERDE}OK{FIN}" if d else f"{ROJO}FALLA{FIN}"
        print(f"  {marca}  dashboard {nombre}: " + (resumen_estado(url) if d else "sin respuesta")); ok &= bool(d)
    r = subprocess.run(ssh("true").split(), capture_output=True)
    print(f"  {VERDE + 'OK' if r.returncode == 0 else ROJO + 'FALLA'}{FIN}  ssh a la Raspberry"); ok &= r.returncode == 0
    for k in ("API_TOKEN", "MQTT_USER_NODO"):
        print(f"  {VERDE + 'OK' if ENV.get(k) is not None else ROJO + 'FALTA'}{FIN}  {k} en .env")
    plan = BASE
    print(f"\n{NEG}Plan{FIN} (escenas {plan}); duración estimada ≈ {sum(DURACION[i] for i in plan)} s + acciones tuyas")
    print("Recuerda: ≥ 10 min desde la última orden manual y ≥ 5 min desde la última acción del agente.")
    return ok


def main():
    global SECO
    ap = argparse.ArgumentParser()
    ap.add_argument("--escenas"); ap.add_argument("--con-caos3", action="store_true")
    ap.add_argument("--ensayo", action="store_true"); ap.add_argument("--seco", action="store_true")
    ap.add_argument("--demo-corta", action="store_true", help="solo el ciclo completo (escenas 3, 5 y 6), ≈ 1 min 40 s")
    a = ap.parse_args(); SECO = a.seco
    cargar_env()
    if a.ensayo:
        sys.exit(0 if ensayo() else 1)
    plan = [int(x) for x in a.escenas.split(",")] if a.escenas else ([3, 5, 6] if a.demo_corta else list(BASE))
    if a.con_caos3 and 10 not in plan:
        plan.insert(plan.index(11) if 11 in plan else len(plan), 10)
    if 10 in plan and not os.environ.get("PI_SUDO") and not SECO:
        os.environ["PI_SUDO"] = getpass.getpass("Clave sudo de la Raspberry (no se muestra ni se guarda): ")
    total = sum(DURACION[i] for i in plan)
    print(f"Escenas {plan} · ≈ {total // 60} min {total % 60} s más tus acciones físicas.")
    if not SECO:
        input("Empieza a grabar y pulsa ENTER aquí para comenzar… ")
    for i in plan:
        ESCENAS[i]()
    print(f"\n{VERDE}{NEG}Fin del guion. Detén la grabación.{FIN}")


if __name__ == "__main__":
    main()
