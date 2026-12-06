// Nodo n2 (sensores + actuador) — esqueleto. Rol: Hardware y firmware.
// Además de enviar telemetría como n1, recibe por serie una línea por orden.
// El puente (puente/puente.py) ya validó la orden JSON publicada en MQTT
//   {"id":"eq07-20261201T1016","actuador":"bomba","accion":"encender","duracion_s":120,
//    "origen":"agente","expira":"2026-12-01T10:21:00Z"}
// y se la envía al Arduino en formato compacto (el Arduino no tiene reloj, así
// que en vez de "expira" recibe los segundos que le quedan):
//   ORDEN,<id>,<accion>,<duracion_s>,<vence_en_s>
//   ORDEN,eq07-20261201T1016,encender,120,295
// y latidos del líder ("LATIDO"). Reglas del enunciado:
//  - Modo seguro local: si no llega una orden válida ni un latido en 60 s,
//    el actuador pasa al estado seguro de la ficha.
//  - Descartar órdenes vencidas (vence_en_s = 0) o repetidas (mismo id).
//  - Nunca acepta cambios de firmware ni de umbrales: solo órdenes de la lista.

const char *NODO = "n2";
const int PIN_ACTUADOR = 7;                 // TODO: pin del relé / LED / servo
const unsigned long PERIODO_MS = 2000;      // TODO: según la hoja de datos
const unsigned long MODO_SEGURO_MS = 60000; // 60 s sin orden válida ni latido
const long DURACION_MAX_S = 120;            // = actuador.duracion_max_s de proyecto.json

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

// Parsea "ORDEN,<id>,<accion>,<duracion_s>,<vence_en_s>" y valida acción,
// duración máxima, vencimiento e id repetido. Devuelve true si se aplicó.
bool aplicarOrden(const String &l) {
  if (!l.startsWith(F("ORDEN,"))) return false;
  int c1 = l.indexOf(',', 6), c2 = l.indexOf(',', c1 + 1), c3 = l.indexOf(',', c2 + 1);
  if (c1 < 0 || c2 < 0 || c3 < 0) return false;
  String id = l.substring(6, c1);
  String accion = l.substring(c1 + 1, c2);
  long duracion = l.substring(c2 + 1, c3).toInt();
  long venceEn = l.substring(c3 + 1).toInt();
  if (id.length() == 0 || id.length() >= (int)sizeof(ultimoId)) return false;
  if (venceEn <= 0) return false;                    // orden vencida
  if (id.equals(ultimoId)) return false;             // orden repetida
  unsigned long ahora = millis();
  if (accion == F("encender")) {
    if (duracion < 1 || duracion > DURACION_MAX_S) return false;
    digitalWrite(PIN_ACTUADOR, HIGH);
    apagarEn = ahora + (unsigned long)duracion * 1000UL;
    if (apagarEn == 0) apagarEn = 1;
    publicarEstado("encendido");
  } else if (accion == F("apagar")) {
    estadoSeguro();
    publicarEstado("apagado");
  } else {
    return false;                                    // acción fuera de la lista
  }
  id.toCharArray(ultimoId, sizeof(ultimoId));
  return true;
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
