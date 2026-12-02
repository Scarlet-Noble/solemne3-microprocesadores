# Pruebas de caos — registro

El docente elige el orden en la demo. Registren aquí cada ensayo (fecha, tiempo medido, captura en `docs/evidencia/`).

| # | Falla provocada | Qué debe pasar | Ensayo (fecha) | Tiempo medido | Evidencia |
|---|---|---|---|---|---|
| 1 | Desconectar el USB de un Arduino | Nodo fuera de línea en el dashboard en < 30 s; el otro sigue | | | |
| 2 | Apagar la máquina líder | Respaldo asume en < 30 s; dashboard sigue desde la otra máquina | | | |
| 3 | Detener Mosquitto en una máquina | Puente guarda en cola y reenvía al volver, sin saltos en `seq` | | | |
| 4 | Cortar internet | Medición, dashboard y actuador siguen en local; agente cachea y sincroniza | | | |
| 5 | Orden con usuario sin permiso; luego orden vencida con usuario correcto | Broker rechaza la primera (ACL); el nodo descarta la segunda | | | |
| 6 | Provocar la condición que vigila el agente | Agente detecta la tendencia, acciona, alerta y deja informe en Drive | | | |
| 7 | Invalidar la clave del LLM | Agente pasa a modo reglas y decide igual | | | |

Si el actuador dependía de la máquina apagada en la prueba 2, su nodo pasa al estado seguro hasta que el nuevo líder retome las órdenes.

## Preguntas de análisis (van en el informe, con datos propios)
1. ¿Qué aporta el agente que una regla fija en el Arduino no aporta?
2. ¿Qué acciones puede hacer el agente sin un humano, y por qué solo esas?
3. ¿El modelo le gana a la persistencia? Ambos errores; si no, qué hizo la compuerta.
4. ¿Por qué los nodos solo abren conexiones salientes, y qué ataque evita?
5. ¿Qué QoS en telemetría y órdenes, y qué pasa con cada mensaje si se corta la red?
6. Según la hoja de datos, ¿cuándo discrepan dos lecturas de la misma variable y qué valor se usa?
7. ¿Qué límite de un plan gratuito afectó al sistema y cómo se resolvió?
