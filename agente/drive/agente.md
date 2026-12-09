# Agente eq01

> Copia de referencia de `Agente_eq01/agente.md` en Drive. Valores de la ficha aprobada (docs/ficha.md).

## Objetivo
Proyecto: globo con enlace LoRa. La carga se calienta al sol y la electrónica necesita aviso antes
de pasar su límite térmico. El agente vigila la temperatura (`temp_c`) y evita que cruce 30 °C sin
aviso, accionando el actuador **antes** de que ocurra.

## Qué percibe
- Las lecturas recientes de los nodos (dataset en Hugging Face o el backend local).
- La predicción a 10 min del modelo publicado (`model.json`, solo si le ganó a la persistencia).
- Su memoria (`memoria.jsonl`): qué decidió antes y si acertó.

## Cómo decide (reglas, sin LLM)
1. Si `temp_c` ya superó 30 °C, o la tendencia de 30 min la proyecta sobre 30 °C en menos de 30 min,
   o el modelo predice cruzarlo → acción correctiva (`encender` el LED de alerta del Nano 33) por la
   duración máxima (300 s).
2. Si la temperatura volvió bajo el umbral después de una acción → `apagar` (estado seguro).
3. Si no hay riesgo → no hace nada, pero deja informe y memoria.

## Qué puede hacer (herramientas)
- Escribir `decision.json` (el puente del líder la valida contra `politicas.json` y la publica).
- Escribir un informe por corrida en `informes/` (id determinista: equipo + hora del último dato).
- Agregar una línea a `memoria.jsonl`.
- Enviar una alerta (Telegram), como máximo `alertas_por_hora`.
- Proponer cambios de umbral en el informe.

## Límites (ficha)
- Máximo 4 acciones por hora, con 5 min como mínimo entre ellas, y 300 s encendido por acción.
- El LED representa la acción de protección (no hay actuador natural en un globo).

## Qué NO puede hacer
- Cambiar el firmware, los umbrales de un nodo, `agente.md` ni `politicas.json`.
- Superar `acciones_por_hora`, `min_entre_acciones_min` ni `duracion_max_s`.
- Pasar por encima de una orden manual (manda 10 min).

## Si algo falla
- Sin LLM → modo reglas (decide igual).
- Sin Drive → guarda en caché local y sincroniza en la próxima corrida.
- Sin orden vigente → el firmware deja el actuador en su estado seguro.
