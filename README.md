# Solemne 3 · Microprocesadores — Equipo eq01

Arquitectura IoT con agente aplicada a nuestro proyecto: los Arduino **miden**, la Raspberry y el PC **transmiten** por MQTT, el backend **guarda y muestra**, un modelo entrenado en GitHub Actions **predice**, un agente definido en Google Drive **decide y actúa**, y el sistema **resiste** las pruebas de caos sin reinicios manuales.

> **Estado:** implementado y probado con hardware real (Nano 33 BLE Sense + Raspberry Pi + PC con enlace LoRa). Las siete pruebas de caos se ejecutaron el 2026-12-09 y sus registros están en [`docs/evidencia/`](docs/evidencia/). La ficha fue aprobada por el docente ([`docs/ficha.md`](docs/ficha.md)).
> **Entrega:** 2026-12-10 · tag `v1.0` + carpeta `Agente_eq01/` en Drive · demo y defensa de 15 min.
> **Video de respaldo (≤ 5 min):** [carpeta de Drive con el video](https://drive.google.com/drive/folders/1-StWZDZi0p4y1HwJTBdV0WvUlyTrO5lP) (compartida con el docente).

## Empezar aquí
0. **Equipo: empiecen por [`docs/PARA-EL-EQUIPO.md`](docs/PARA-EL-EQUIPO.md)** (estado, qué revisar y qué falta para el informe y la presentación).
1. Lean [`docs/requisitos.md`](docs/requisitos.md) (resumen del enunciado como checklist, con la rúbrica).
2. La ficha aprobada está en [`docs/ficha.md`](docs/ficha.md) y sus valores están en [`proyecto.json`](proyecto.json) (globo con enlace LoRa, variable crítica `temp_c`).
3. El número de equipo es `eq01` (ya aplicado en `proyecto.json`, `broker/acl`, `broker/mosquitto-*.conf` y `.env`).
4. Tomen los issues de su rol y sigan [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Arquitectura
Detalle, diagrama, tópicos y formato de mensajes en [`docs/arquitectura.md`](docs/arquitectura.md). Diagrama de lo implementado: [`docs/diagrama-arquitectura.svg`](docs/diagrama-arquitectura.svg).

**Cambio respecto de la arquitectura mínima:** hay un solo Arduino (Nano 33 BLE Sense en la Raspberry, con los sensores y el LED de alerta). El PC no tiene Arduino: recibe la telemetría del Nano por un enlace LoRa punto a punto (LoRa-E5 ↔ LoRa-E5) y la publica como nodo n2. Ese salto mide además la pérdida de paquetes del enlace.

```
Arduino n1 ──USB──► Raspberry Pi (líder) ◄──bridge MQTT + latido──► PC (respaldo) ◄──USB── Arduino n2 (+ actuador)
                    puente · Mosquitto · backend+SQLite              puente · Mosquitto · backend+SQLite
                         │  (solo conexiones salientes)
                         ├─► Hugging Face (dataset)
                         ├─◄ GitHub Actions (model.json)
                         └─◄ Google Drive (decision.json del agente)
```

| Tópico | Publica | Se suscribe | QoS | Retenido |
|---|---|---|---|---|
| `micro/eq01/nodo/{id}/telemetria` | Puente de cada nodo | Backend | 1 | No |
| `micro/eq01/nodo/{id}/estado` | Puente (Last Will `offline`) | Backend | 1 | Sí |
| `micro/eq01/cluster/lider` | Líder, latido cada 5 s | Respaldo, backend | 1 | Sí |
| `micro/eq01/actuador/{nombre}/cmd` | Puente del líder (agente), backend (manual) | Nodo con actuador | 1 | No |
| `micro/eq01/actuador/{nombre}/estado` | Nodo con actuador | Backend | 1 | Sí |
| `micro/eq01/agente/decision` | Puente del líder | Backend | 1 | No |

## Estructura y roles

| Carpeta | Contenido | Rol |
|---|---|---|
| `firmware/` | `nodo_sensores` (n1) y `nodo_actuador` (n2), Arduino | Hardware y firmware |
| `broker/` | `mosquitto-*.conf`, `acl`, `crear_usuarios.sh` (sin contraseñas) | Redes y MQTT |
| `comun/` | Configuración, tópicos, validación de telemetría/órdenes y modelo JSON (compartido) | Todos |
| `puente/` | Puente serie→MQTT con cola local, latido/líder, exportación a HF, modelo y decisión del agente | Redes y MQTT · Clúster |
| `backend/` | API FastAPI + SQLite + suscripción MQTT, pruebas | Backend |
| `frontend/` | Dashboard servido por el backend | Frontend |
| `modelo/` | Entrenamiento con compuerta contra la persistencia → `model.json` | Datos y agente |
| `agente/` | `agente.py`, `politicas.json`, `drive/apps_script.gs` y `drive/agente.md` | Datos y agente |
| `deploy/` | Servicios systemd (arranque y reinicio automático) | Redes y MQTT |
| `tools/` | `drive_falso.py`: imita el Apps Script para ensayar sin Drive | Todos |
| `docs/` | Ficha, requisitos, arquitectura, pruebas de caos, informe y diagrama | Todos |
| `.github/workflows/` | `pruebas`, `entrenamiento`, `agente` | Todos |

Una misma persona lleva Backend y Frontend. Cada integrante lidera un rol, pero **cualquiera debe poder explicar cualquier parte**.

| Integrante | Rol | GitHub |
|---|---|---|
| Vicente Abarca | _por confirmar_ | Scarlet-Noble |
| Javiera Morán | _por confirmar_ | JMoran70 |
| Javier Farías | desarrollador de software | | zapalloman |
| Uriel Navarrete | _por confirmar_ | runawaydark |
| Guillermo Navarro | _por confirmar_ | Me-gakira |
| Gianella Catalán | _por confirmar_ | |

Los cuatro roles (Hardware y firmware · Redes y MQTT · Backend y Frontend · Datos y agente) se reparten entre los seis integrantes; cada uno debe poder explicar cualquier parte.

## Instalación por parte
- **Firmware (nodo n1, Arduino Nano 33 BLE Sense):** librerías `Arduino_HTS221` y `Arduino_LPS22HB`.
  ```sh
  arduino-cli core install arduino:mbed_nano
  arduino-cli lib install Arduino_HTS221 Arduino_LPS22HB
  arduino-cli compile -b arduino:mbed_nano:nano33ble firmware/nodo_n1
  arduino-cli upload  -b arduino:mbed_nano:nano33ble -p /dev/ttyACM0 firmware/nodo_n1
  ```
  (`firmware/nodo_sensores` y `firmware/nodo_actuador` son los esqueletos originales para AVR; el nodo real es `nodo_n1`.)
- **Enlace LoRa (Raspberry → PC):** dos módulos LoRa-E5 (firmware AT) por USB, uno en cada máquina, en modo TEST a 915 MHz, SF7, 125 kHz. En la Raspberry: `LORA_TX_PORT=/dev/ttyUSB0`; en el PC: `LORA_RX_PORT=<puerto del E5>` (ver `.env.example`). El PC recibe la telemetría de n1 como nodo n2.
- **Mosquitto** (Raspberry y PC): ver comentarios en `broker/mosquitto-*.conf`; usuarios con `sh broker/crear_usuarios.sh <ruta>/passwd`.
- **Python** (puente y backend, en cada máquina):
  ```sh
  python3 -m venv .venv && . .venv/bin/activate
  pip install -r puente/requirements.txt -r backend/requirements.txt
  cp .env.example .env   # completar valores
  ```
- **Backend + dashboard:** `uvicorn backend.app.main:app --host 0.0.0.0 --port 8000` → abrir `http://<ip>:8000`. Para el failover del dashboard, poner las IP de ambas máquinas en `frontend/config.js`.
- **Puente:** `python puente/puente.py` (o `--simular` para probar sin Arduino). En Linux, como servicio: `deploy/systemd/`.
- **Pruebas:** `python -m pytest -q` (API, puente, modelo y agente; también corren en GitHub Actions).
- **Modelo:** workflow `entrenamiento` (manual) o `python modelo/entrenar.py [--csv ... | --sintetico]`. Si gana a la persistencia se commitea `modelo/model.json` y los puentes lo descargan (validando versión, esquema y hash).
- **Agente:** workflow `agente` (manual) o en el PC: `python agente/agente.py --origen backend --backend http://localhost:8000`. Opciones: `--sin-llm` (caos 7), `--sin-drive`.
- **Drive:** crear `Agente_eq01/`, subir `agente/drive/agente.md` y `agente/politicas.json`, y publicar `agente/drive/apps_script.gs` (instrucciones dentro del archivo).
- **Demo sin hardware (un comando):** `bash tools/demo.sh` → `http://localhost:8000` (token `demo`). Levanta broker con ACL, backend, dos puentes simulados, Drive falso y el agente cada minuto; detalle en [`docs/pruebas-locales.md`](docs/pruebas-locales.md).

### API del backend
| Ruta | Para qué |
|---|---|
| `GET /api/salud` | backend, broker MQTT y SQLite |
| `GET /api/lecturas?nodo=&desde=&limite=` | lecturas (ISO 8601 en `desde`) |
| `GET /api/estado` | nodos en línea, líder, actuador, predicción, última decisión, avisos de sistema degradado |
| `GET /api/decisiones` · `GET /api/ordenes` | decisiones del agente (aceptadas/rechazadas con motivo) y órdenes |
| `POST /api/actuador/{nombre}` | orden manual (`Authorization: Bearer <API_TOKEN>`), queda registrada; manda 10 min sobre el agente |
| `GET /api/stream` | Server-Sent Events: `lectura` y `estado` en tiempo real |
| `GET /api/config` | datos del proyecto para el dashboard (sin secretos) |

## Credenciales necesarias (sin valores)
Todas en `.env` (local) y en GitHub Secrets/Variables (Actions). Lista completa en [`.env.example`](.env.example):
`MQTT_USER_*`/`MQTT_PASS_*` (nodo, backend, agente, lider), `API_TOKEN`, `HF_TOKEN`, `HF_DATASET_REPO`, `DRIVE_ENDPOINT_URL`, `DRIVE_ENDPOINT_KEY`, opcionales `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.

## Herramientas de IA usadas
- **Claude Code (Anthropic):** generó la base inicial del repositorio (estructura, documentación y esqueletos) y la implementación del software (puente, backend, dashboard, modelo, agente, Apps Script, pruebas y workflows). Cada integrante revisa y debe poder explicar la parte de su rol.
- Claude Code también configuró el firmware del Nano 33 (`firmware/nodo_n1`), el salto LoRa (`puente/lora.py`), el broker Mosquitto con bridge, los servicios en la Raspberry y el Mac, y registró las pruebas de caos.
- **ChatGPT (OpenAI):** se utilizó como apoyo para la revisión de la coherencia entre el código, la documentación y evidencias experimentales, la actualización de la redacción y el formato del informe técnico y la presentación, y la adaptación del script `tools/construir_entregables.py`. Se incorporó una validación multiplataforma del número de páginas del informe y se documentaron las dependencias necesarias para su generación.
- El LLM del agente (Gemini u Ollama) es opcional; sin clave, el agente decide solo con reglas.

## Código reutilizado
- El script de chat LoRa de la clase (`lora_chat.py`, comandos AT del LoRa-E5 en modo TEST) se tomó como referencia para la configuración y el protocolo de `puente/lora.py`.
- No reutilizamos otro código de la clase.
