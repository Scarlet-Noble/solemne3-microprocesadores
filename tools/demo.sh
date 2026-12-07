#!/usr/bin/env bash
# Demo completa SIN hardware: broker con usuarios y ACL, backend + dashboard,
# dos puentes simulados (Raspberry = n1 líder, PC = n2 con la bomba), un Drive
# falso y el agente corriendo cada minuto. Todo en un directorio temporal:
# no toca .env, datos/ ni las colas reales.
#
# Requisitos: mosquitto (brew install mosquitto · sudo apt install mosquitto) y
#   python3 -m venv .venv && .venv/bin/pip install -r puente/requirements.txt -r backend/requirements.txt
# Uso:  bash tools/demo.sh          → abrir http://localhost:8000   (Ctrl+C para terminar)
#
# Qué se ve: la humedad simulada baja ~1,5 %/min; el agente proyecta que cruza el
# umbral (30 %) y enciende la bomba, que la hace subir; los guardarraíles limitan
# a 2 acciones por hora y 15 min entre ellas. Tras ~10 min de datos la predicción
# pasa de "persistencia" a "modelo".
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
PY="$RAIZ/.venv/bin/python"; [ -x "$PY" ] || PY=python3
MOSQ="$(command -v mosquitto || true)"; [ -n "$MOSQ" ] || MOSQ="$(ls /opt/homebrew/sbin/mosquitto /usr/local/sbin/mosquitto /usr/sbin/mosquitto 2>/dev/null | head -1 || true)"
MOSQ_PASSWD="$(command -v mosquitto_passwd || ls /opt/homebrew/bin/mosquitto_passwd /usr/local/bin/mosquitto_passwd 2>/dev/null | head -1 || true)"
[ -n "$MOSQ" ] && [ -n "$MOSQ_PASSWD" ] || { echo "Falta mosquitto (brew install mosquitto · sudo apt install mosquitto)"; exit 1; }

PUERTO_MQTT="${PUERTO_MQTT:-18830}"
PUERTO_WEB="${PUERTO_WEB:-8000}"
AGENTE_CADA_S="${AGENTE_CADA_S:-60}"
T="${TMPDIR:-/tmp}"; DEMO="$(mktemp -d "${T%/}/micro-demo.XXXXXX")"
mkdir -p "$DEMO/broker" "$DEMO/drive" "$DEMO/logs" "$DEMO/estado"
PIDS=()

terminar() {
  echo; echo "Deteniendo demo…"
  for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null || true; done
  wait 2>/dev/null || true
  echo "Logs y datos quedaron en $DEMO"
}
trap terminar EXIT INT TERM

# 1. Broker con un usuario por rol (claves de demo) y la ACL real del repositorio
for u in nodo backend agente lider bridge; do
  "$MOSQ_PASSWD" -b $([ -f "$DEMO/broker/passwd" ] || echo -c) "$DEMO/broker/passwd" "$u" "demo-$u" 2>/dev/null
done
chmod 600 "$DEMO/broker/passwd"
cat > "$DEMO/broker/m.conf" <<EOF
listener $PUERTO_MQTT 127.0.0.1
allow_anonymous false
password_file $DEMO/broker/passwd
acl_file $RAIZ/broker/acl
persistence true
persistence_location $DEMO/broker/
log_dest file $DEMO/logs/mosquitto.log
EOF
"$MOSQ" -c "$DEMO/broker/m.conf" & PIDS+=($!)

# 2. Variables comunes (solo para estos procesos)
export MQTT_HOST=127.0.0.1 MQTT_PORT=$PUERTO_MQTT
export MQTT_USER_NODO=nodo MQTT_PASS_NODO=demo-nodo MQTT_USER_BACKEND=backend MQTT_PASS_BACKEND=demo-backend
export MQTT_USER_AGENTE=agente MQTT_PASS_AGENTE=demo-agente MQTT_USER_LIDER=lider MQTT_PASS_LIDER=demo-lider
export API_TOKEN=demo DB_PATH="$DEMO/estado/lecturas.db" MODELO_PATH="$DEMO/estado/model.json"
export DRIVE_ENDPOINT_URL=http://127.0.0.1:8099 DRIVE_ENDPOINT_KEY=demo-clave-drive-larga
export DECISION_CADA_S=10 GITHUB_REPO= MODELO_URL= HF_TOKEN= HF_DATASET_REPO= GEMINI_API_KEY= TELEGRAM_BOT_TOKEN=
export PUENTE_ESTADO_DIR="$DEMO/estado" AGENTE_CACHE_DIR="$DEMO/estado/agente-cache"

# 3. Modelo de práctica (datos sintéticos) para que el dashboard muestre la predicción del modelo
"$PY" "$RAIZ/modelo/entrenar.py" --sintetico --salida "$MODELO_PATH" | tail -1

# 4. Drive falso con las políticas, backend y puentes simulados
cp "$RAIZ/agente/politicas.json" "$RAIZ/agente/drive/agente.md" "$DEMO/drive/"
"$PY" "$RAIZ/tools/drive_falso.py" "$DEMO/drive" "$DRIVE_ENDPOINT_KEY" > "$DEMO/logs/drive.log" 2>&1 & PIDS+=($!)
cd "$RAIZ"
MAQUINA=raspberry "$PY" -m uvicorn backend.app.main:app --port "$PUERTO_WEB" > "$DEMO/logs/backend.log" 2>&1 & PIDS+=($!)
MAQUINA=raspberry "$PY" puente/puente.py --simular > "$DEMO/logs/puente-raspberry.log" 2>&1 & PIDS+=($!); echo $! > "$DEMO/raspberry.pid"
MAQUINA=pc "$PY" puente/puente.py --simular > "$DEMO/logs/puente-pc.log" 2>&1 & PIDS+=($!)

cat <<EOF

  Demo en marcha → http://localhost:$PUERTO_WEB   (token de la orden manual: demo)
  Logs:  $DEMO/logs/      Drive falso (informes, memoria, decision.json): $DEMO/drive/

  Pruebas de caos para probar en otra terminal:
    kill \$(cat $DEMO/raspberry.pid)        # caos 2: el PC asume como líder en ~15 s
    pkill -f "mosquitto -c $DEMO"           # caos 3: el puente encola (vuelve a levantarlo: $MOSQ -c $DEMO/broker/m.conf -d)
    mosquitto_pub -p $PUERTO_MQTT -u nodo -P demo-nodo -t micro/eq01/actuador/bomba/cmd -m x   # caos 5: la ACL no la entrega

  El agente corre cada $AGENTE_CADA_S s (primera corrida en 90 s). Ctrl+C para terminar.

EOF

# 5. Agente en bucle (como si GitHub Actions lo lanzara cada minuto)
sleep 90
while true; do
  echo "── agente $(date +%H:%M:%S) ─────────────────────────────"
  "$PY" agente/agente.py --origen backend --backend "http://localhost:$PUERTO_WEB" --modelo "$MODELO_PATH" --sin-llm \
    2>&1 | tee -a "$DEMO/logs/agente.log" || true
  sleep "$AGENTE_CADA_S"
done
