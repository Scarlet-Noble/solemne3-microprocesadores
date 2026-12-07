# Para el equipo: estado de la entrega y qué falta

**Entrega:** 10-12-2026 · tag `v1.0` · demo y defensa de 15 min. Equipo `eq01`.

## Cómo revisarlo (en este orden)
1. [`README.md`](../README.md): arquitectura, tópicos, instalación por parte y herramientas de IA usadas.
2. [`docs/diagrama-arquitectura.svg`](diagrama-arquitectura.svg) (o `.png`): lo que está implementado; el cambio respecto de la mínima es que el PC recibe a n1 por LoRa como n2.
3. [`docs/ficha.md`](ficha.md): ficha del proyecto (borrador, falta la aprobación del docente).
4. [`docs/pruebas-caos.md`](pruebas-caos.md) y `docs/evidencia/`: las 7 pruebas de caos con tiempos medidos y sus logs.
5. [`docs/guion-demo.md`](guion-demo.md): el orden de la demostración y del video de respaldo.
6. Sin hardware: `bash tools/demo.sh` levanta todo simulado en un solo comando (http://localhost:8000, token `demo`).

## Informe (PDF ≤ 6 páginas) y presentación
Hay un **borrador de los dos** en `docs/informe.pdf` (3 páginas) y `docs/presentacion.pptx` (10 diapositivas). Se generan con:

```sh
pip install reportlab python-pptx
python tools/construir_entregables.py
```

El texto está en `tools/construir_entregables.py` (ficha, resultados de caos, respuestas de análisis, pendientes). Pueden **editarlo ahí y regenerar**, o rehacer los archivos a mano partiendo de esos borradores. Lo que conviene que revisen y mejoren:
- Las respuestas a las 7 preguntas de análisis (datos propios, sección 5 del informe): cada integrante debe poder defender las que tocan su rol.
- Capturas del dashboard y de las pruebas de caos (no hay capturas todavía, solo logs).
- El diseño de la presentación (hoy es sencillo) y el guion de lo que dirá cada integrante.

## Qué no depende del código
| Pendiente | Quién |
|---|---|
| Aprobación de la ficha por el docente | Equipo |
| Carpeta Drive `Agente_eq01/` compartida con el docente y Apps Script publicado (ver `agente/drive/README.md`); claves `DRIVE_ENDPOINT_URL/KEY` en los `.env` y en GitHub Secrets | Datos y agente |
| Dar acceso al docente al repositorio | Dueño del repo |
| Nombres de los integrantes y su GitHub en la tabla del README; commits de **todos** (rúbrica) | Todos |
| Video de respaldo ≤ 5 min (grabar pantalla siguiendo el guion) | Todos |
| Repetir **físicamente** las pruebas 1, 2 y 4 (se ensayaron por software) | Hardware / Redes |
| Fuente de 5 V ≥ 2,5 A para la Raspberry (reporta bajo voltaje) | Hardware |

## Cosas que no están en el repositorio (a propósito)
Las claves (`.env`, contraseñas de Mosquitto, `HF_TOKEN`) **no** están en git. El sistema real corre en la Raspberry y el Mac de quien armó el hardware: `ssh kali@kali.local` y `http://kali.local:8000`. Antes de la demo, `bash tools/chequeo_previo.sh` verifica que todo esté arriba.

## Estado del modelo
El entrenamiento con compuerta funciona, pero el modelo **no le gana a la persistencia** con los datos actuales (la temperatura casi no varió); por eso no hay `model.json` publicado. Detalle y números en `docs/evidencia/modelo.txt`. Si se quiere uno publicado, hay que variar la temperatura del sensor durante una hora o más y volver a lanzar el workflow `entrenamiento`.
