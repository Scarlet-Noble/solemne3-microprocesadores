# Ficha del proyecto — Equipo eq01 (borrador)

> Se entrega **antes de construir** y el docente la aprueba. Al aprobarla, copien los valores a `proyecto.json`.
> Si el proyecto no tiene un actuador natural, usen un LED, buzzer o servo que represente la acción, justificándolo aquí.

| Campo | Qué se responde | Nuestro proyecto |
|---|---|---|
| Proyecto | Nombre y problema que resuelve | Globo con enlace LoRa: la carga se calienta al sol y el electrónico necesita aviso antes de pasar el límite térmico |
| Sensores | Qué mide cada nodo y con qué sensor | n1 (Arduino Nano 33 BLE Sense en la Raspberry): temperatura y humedad (HTS221) y presión (LPS22HB). n2 (PC): receptor LoRa-E5 que recibe a n1 por el enlace punto a punto de 915 MHz |
| Variable crítica | La que predice el modelo y vigila el agente | Temperatura (`temp_c`) |
| Horizonte | Cuánto adelante predice el modelo, y por qué | 10 min: da tiempo a reaccionar antes de que la temperatura cruce el umbral |
| Actuador | Qué acciona el agente | LED RGB integrado del Nano 33 (alerta visible). No hay actuador natural: el LED representa la acción de protección (p. ej. activar ventilación o abortar) |
| Decisión del agente | Qué regla dispara la acción | Encender el LED de alerta si la proyección de `temp_c` supera 30 °C en menos de 30 min |
| Estado seguro | Qué hace el actuador si se pierde la comunicación | LED apagado tras 60 s sin orden válida ni latido; el firmware conserva una alerta local fija si `temp_c` > 35 °C |
| Límites | Acciones máximas por hora y tiempo mínimo entre acciones | 4 acciones por hora, con 5 min entre ellas; máximo 300 s encendido |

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
