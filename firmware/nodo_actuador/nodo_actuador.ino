// Nodo n2 (sensores + actuador) — esqueleto. Rol: Hardware y firmware.
// Además de enviar telemetría como n1, recibe órdenes por serie (una línea JSON):
//   {"id":"eq07-20261201T1016","actuador":"bomba","accion":"encender","duracion_s":120,
//    "origen":"agente","expira":"2026-12-01T10:21:00Z"}
// y latidos del líder ("LATIDO"). Reglas del enunciado:
//  - Modo seguro local: si no llega una orden válida ni un latido en 60 s,
//    el actuador pasa al estado seguro de la ficha.
//  - Descartar órdenes vencidas o repetidas (mismo id). Como el Arduino no
//    tiene reloj, el puente le envía junto a la orden los segundos que le
//    quedan (TODO: definir el formato, p. ej. campo "vence_en_s").
//  - Nunca acepta cambios de firmware ni de umbrales: solo órdenes de la lista.

const char *NODO = "n2";
const int PIN_ACTUADOR = 7;                 // TODO: pin del relé / LED / servo
const unsigned long PERIODO_MS = 2000;      // TODO: según la hoja de datos
const unsigned long MODO_SEGURO_MS = 60000; // 60 s sin orden válida ni latido

unsigned long ultimaLectura = 0;
unsigned long ultimoContacto = 0;
unsigned long apagarEn = 0;                  // millis() en que termina la acción (0 = sin acción)
unsigned long seq = 0;
bool modoSeguro = false;
String linea;
char ultimoId[40] = "";

void estadoSeguro() {
  digitalWrite(PIN_ACTUADOR, LOW);  // TODO: estado seguro definido en la ficha
  apagarEn = 0;
}

void publicarEstado(const char *estado) {
  Serial.print(F("{\"nodo\":\""));
  Serial.print(NODO);
  Serial.print(F("\",\"actuador\":\""));
  Serial.print(estado);
  Serial.println(F("\"}"));
}

// TODO: parsear la orden (ArduinoJson o a mano), validar actuador, acción,
// duración máxima, vencimiento e id repetido. Devuelve true si se aplicó.
bool aplicarOrden(const String &json) {
  (void)json;
  return false;
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_ACTUADOR, OUTPUT);
  estadoSeguro();
  ultimoContacto = millis();
}

void loop() {
  unsigned long ahora = millis();

  // 1. Órdenes y latidos por serie, sin bloquear.
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n') {
      if (linea == "LATIDO") {
        ultimoContacto = ahora;
      } else if (aplicarOrden(linea)) {
        ultimoContacto = ahora;
      }
      linea = "";
    } else if (linea.length() < 256) {
      linea += c;
    }
  }

  // 2. Fin de una acción con duración.
  if (apagarEn && (long)(ahora - apagarEn) >= 0) {
    estadoSeguro();
    publicarEstado("apagado");
  }

  // 3. Modo seguro local.
  bool sinContacto = ahora - ultimoContacto >= MODO_SEGURO_MS;
  if (sinContacto && !modoSeguro) {
    modoSeguro = true;
    estadoSeguro();
    publicarEstado("modo_seguro");
  } else if (!sinContacto && modoSeguro) {
    modoSeguro = false;
  }

  // 4. Telemetría (igual que nodo_sensores; TODO: sensores reales).
  if (ahora - ultimaLectura >= PERIODO_MS) {
    ultimaLectura = ahora;
    float hum = analogRead(A0) * 100.0 / 1023.0;
    if (!isnan(hum) && hum >= 0 && hum <= 100) {
      Serial.print(F("{\"nodo\":\""));
      Serial.print(NODO);
      Serial.print(F("\",\"seq\":"));
      Serial.print(++seq);
      Serial.print(F(",\"lecturas\":{\"humedad_suelo_pct\":"));
      Serial.print(hum, 1);
      Serial.println(F("}}"));
    }
  }
}
