# Solemne 3 · Microprocesadores — Equipo eqXX

Arquitectura IoT con agente aplicada a nuestro proyecto: los Arduino **miden**, la Raspberry y el PC **transmiten** por MQTT, el backend **guarda y muestra**, un modelo entrenado en GitHub Actions **predice**, un agente definido en Google Drive **decide y actúa**, y el sistema **resiste** las pruebas de caos sin reinicios manuales.

> **Estado:** base del proyecto (estructura, configuración, documentación y esqueletos con `TODO`). La implementación la hace el equipo por rol; ver los issues.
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
| `puente/` | Puente serie→MQTT con cola local, latido/líder, descarga de modelo y decisión | Redes y MQTT · Clúster |
| `backend/` | API FastAPI + SQLite + suscripción MQTT, pruebas | Backend |
| `frontend/` | Dashboard servido por el backend | Frontend |
| `modelo/` | Entrenamiento con compuerta contra la persistencia → `model.json` | Datos y agente |
| `agente/` | `agente.py`, `politicas.json`, Drive / Apps Script | Datos y agente |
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
- **Backend + dashboard:** `uvicorn backend.app.main:app --host 0.0.0.0 --port 8000` → abrir `http://<ip>:8000`.
- **Pruebas:** `python -m pytest -q backend/tests` (también corren en GitHub Actions).
- **Puente:** `python puente/puente.py`.
- **Modelo y agente:** corren en GitHub Actions (`entrenamiento`, `agente`); también localmente con `python modelo/entrenar.py` / `python agente/agente.py`.

## Credenciales necesarias (sin valores)
Todas en `.env` (local) y en GitHub Secrets/Variables (Actions). Lista completa en [`.env.example`](.env.example):
`MQTT_USER_*`/`MQTT_PASS_*` (nodo, backend, agente), `API_TOKEN`, `HF_TOKEN`, `HF_DATASET_REPO`, `DRIVE_ENDPOINT_URL`, `DRIVE_ENDPOINT_KEY`, opcionales `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.

## Herramientas de IA usadas
- **Claude Code (Anthropic):** generó la base inicial del repositorio (estructura, documentación y esqueletos).
- _TODO: agregar cada herramienta que use el equipo y para qué._

## Código reutilizado
- _TODO: citar aquí el código de la clase que se reutilice._
