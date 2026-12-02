# Ficha del proyecto — Equipo eqXX

> Se entrega **antes de construir** y el docente la aprueba. Al aprobarla, copien los valores a `proyecto.json`.
> Si el proyecto no tiene un actuador natural, usen un LED, buzzer o servo que represente la acción, justificándolo aquí.

| Campo | Qué se responde | Nuestro proyecto |
|---|---|---|
| Proyecto | Nombre y problema que resuelve | _TODO_ |
| Sensores | Qué mide cada nodo y con qué sensor | n1: _TODO_ · n2: _TODO_ |
| Variable crítica | La que predice el modelo y vigila el agente | _TODO_ |
| Horizonte | Cuánto adelante predice el modelo, y por qué | _TODO_ |
| Actuador | Qué acciona el agente | _TODO_ |
| Decisión del agente | Qué regla dispara la acción | _TODO_ |
| Estado seguro | Qué hace el actuador si se pierde la comunicación | _TODO_ |
| Límites | Acciones máximas por hora y tiempo mínimo entre acciones | _TODO_ |

**Aprobada por el docente:** ☐ fecha: ____

<details><summary>Ejemplo del enunciado (invernadero)</summary>

| Campo | Ejemplo |
|---|---|
| Proyecto | Invernadero que se seca los fines de semana |
| Sensores | n1 y n2: humedad del suelo (sensor capacitivo) y temperatura del aire (DHT11) |
| Variable crítica | Humedad del suelo |
| Horizonte | 10 min, lo que tarda en notarse un riego |
| Actuador | Bomba de riego de 5 V mediante relé |
| Decisión del agente | Regar si la proyección cruza el umbral en menos de 30 min |
| Estado seguro | Bomba apagada; riega solo bajo un umbral fijo en el firmware |
| Límites | 2 riegos por hora, con 15 min entre ellos |
</details>
