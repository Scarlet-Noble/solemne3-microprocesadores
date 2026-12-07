# Agente eq01

> Copia de referencia de `Agente_eq01/agente.md` en Drive. Actualicen los valores al aprobar la ficha.

## Objetivo
Vigilar la variable crítica del proyecto (`humedad_suelo_pct` en el ejemplo del invernadero) y
evitar que cruce el umbral de la ficha, accionando el actuador **antes** de que ocurra.

## Qué percibe
- Las lecturas recientes de los nodos (dataset en Hugging Face o el backend local).
- La predicción a 10 min del modelo publicado (`model.json`, solo si le ganó a la persistencia).
- Su memoria (`memoria.jsonl`): qué decidió antes y si acertó.

## Cómo decide (reglas, sin LLM)
1. Si la variable ya cruzó el umbral, o la tendencia de 30 min lo cruza en menos de 30 min,
   o el modelo predice cruzarlo → acción correctiva (`encender` la bomba) por la duración máxima.
2. Si volvió a lo normal después de una acción → `apagar` (estado seguro).
3. Si no hay riesgo → no hace nada, pero deja informe y memoria.

## Qué puede hacer (herramientas)
- Escribir `decision.json` (el puente del líder la valida contra `politicas.json` y la publica).
- Escribir un informe por corrida en `informes/` (id determinista: equipo + hora del último dato).
- Agregar una línea a `memoria.jsonl`.
- Enviar una alerta (Telegram), como máximo `alertas_por_hora`.
- Proponer cambios de umbral en el informe.

## Qué NO puede hacer
- Cambiar el firmware, los umbrales de un nodo, `agente.md` ni `politicas.json`.
- Superar `acciones_por_hora`, `min_entre_acciones_min` ni `duracion_max_s`.
- Pasar por encima de una orden manual (manda 10 min).

## Si algo falla
- Sin LLM → modo reglas (decide igual).
- Sin Drive → guarda en caché local y sincroniza en la próxima corrida.
- Sin orden vigente → el firmware deja el actuador en su estado seguro.
