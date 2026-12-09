# Guion de la demostración (15 min) y del video de respaldo (≤ 5 min)

Antes de empezar: `bash tools/chequeo_previo.sh` en el PC. Debe terminar en «Todo listo para la demo».
Abrir el dashboard del PC (`http://localhost:8000`) y el de la Raspberry (`http://kali.local:8000`) lado a lado.
Tener a mano: el token de la orden manual (`API_TOKEN` del `.env`), `docs/pruebas-caos.md` y `docs/evidencia/`.

## Ciclo completo (≈ 5 min)
| Min | Qué se muestra | Dónde |
|---|---|---|
| 0:00 | Arquitectura: Nano → puente → Mosquitto → backend; bridge a la Mac; salto LoRa | `docs/diagrama-arquitectura.png` |
| 0:45 | **Medir:** el Nano lee temperatura, humedad y presión; JSON por USB serie | `ssh kali@kali.local 'cat /dev/ttyACM0'` (Ctrl+C) |
| 1:15 | **Transmitir/guardar/mostrar:** n1 y n2 en el dashboard, líder = raspberry, gráfico de `temp_c` | dashboard |
| 2:00 | **Predecir:** la predicción y el origen (persistencia o modelo con su versión); workflow `entrenamiento` con los dos errores | dashboard + GitHub Actions |
| 2:45 | **Decidir y actuar:** calentar el sensor con la mano; el agente proyecta el cruce de 30 °C, publica `decision.json`, el LED rojo del Nano se enciende y queda el informe | `ssh kali@kali.local 'sudo systemctl start micro-agente'`; carpeta `Agente_eq01/informes/` |
| 4:00 | **Orden manual:** botón del dashboard con confirmación; manda 10 min sobre el agente | dashboard |

## Pruebas de caos (el docente elige el orden)
| # | Cómo provocarla | Qué mirar | Medido |
|---|---|---|---|
| 1 | Desenchufar el USB del Nano | n1 «sin_arduino» en el dashboard | 1 s |
| 2 | Cortar la alimentación de la Raspberry (líder) | el PC pasa a líder; el dashboard del PC sigue; el LED va a estado seguro | 12 s |
| 3 | `ssh kali@kali.local 'sudo systemctl stop mosquitto'`, esperar 40 s y `start` | cola en el puente; sin saltos de `seq` | 0 saltos |
| 4 | Apagar el hotspot / quitar internet a la Raspberry | medición y orden manual siguen; el agente cachea | continuo |
| 5 | `mosquitto_pub -u nodo -P <clave> -t micro/eq01/actuador/led_alerta/cmd -m '{}'`; luego una orden con `expira` pasado como `backend` | la primera no llega (ACL); la segunda se descarta | — |
| 6 | Calentar el sensor (mano o secador a distancia) | tendencia → decisión → LED → informe en Drive | ~10 min de anticipación |
| 7 | Invalidar `GEMINI_API_KEY` (poner una falsa) y lanzar el agente | «LLM no disponible: modo reglas» y decide igual | — |

Si la Raspberry cae en la prueba 2, el Nano pasa a estado seguro a los 60 s y recupera órdenes cuando vuelve su puente (el PC no puede alcanzar el actuador).

## Video de respaldo (≤ 5 min)
Grabar la pantalla (Cmd+Shift+5) siguiendo el «Ciclo completo» y las pruebas 1, 2 y 6, que son las que mejor se ven. Guardar el archivo fuera del repositorio y enlazarlo en el README.

**Guion automático:** `python tools/guion_video.py` muestra un título por escena y ejecuta los comandos en vivo (ciclo completo, orden manual,
pruebas 5, 7 y 1). Solo hay que pulsar ENTER una vez y grabar. Las acciones físicas (calentar el sensor, desconectar el USB) salen con cuenta regresiva.
`--ensayo` comprueba que todo responde sin cambiar nada; `--seco` imprime el plan; `--con-caos3` agrega el corte de Mosquitto (pide la clave sudo de la Raspberry,
que no se guarda). Dejar pasar ≥ 10 min desde cualquier orden manual y ≥ 5 min desde la última acción del agente antes de grabar. Duración ≈ 4 min 10 s más las acciones físicas.

## Riesgos conocidos
- La Raspberry 3 B+ reporta bajo voltaje: usar una fuente de 5 V ≥ 2,5 A.
- El hotspot del iPhone cambia las IP: usar los nombres `.local`; mantener el iPhone cerca y con el hotspot encendido.
- Dos corridas del agente dentro del mismo minuto se consideran repetidas (id determinista por minuto).
