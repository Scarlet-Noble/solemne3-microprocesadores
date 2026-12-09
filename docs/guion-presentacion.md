# Guion de la presentación (docs/presentacion.pptx · 13 diapositivas · ≈ 6 min 45 s)

Cada diapositiva dura 30-40 s (≈ 85-100 palabras a ritmo normal), salvo la portada, el índice y las referencias.
Las cifras salen de `docs/evidencia/` (pruebas del 2026-12-09, hardware real). Cada integrante debe poder explicar
cualquier diapositiva: la columna «Quién» se llena con el reparto del equipo (sugerencia por rol en la columna «Rol»).

| # | Diapositiva | Tiempo | Rol sugerido | Quién |
|---|---|---|---|---|
| 1 | Portada | 15 s | cualquiera | |
| 2 | Índice | 10 s | cualquiera | |
| 3 | Contexto y objetivos | 35 s | Datos y agente | |
| 4 | Componentes y variables | 35 s | Hardware y firmware | |
| 5 | Arquitectura implementada | 40 s | Redes y MQTT | |
| 6 | Medir y transmitir | 40 s | Hardware / Redes | |
| 7 | Guardar y mostrar | 35 s | Backend y Frontend | |
| 8 | Predecir | 40 s | Datos y agente | |
| 9 | Decidir y actuar | 40 s | Datos y agente | |
| 10 | Pruebas de caos 1-4 | 40 s | Redes y MQTT | |
| 11 | Pruebas de caos 5-7 | 35 s | Redes / Agente | |
| 12 | Discusión y conclusiones | 35 s | cualquiera | |
| 13 | Referencias | — (pasar a preguntas) | — | |

---

## 1 · Portada (15 s)
Buenos días, profesor Campusano. Somos el equipo eq01: Uriel Navarrete, Javier Farías, Javiera Morán, Guillermo Navarro, Gianella Catalán y Vicente Abarca.
Presentamos un globo con enlace LoRa que mide su temperatura, la predice a diez minutos y avisa antes de pasar un umbral térmico.

## 2 · Índice (10 s)
Seguimos el ciclo completo de la solemne: medir, transmitir, guardar y mostrar, predecir, decidir y actuar, y resistir las pruebas de caos.

## 3 · Contexto y objetivos (35 s)
El problema: la electrónica que lleva el globo se calienta al sol y necesita un aviso antes de llegar a su límite térmico.
El objetivo es monitorear temperatura, humedad y presión, y anticipar el riesgo con diez minutos de horizonte.
Una aclaración de alcance: no hay un actuador natural en un globo, así que el LED del Nano representa la acción de protección; no enfría nada.
Y lo validamos solo con nuestro montaje y con los ensayos documentados en el repositorio.

## 4 · Componentes y variables (35 s)
El nodo es un Arduino Nano 33 BLE Sense: el HTS221 mide temperatura y humedad, el LPS22HB mide presión, y su LED RGB es el actuador.
Está conectado por USB a una Raspberry Pi 3 B+. Un segundo módulo LoRa-E5 en el PC recibe lo que envía el de la Raspberry, a 915 megahercios.
Hay que decirlo claro: tenemos un solo origen físico de medición. El segundo nodo, n2, es una copia de n1 que llega por LoRa.

## 5 · Arquitectura implementada (40 s)
El Nano envía JSON por USB serie al puente de la Raspberry, que le agrega la hora y lo publica en Mosquitto. El backend lo guarda en SQLite y el dashboard lo muestra.
Los dos Mosquitto, el de la Raspberry y el del PC, están unidos por un bridge para el árbol micro/eq01.
El PC publica la copia LoRa como n2. En la nube, el líder exporta el dataset a Hugging Face, GitHub Actions entrena el modelo y el agente se define en Google Drive.
Tenemos respaldo de servicios entre las dos máquinas, pero no un segundo sensor independiente.

## 6 · Medir y transmitir (40 s)
El firmware lee una vez cada dos segundos y usa millis, sin delay largos, para leer, enviar y atender órdenes a la vez. Descarta lecturas con NaN o fuera del rango de la hoja de datos.
La telemetría viaja con calidad de servicio uno: el puente la guarda en una cola local SQLite hasta que el broker confirma.
En seguridad, Mosquitto no admite conexiones anónimas y cada rol tiene su usuario con mínimo privilegio. Las órdenes se validan por identificador, acción y vencimiento.
En la prueba cinco, una orden del usuario nodo fue rechazada por la ACL.

## 7 · Guardar y mostrar (35 s)
Cada máquina corre su propio backend FastAPI con su base SQLite, así que si una cae, la otra conserva los datos.
El dashboard muestra lecturas, nodos en línea, líder, predicción, actuador y última decisión, y se actualiza en tiempo real con eventos del servidor.
La Raspberry es líder con un latido cada cinco segundos; si el PC no lo ve durante quince, asume. Cuando apagamos la Raspberry, lo hizo en dieciséis segundos.
Tenemos 42 pruebas automáticas en integración continua.

## 8 · Predecir (40 s)
Entrenamos una regresión Ridge a diez minutos. La regla es que solo se publica como model.json si su error es menor que el de la persistencia, o sea, suponer que la temperatura no cambia.
En ninguna de las cinco corridas lo logró. En la última, con 287 ejemplos, el modelo tuvo un error de 0,1546 grados y la persistencia, 0,1502.
La razón es que la temperatura casi no varió durante la captura, y entonces la persistencia es muy difícil de vencer.
La compuerta cumplió su función: no instaló un modelo peor, y el sistema sigue con persistencia.

## 9 · Decidir y actuar (40 s)
El agente decide con reglas, sin modelo de lenguaje: observa, proyecta la tendencia, decide, actúa y recuerda si acertó.
En el ensayo térmico, con 29,57 grados y una tendencia de 0,124 por minuto, proyectó el cruce de 30 grados en tres minutos y medio y decidió encender.
Las dos primeras órdenes chocaron con una orden manual vigente, que manda diez minutos sobre el agente; la aceptada llegó a 37,9 grados y encendió el LED.
Sus guardarraíles son los de la ficha: cuatro acciones por hora, cinco minutos entre acciones y trescientos segundos como máximo. El informe quedó en Drive.

## 10 · Pruebas de caos 1 a 4 (40 s)
Todas con hardware real. Uno: al desconectar el USB del Nano, n1 sale de línea en 1,3 segundos y se recupera en 2,8. n2 también cae, porque depende de n1.
Dos: al apagar la Raspberry, el PC asume como líder en 16 segundos y el dashboard sigue disponible; ella recupera el rol en un minuto.
Tres: con Mosquitto detenido 42 segundos, la cola llegó a 21 mensajes y se reenvió sin saltos: 49 lecturas consecutivas.
Cuatro: sin internet, la medición, la orden manual y el agente siguieron con caché, y Drive se sincronizó al volver.

## 11 · Pruebas de caos 5 a 7 (35 s)
Cinco: el broker rechazó por ACL la orden del usuario sin permiso, y el puente descartó la orden vencida. El LED no se movió.
Seis: al calentar el sensor, el agente detectó la tendencia, el puente aceptó la orden y el LED se encendió, con el informe en Drive.
Siete: con una clave de Gemini inválida, el agente avisa «modo reglas» y decide igual.
Además, el modo seguro del firmware apaga el actuador a los sesenta segundos sin orden ni latido.

## 12 · Discusión y conclusiones (35 s)
Logramos el ciclo completo con hardware real: medir, transmitir, mostrar, decidir y actuar, y recuperarnos de siete fallas sin reiniciar a mano.
Las limitaciones son claras: una sola fuente sensorial, así que n2 cae junto con n1; el modelo no supera a la persistencia; y no hicimos Telegram ni TLS.
Detectamos dos mejoras: que una orden manual vencida no dé prioridad, y que las decisiones rechazadas no cuenten como acciones del agente.
El siguiente paso es una segunda fuente sensorial independiente. Muchas gracias; quedamos atentos a sus preguntas.

## 13 · Referencias
No se lee. Dejarla en pantalla durante las preguntas.

---

## Si preguntan (respuestas cortas, con datos propios)
- **¿Qué aporta el agente frente a una regla fija en el Arduino?** La regla del firmware solo reacciona sobre 35 °C. El agente proyecta la tendencia y avisa antes de 30 °C, con guardarraíles, memoria e informe.
- **¿Qué puede hacer sin un humano?** Solo encender o apagar el LED, con límites de la ficha. No cambia firmware ni umbrales; solo los propone.
- **¿Por qué los nodos solo abren conexiones salientes?** Para no exponer puertos a ataques desde la red; el Nano ni siquiera tiene red (USB serie).
- **¿Qué QoS usaron?** QoS 1 en telemetría y órdenes: entrega al menos una vez; hay duplicados posibles, y el backend los identifica por id. LoRa es de mejor esfuerzo.
- **¿Qué pasa si el latido se pierde 20 s y vuelve?** El PC asume a los 15 s; al volver el latido de la Raspberry (prioridad 1) recupera el rol. En la prueba 2 tardó ≈1 min tras arrancar. No usamos quórum, así que puede haber liderazgo simultáneo breve.
- **¿Dónde se descarta una orden vencida?** En el puente (`comun/validacion.py`, «orden vencida») y en el firmware (`nodo_n1.ino`, `if (venceEn <= 0) return false`).
- **¿Qué línea de la ACL impide que el agente lea la telemetría?** En `broker/acl`, `user agente` solo tiene `topic write` sobre `actuador/+/cmd` y `agente/decision`; no tiene `read`.
- **Si el agente propone accionar cada minuto, ¿qué lo detiene?** `politicas.json`: 4 acciones por hora y 5 minutos mínimos entre acciones (`validar_limites` en `comun/validacion.py`).
- **Discrepancia entre lecturas:** el HTS221 declara ±0,5 °C (15-40 °C); con dos sensores independientes, ~1 °C marcaría discrepancia. Aquí n2 es copia de n1, así que no hay comparación real.
- **Límite de un plan gratuito:** las cuentas de servicio no tienen cuota en Drive; usamos un Apps Script publicado como endpoint con clave.
