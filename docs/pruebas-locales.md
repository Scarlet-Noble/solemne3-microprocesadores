# Ensayo local sin hardware

**Forma rápida:** `bash tools/demo.sh` hace todo lo de abajo en un directorio temporal (Ctrl+C para terminar).

Sirve para probar todo el software en un solo computador antes de tener los Arduino: un broker
Mosquitto con usuarios y ACL, un backend, dos puentes simulados (Raspberry y PC) y un Drive falso.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r puente/requirements.txt -r backend/requirements.txt
python -m pytest -q                                   # 39 pruebas

# 1. Broker con usuarios (claves de prueba, NO las de la entrega) y la ACL del repo
mkdir -p /tmp/micro && cd /tmp/micro
for u in nodo backend agente lider bridge; do mosquitto_passwd -b $([ -f passwd ] || echo -c) passwd $u clave-$u; done
printf 'listener 1883 127.0.0.1\nallow_anonymous false\npassword_file /tmp/micro/passwd\nacl_file %s/broker/acl\n' "$OLDPWD" > m.conf
mosquitto -c m.conf -d && cd -

# 2. Variables (en una terminal por proceso, o en .env)
export MQTT_PASS_NODO=clave-nodo MQTT_PASS_BACKEND=clave-backend MQTT_PASS_AGENTE=clave-agente MQTT_PASS_LIDER=clave-lider
export API_TOKEN=token-local DRIVE_ENDPOINT_URL=http://127.0.0.1:8099 DRIVE_ENDPOINT_KEY=clave-drive-de-prueba

# 3. Procesos
uvicorn backend.app.main:app --port 8000                      # dashboard en http://localhost:8000
MAQUINA=raspberry python puente/puente.py --simular          # nodo n1, líder
MAQUINA=pc DECISION_CADA_S=5 python puente/puente.py --simular   # nodo n2 + actuador, respaldo
mkdir -p /tmp/drive && cp agente/politicas.json /tmp/drive/
python tools/drive_falso.py /tmp/drive clave-drive-de-prueba
python agente/agente.py --origen backend --backend http://localhost:8000 --sin-llm
```

## Resultados del ensayo (06-12-2026, simulado)

| Prueba | Resultado |
|---|---|
| Telemetría de n1 y n2 → backend → dashboard | OK, ambos nodos en línea |
| Orden manual con token → n2 | OK, actuador `encendido`; registrada en `/api/ordenes` |
| ACL: usuario `nodo` publica una orden | El broker no la entrega (no llegó al puente ni al backend) |
| Orden vencida con usuario `backend` | Descartada por el puente: "orden vencida" |
| Caos 2: matar el puente de la Raspberry | El PC asumió como líder ~10 s después; Last Will `offline` en n1 |
| Caos 3: detener Mosquitto 20 s | 10 mensajes en cola; al volver se reenviaron sin saltos en `seq` |
| Agente → `decision.json` → líder | `sin_accion` / `aceptada` (orden a n2) / `rechazada` (duracion 3000 s, caos 10 del laboratorio) |
| Informe y memoria en Drive (falso) | `informes/eq01-<fecha>.md` y `memoria.jsonl` escritos; corrida repetida no duplica |

Las pruebas con hardware real (USB desconectado, apagar la máquina, cortar internet) se registran en
[`pruebas-caos.md`](pruebas-caos.md).
