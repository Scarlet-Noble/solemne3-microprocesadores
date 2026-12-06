# Arquitectura

Arquitectura mínima del enunciado: 1 Raspberry Pi (líder), 1 PC (respaldo), 2 Arduino, 3 servicios en la nube.
Regla: **los nodos solo abren conexiones salientes** y toda orden se valida antes de aplicarse. La nube nunca entra a la red: cada conexión sale desde la máquina líder.
Cualquier cambio respecto de la mínima se justifica aquí (se puede ampliar, no quitar piezas).

```mermaid
flowchart TB
  subgraph Nube["Nube · planes gratuitos"]
    HF["Hugging Face<br/>dataset del equipo"]
    GH["GitHub Actions<br/>pruebas · entrena modelo · corre el agente"]
    GD["Google Drive<br/>Agente_eqXX: políticas, memoria, informes"]
    HF -- lee --> GH -- escribe --> GD
  end
  subgraph Lab["Red del laboratorio · solo conexiones salientes"]
    RPI["Raspberry Pi · líder<br/>puente serie→MQTT con cola local<br/>Mosquitto con usuarios y ACL<br/>backend + SQLite"]
    PC["PC · respaldo<br/>puente serie→MQTT con cola local<br/>Mosquitto con usuarios y ACL<br/>backend + SQLite"]
    N1["Arduino n1<br/>sensores"]
    N2["Arduino n2<br/>sensores + actuador"]
    WEB["Dashboard web<br/>API de Raspberry o PC"]
    RPI <-- "bridge MQTT + latido del líder" --> PC
    N1 -- USB serie --> RPI
    N2 -- USB serie --> PC
    WEB --> RPI
    WEB --> PC
  end
  RPI -- exporta dataset --> HF
  GH -- model.json --> RPI
  GD -- decision.json --> RPI
```

## Tópicos MQTT (`eqXX` = número de equipo)

| Tópico | Publica | Se suscribe | QoS | Retenido |
|---|---|---|---|---|
| `micro/eqXX/nodo/{id}/telemetria` | Puente de cada nodo | Backend | 1 | No |
| `micro/eqXX/nodo/{id}/estado` | Puente de cada nodo (Last Will `offline`) | Backend | 1 | Sí |
| `micro/eqXX/cluster/lider` | Máquina líder, latido cada 5 s | Respaldo, backend | 1 | Sí |
| `micro/eqXX/actuador/{nombre}/cmd` | Puente del líder (agente) y backend (manual) | Nodo con el actuador | 1 | No |
| `micro/eqXX/actuador/{nombre}/estado` | Nodo con el actuador | Backend | 1 | Sí |
| `micro/eqXX/agente/decision` | Puente del líder | Backend | 1 | No |

## Mensajes

Telemetría (`ts` lo agrega el puente; el Arduino no tiene reloj):
```json
{"nodo": "n1", "seq": 1042, "ts": "2026-12-01T10:15:30Z", "lecturas": {"humedad_suelo_pct": 41.5, "temp_aire_c": 24.6}}
```

Orden a un actuador (siempre con `id`, `origen` y `expira`):
```json
{"id": "eq07-20261201T1016", "actuador": "bomba", "accion": "encender", "duracion_s": 120, "origen": "agente", "motivo": "la proyección cruza el umbral en 25 min", "expira": "2026-12-01T10:21:00Z"}
```

Respuesta del Arduino con actuador (el puente la publica retenida en `actuador/{nombre}/estado`):
```json
{"nodo": "n2", "actuador": "encendido"}
```
Valores: `encendido`, `apagado`, `modo_seguro`.

## Protocolo serie puente ↔ Arduino
| Sentido | Línea | Nota |
|---|---|---|
| Arduino → puente | `{"nodo":"n1","seq":12,"lecturas":{...}}` | el puente agrega `ts` |
| Arduino → puente | `{"nodo":"n2","actuador":"encendido"}` | estado del actuador |
| puente → Arduino | `LATIDO` | cada 5 s mientras haya un líder vivo; sin latido ni orden en 60 s → modo seguro |
| puente → Arduino | `ORDEN,<id>,<accion>,<duracion_s>,<vence_en_s>` | el Arduino no tiene reloj: recibe los segundos que le quedan a la orden |

## Clúster
- Prioridad (`proyecto.json → cluster.prioridad`): `raspberry=1`, `pc=2`. Es líder la máquina conectada a su broker sin un latido fresco de otra con mejor prioridad.
- El líder publica `{"lider","prioridad","nodo","ts"}` retenido cada 5 s con el usuario `lider`. Un latido **retenido** no prueba que el líder siga vivo: solo cuentan los que llegan en vivo.
- Al arrancar, el respaldo escucha 15 s antes de asumir (evita dos líderes si ambas máquinas parten juntas).
- Solo el líder exporta el dataset (CSV diario determinista: mismo contenido → mismos bytes, se sube solo si cambia su SHA-256) y procesa `decision.json`.
- **Cambio respecto de la mínima:** ambas máquinas descargan y validan `model.json` (lectura sin efectos), así los dos backends muestran la predicción aunque el líder caiga.

## Camino de una orden del agente
1. El agente (Actions o PC) escribe `decision.json` en Drive vía el Apps Script con clave.
2. El puente del líder la lee cada 30 s y la valida: acción permitida, duración ≤ máxima, no vencida, id no procesado, acciones por hora, minutos entre acciones y orden manual vigente (manda 10 min).
3. Si pasa, la publica en `actuador/{nombre}/cmd` con el usuario `agente`; en todos los casos publica el resultado (`aceptada`, `rechazada` + motivo, `sin_accion`) en `agente/decision`, que el backend guarda y el dashboard muestra.
4. El puente del nodo con actuador vuelve a validar (incluido id repetido, persistido en disco) y la envía al Arduino, que valida una tercera vez.
