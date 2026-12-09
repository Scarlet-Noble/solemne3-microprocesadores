# Demo en vivo corta (1 min 40 s a 2 min) — ciclo completo

Complementa la demostración de 15 min (docs/guion-demo.md). Muestra el ciclo completo con el sistema real: **medir → transmitir → mostrar → decidir y actuar → orden manual**.
Se ejecuta con un solo comando y el guion pone en pantalla el título de cada paso:

```
cd ~/solemne3
.venv/bin/python tools/guion_video.py --ensayo        # antes: comprueba que todo responde (no cambia nada)
.venv/bin/python tools/guion_video.py --demo-corta    # la demo: ENTER y corre sola
```

## Antes de empezar (5 min antes)
- `--ensayo` debe mostrar todo OK (dashboards, ssh a la Raspberry, `.env`).
- Dejar pasar **≥ 10 min** desde cualquier orden manual y **≥ 5 min** desde la última acción del agente; si no, sus guardarraíles lo frenan y el LED no se enciende.
  (El límite es de 4 acciones por hora: ensayar una sola vez.)
- Terminal a la izquierda; navegador a la derecha (los dashboards del PC y de la Raspberry se abren solos).
- Sensor del Nano a temperatura ambiente (≈ 28-29 °C) y un secador o la mano listos.

## Guion hablado
| Tiempo | En pantalla | Qué decir |
|---|---|---|
| 0:00-0:10 | Terminal con el título «ESCENA 3» | «Vamos a mostrar el ciclo completo con el sistema real: medimos, transmitimos, mostramos, y un agente decide y acciona un actuador.» |
| 0:10-0:35 | Escena 3: resumen del estado y los dos dashboards | «Aquí están los dos dashboards, el del PC y el de la Raspberry. La Raspberry es líder, n1 y n2 están en línea —n2 llega por LoRa— y la temperatura es de unos 28 grados. La predicción a diez minutos es la persistencia, porque el modelo no le ganó.» |
| 0:35-0:45 | Escena 5: cuenta regresiva «CALIENTA EL SENSOR» | «Ahora provocamos la condición que vigila el agente: calentamos el sensor.» (calentar con la mano o el secador) |
| 0:45-1:25 | Escena 5: temperatura subiendo, corrida del agente | «La temperatura sube. El agente observa las lecturas, proyecta la tendencia, y como el cruce de 30 grados está cerca, decide encender. El puente valida la decisión contra las políticas y manda la orden al Nano.» |
| 1:25-1:35 | LED rojo del Nano encendido; dashboard con «actuador: encendido» | «El LED del Nano se enciende, el dashboard lo muestra, y el agente deja el informe y su memoria en Drive.» (mostrar el LED a cámara) |
| 1:35-1:50 | Escena 6: orden manual por la API | «También podemos mandar una orden manual con token. Queda registrada y manda diez minutos sobre el agente.» |
| 1:50-2:00 | Dashboard | «Eso fue el ciclo completo. Quedamos atentos para provocar las fallas que el profesor elija.» |

## Si algo sale mal (planes B)
- **El agente decide «ninguna» y el LED no se enciende:** está bloqueado por un guardarraíl (mínimo de 5 min entre acciones, 4 por hora o una orden manual vigente). Decirlo: «es el guardarraíl del agente funcionando, lo vemos en el motivo de la decisión». Mostrar el motivo en pantalla.
- **La temperatura no sube de 30 °C en 75 s:** el guion sigue igual; acercar más el secador o repetir. Si no, mostrar la prueba 6 grabada en el video de respaldo.
- **Falla el ssh o un dashboard:** abrir el video de respaldo (enlace en el README).
- **Interrumpir el guion:** Ctrl+C. No deja nada colgado: el LED se apaga solo a los 8 s de la orden manual y a los 300 s como máximo de la del agente.

## Qué NO cubre (se hace aparte, en el orden que elija el docente)
Pruebas de caos 1 a 7: `python tools/guion_video.py --escenas 9` (USB), `--escenas 7` (ACL), `--escenas 8` (clave LLM), `--con-caos3` (Mosquitto); apagar la Raspberry (prueba 2) y cortar internet (prueba 4) se hacen a mano (ver `docs/pruebas-caos.md`).
