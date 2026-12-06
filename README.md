# Solemne 3 · Microprocesadores — Equipo eqXX

Arquitectura IoT con agente aplicada a nuestro proyecto: los Arduino **miden**, la Raspberry y el PC **transmiten** por MQTT, el backend **guarda y muestra**, un modelo entrenado en GitHub Actions **predice**, un agente definido en Google Drive **decide y actúa**, y el sistema **resiste** las pruebas de caos sin reinicios manuales.

> **Estado:** el software está implementado y probado de punta a punta en local (puente, backend, dashboard, modelo, agente, Apps Script, workflows; ver [`docs/pruebas-locales.md`](docs/pruebas-locales.md)). Falta lo que depende del equipo: ficha aprobada → `proyecto.json`, sensores reales en `firmware/`, número de equipo, cuentas/secretos y las pruebas de caos con hardware.
> **Entrega:** 10-12-2026 · tag `v1.0` + carpeta `Agente_eqXX/` en Drive · demo y defensa de 15 min.

## Empezar aquí
1. Lean [`docs/requisitos.md`](docs/requisitos.md) (resumen del enunciado como checklist, con la rúbrica).
2. Completen y hagan aprobar la ficha: [`docs/ficha.md`](docs/ficha.md). Luego copien los valores a [`proyecto.json`](proyecto.json) (hoy tiene el **ejemplo del invernadero** del enunciado).
3. Reemplacen `eqXX` por el número del equipo en `proyecto.json`, `broker/acl`, `broker/mosquitto-*.conf` y `.env`.
4. Tomen los issues de su rol y sigan [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Arquitectura
Detalle, diagrama, tópicos y formato de mensajes en [`docs/arquitectura.md`](docs/arquitectura.md).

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
| `micro/eqXX/nodo/{id}/telemetria` | Puente de cada nodo | Backend | 1 | No |
| `micro/eqXX/nodo/{id}/estado` | Puente (Last Will `offline`) | Backend | 1 | Sí |
| `micro/eqXX/cluster/lider` | Líder, latido cada 5 s | Respaldo, backend | 1 | Sí |
| `micro/eqXX/actuador/{nombre}/cmd` | Puente del líder (agente), backend (manual) | Nodo con actuador | 1 | No |
| `micro/eqXX/actuador/{nombre}/estado` | Nodo con actuador | Backend | 1 | Sí |
| `micro/eqXX/agente/decision` | Puente del líder | Backend | 1 | No |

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
| _TODO_ | Hardware y firmware | |
| _TODO_ | Redes y MQTT | |
| _TODO_ | Backend y Frontend | |
| _TODO_ | Datos y agente | |

## Instalación por parte
- **Firmware:** abrir `firmware/<nodo>/<nodo>.ino` en Arduino IDE (o `arduino-cli compile -b arduino:avr:uno firmware/<nodo>`). Placa y librerías: _TODO_.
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
- **Drive:** crear `Agente_eqXX/`, subir `agente/drive/agente.md` y `agente/politicas.json`, y publicar `agente/drive/apps_script.gs` (instrucciones dentro del archivo).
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
- _TODO: agregar cada herramienta que use el equipo y para qué._

## Código reutilizado
- _TODO: citar aquí el código de la clase que se reutilice._
