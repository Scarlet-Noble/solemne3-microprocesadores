# Requisitos de la Solemne 3 (resumen del enunciado)

Entrega: **10-12-2026** — repositorio con tag `v1.0` + carpeta `Agente_eq01/` de Drive compartida con el docente (lector).
Demostración y defensa: 15 min por equipo. Solo software libre y planes gratuitos (si pide tarjeta, no se usa).
El enunciado completo es el PDF `Solemne_3_Microprocesadores.pdf` (no se sube al repo).

Marquen cada casilla con el PR que la cumple. Las marcadas [x] están implementadas y probadas; las pruebas de caos 1 a 7 se hicieron con hardware real el 2026-12-09 (ver `docs/evidencia/`).

## 1. Firmware (`firmware/`) — 15 pts
- [x] Dos nodos mínimo con los sensores de la ficha; uno controla el actuador (n2 llega por LoRa desde n1; ver docs/evidencia/caos1.txt)
- [x] Lectura a la frecuencia de la hoja de datos (DHT11: máx. 1 lectura/s)
- [x] Descarta lecturas inválidas (NaN o fuera de rango de la hoja de datos)
- [x] Envía JSON por USB serie (o MQTT directo si es ESP32/ESP8266)
- [x] Bucle con `millis()`, sin `delay()` largos
- [x] Modo seguro: sin orden válida ni latido en 60 s → actuador al estado seguro
- [x] Descarta órdenes vencidas o repetidas (mismo `id`)
- [x] Evidencia: `firmware/` compila (CI) y modo seguro demostrado

## 2. Raspberry, PC y Mosquitto (`broker/`, `puente/`) — 15 pts (Redes y MQTT)
- [x] `allow_anonymous false`, archivo de contraseñas y ACL en ambas máquinas
- [x] Usuarios `nodo`, `backend`, `agente` con mínimo privilegio
- [x] Persistencia activada y Last Will en cada puente
- [x] Puente serie→MQTT en Python (paho-mqtt): agrega `ts`, cola local si el broker no responde
- [x] Bridge de Mosquitto Raspberry↔PC para `micro/eq01/#`
- [x] Evidencia: `mosquitto.conf` + ACL sin contraseñas; pruebas de caos 1, 3 y 5

## 3. Clúster y redundancia — 15 pts
- [x] Una Raspberry + un PC, cada uno con su backend y SQLite
- [x] Líder publica latido retenido cada 5 s; si falta 15 s, el respaldo asume
- [x] Solo el líder exporta dataset y publica decisiones del agente
- [x] Evidencia: pruebas de caos 2 y 4 con tiempo de recuperación medido

## 4. Backend (`backend/`) + 5. Frontend (`frontend/`) — 15 pts
- [x] API REST (FastAPI) en Raspberry y PC, suscrita a MQTT, guarda en SQLite
- [x] Valida esquema JSON y rangos; credenciales desde variables de entorno
- [x] `GET /api/lecturas?nodo=&desde=` · `GET /api/estado` · `GET /api/decisiones`
- [x] `POST /api/actuador/{nombre}` (exige token, queda registrada) · `GET /api/stream` (SSE/WebSocket) · `GET /api/salud`
- [x] Pruebas automáticas de ≥3 rutas en GitHub Actions
- [x] Dashboard servido por el backend: lecturas por nodo, histórico de la variable crítica, nodos en línea, líder, predicción, actuador, última decisión con motivo
- [x] Botón de orden manual con confirmación; la orden manual manda 10 min sobre el agente
- [x] Aviso de sistema degradado (nodo caído, broker caído, modo reglas, modo seguro)

## 6. Datos y modelo (`modelo/`) — 15 pts
- [x] El líder exporta el dataset cada 10 min a Hugging Face
- [x] Workflow entrena el modelo al horizonte de la ficha
- [x] Compuerta: solo se publica `model.json` si su error < persistencia
- [x] El puente valida versión, esquema y hash de `model.json`; si falla, sigue con el anterior
- [ ] Evidencia: log del workflow con ambos errores e historial de `model.json` — falta: no hay `model.json` publicado (el modelo no le ganó a la persistencia, ver docs/evidencia/modelo.txt)

## 7. Agente (`agente/`) — 15 pts
- [ ] Carpeta Drive `Agente_eq01/`: `agente.md`, `politicas.json`, `memoria.jsonl`, `informes/` — la carpeta y los archivos existen; falta compartirla con el docente como lector
- [x] `agente/agente.py` en GitHub Actions (`workflow_dispatch`) o en el PC
- [x] Ciclo: observa → proyecta → decide (reglas, sin LLM) → actúa → recuerda si acertó
- [x] Deja `decision.json`; el puente del líder la valida contra `politicas.json` y publica en `actuador/{nombre}/cmd`
- [x] Guardarraíles: acciones permitidas, acciones/hora, tiempo mínimo, alertas/hora
- [x] Nunca cambia firmware ni umbrales de un nodo (solo propone)
- [x] Escribe en Drive vía Apps Script publicado como endpoint con clave
- [x] Evidencia: informes con id determinista, `memoria.jsonl`, pruebas de caos 6 y 7

## 8. GitHub y Drive
- [x] Commits de **todos** los integrantes, ramas y PR para cambios grandes (ver `CONTRIBUTING.md`) — verificado el 2026-12-09 con la API de GitHub: Scarlet-Noble, Zapalloman, GIggin20, JMoran70, Me-gakira y runawaydark tienen commits
- [x] Claves en GitHub Secrets; `.env.example` sin valores
- [x] Tres workflows: pruebas, entrenamiento con compuerta, agente
- [x] README con arquitectura, instalación, tópicos, credenciales (sin valores) y herramientas de IA usadas

## Entregables
1. `docs/ficha.md` aprobada · 2. tag `v1.0` · 3. README · 4. diagrama en `docs/` · 5. carpeta Drive · 6. informe PDF ≤6 páginas en `docs/` · 7. video de respaldo ≤5 min · 8. demo y defensa

## Descuentos
Secretos en el repo o su historial −10 · servicio pagado −10 · integrante sin commits o que no explica su parte: hasta −20 individual.

## Bonificación (hasta +5)
Alerta por Telegram +2 (implementada en el agente: basta con `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`) · TLS en Mosquitto +2 · sensor adicional de punta a punta +1
