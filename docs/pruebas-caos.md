# Pruebas de caos — registro

Los ensayos del 07-12-2026 se hicieron cuando el identificador del equipo aún era el provisional `eq01` (hoy `eq01`); los logs de `docs/evidencia/` conservan ese nombre tal como se ejecutó.

El docente elige el orden en la demo. Registren aquí cada ensayo (fecha, tiempo medido, captura en `docs/evidencia/`).

| # | Falla provocada | Qué debe pasar | Ensayo (fecha) | Tiempo medido | Evidencia |
|---|---|---|---|---|---|
| 1 | Desconectar el USB de un Arduino | Nodo fuera de línea en el dashboard en < 30 s; el otro sigue | 07-12-2026 (simulado: unbind USB) | n1 fuera de línea en 1 s; vuelve 4 s después de reconectar | [caos1.txt](evidencia/caos1.txt) |
| 2 | Apagar la máquina líder | Respaldo asume en < 30 s; dashboard sigue desde la otra máquina | 07-12-2026 (simulado: se detienen puente y backend de la Raspberry) | PC líder en 12 s; la Raspberry recupera el liderazgo 7 s tras volver; el nodo pasa a modo seguro a los 60 s | [caos2.txt](evidencia/caos2.txt), [modo-seguro.txt](evidencia/modo-seguro.txt) |
| 3 | Detener Mosquitto en una máquina | Puente guarda en cola y reenvía al volver, sin saltos en `seq` | 07-12-2026 (40 s sin broker en la Raspberry) | cola de 9 mensajes que se vació al volver; 34 lecturas en ambos backends, 0 saltos de `seq` | [caos3.txt](evidencia/caos3.txt) |
| 4 | Cortar internet | Medición, dashboard y actuador siguen en local; agente cachea y sincroniza | 07-12-2026 (80 s sin ruta por defecto en la Raspberry) | medición continua (seq 2087→2123), orden manual desde el PC encendió el LED, exportación a HF reintentó sin afectar | [caos4.txt](evidencia/caos4.txt) |
| 5 | Orden con usuario sin permiso; luego orden vencida con usuario correcto | Broker rechaza la primera (ACL); el nodo descarta la segunda | 07-12-2026 | la orden de `nodo` no llegó a ningún suscriptor; la vencida fue descartada por el puente («orden vencida») y por el firmware (`vence_en_s <= 0`) | [caos5.txt](evidencia/caos5.txt) |
| 6 | Provocar la condición que vigila el agente | Agente detecta la tendencia, acciona, alerta y deja informe en Drive | 07-12-2026 (Drive falso) | decisión `encender 120 s`, aceptada por el puente a las 14:02:06 y LED `encendido`; falta repetir con el Drive real | [caos6.txt](evidencia/caos6.txt) |
| 7 | Invalidar la clave del LLM | Agente pasa a modo reglas y decide igual | 07-12-2026 | «LLM no disponible (HTTPError): modo reglas»; el ciclo completo se ejecuta | [caos7.txt](evidencia/caos7.txt) |

Si el actuador dependía de la máquina apagada en la prueba 2, su nodo pasa al estado seguro hasta que el nuevo líder retome las órdenes.

## Limitaciones conocidas de los ensayos
- Las pruebas 1, 2 y 4 se simularon por software (unbind USB, detener servicios, quitar la ruta por defecto) porque se hicieron a distancia; en la demo se repiten físicamente.
- n2 no tiene sensores propios: recibe la telemetría de n1 por el enlace LoRa. Por eso, si n1 o la Raspberry caen, n2 también deja de recibir datos (en la prueba 1 aparece en línea unos segundos por la telemetría ya en vuelo). Con un segundo Arduino en el PC, «el otro nodo sigue enviando» se cumpliría de forma independiente.
- Cuando cae la Raspberry, el actuador (en el Nano de la Raspberry) queda en estado seguro: el PC pasa a ser líder pero no tiene cómo alcanzarlo.

## Preguntas de análisis (van en el informe, con datos propios)
1. ¿Qué aporta el agente que una regla fija en el Arduino no aporta?
2. ¿Qué acciones puede hacer el agente sin un humano, y por qué solo esas?
3. ¿El modelo le gana a la persistencia? Ambos errores; si no, qué hizo la compuerta.
4. ¿Por qué los nodos solo abren conexiones salientes, y qué ataque evita?
5. ¿Qué QoS en telemetría y órdenes, y qué pasa con cada mensaje si se corta la red?
6. Según la hoja de datos, ¿cuándo discrepan dos lecturas de la misma variable y qué valor se usa?
7. ¿Qué límite de un plan gratuito afectó al sistema y cómo se resolvió?
