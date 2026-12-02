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
