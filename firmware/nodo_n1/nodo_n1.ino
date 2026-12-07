// Nodo n1: Arduino Nano 33 BLE Sense (sensores + actuador LED). Rol: Hardware y firmware.
//
// Salida por USB serie (una línea JSON por lectura válida):
//   {"nodo":"n1","seq":12,"lecturas":{"temp_c":24.6,"humedad_pct":41.5,"presion_kpa":101.3}}
// y el estado del actuador cuando cambia:
//   {"nodo":"n1","actuador":"encendido"}   (apagado | encendido | modo_seguro)
//
// Entrada por USB serie (el puente ya validó la orden de MQTT):
//   ORDEN,<id>,<accion>,<duracion_s>,<vence_en_s>      p. ej. ORDEN,eq07-20261201T1016,encender,120,295
//   LATIDO                                              latido del líder
//
// Reglas del enunciado:
//  - millis() en todo; sin delay().
//  - Descarta lecturas NaN o fuera del rango de la hoja de datos.
//  - Descarta órdenes vencidas (vence_en_s <= 0), repetidas (mismo id), con acción
//    desconocida o con duración sobre el máximo.
//  - Modo seguro: 60 s sin orden válida ni latido -> LED apagado (estado seguro de la
//    ficha), salvo la alerta local fija si temp_c supera TEMP_ALERTA_LOCAL_C.
#include <Arduino_HTS221.h>   // temperatura y humedad
#include <Arduino_LPS22HB.h>  // presión

const char *NODO = "n1";
const unsigned long PERIODO_MS = 2000;       // HTS221 y LPS22HB admiten >= 1 Hz
const unsigned long MODO_SEGURO_MS = 60000;  // 60 s sin orden válida ni latido
const long DURACION_MAX_S = 300;             // = actuador.duracion_max_s de proyecto.json
const float TEMP_ALERTA_LOCAL_C = 35.0;      // alerta fija del firmware en modo seguro

const int PIN_ALERTA = LEDR;                    // LED rojo del RGB integrado; activo en LOW

unsigned long ultimaLectura = 0;
unsigned long ultimoContacto = 0;
unsigned long apagarEn = 0;                  // millis() en que termina la acción (0 = sin acción)
unsigned long seq = 0;
bool modoSeguro = false;
bool htsOk = false, lpsOk = false;
float ultimaTemp = NAN;
String linea;
char ultimoId[40] = "";

void led(bool encendido) { digitalWrite(PIN_ALERTA, encendido ? LOW : HIGH); }

void publicarEstado(const char *estado) {
  Serial.print(F("{\"nodo\":\"")); Serial.print(NODO);
  Serial.print(F("\",\"actuador\":\"")); Serial.print(estado);
  Serial.println(F("\"}"));
}

// Estado seguro de la ficha: apagado; en modo seguro, alerta local fija si hace mucho calor.
void estadoSeguro() {
  led(modoSeguro && !isnan(ultimaTemp) && ultimaTemp > TEMP_ALERTA_LOCAL_C);
  apagarEn = 0;
}

bool valida(float v, float minimo, float maximo) { return !isnan(v) && v >= minimo && v <= maximo; }

// Parsea "ORDEN,<id>,<accion>,<duracion_s>,<vence_en_s>". Devuelve true si se aplicó.
bool aplicarOrden(const String &l) {
  if (!l.startsWith(F("ORDEN,"))) return false;
  int c1 = l.indexOf(',', 6), c2 = l.indexOf(',', c1 + 1), c3 = l.indexOf(',', c2 + 1);
  if (c1 < 0 || c2 < 0 || c3 < 0) return false;
  String id = l.substring(6, c1);
  String accion = l.substring(c1 + 1, c2);
  long duracion = l.substring(c2 + 1, c3).toInt();
  long venceEn = l.substring(c3 + 1).toInt();
  if (id.length() == 0 || id.length() >= (int)sizeof(ultimoId)) return false;
  if (venceEn <= 0) return false;                 // orden vencida
  if (id.equals(ultimoId)) return false;          // orden repetida
  unsigned long ahora = millis();
  if (accion == F("encender")) {
    if (duracion < 1 || duracion > DURACION_MAX_S) return false;
    led(true);
    apagarEn = ahora + (unsigned long)duracion * 1000UL;
    if (apagarEn == 0) apagarEn = 1;
    publicarEstado("encendido");
  } else if (accion == F("apagar")) {
    estadoSeguro();
    publicarEstado("apagado");
  } else {
    return false;                                 // acción fuera de la lista
  }
  id.toCharArray(ultimoId, sizeof(ultimoId));
  return true;
}

void leerYEnviar() {
  float t = htsOk ? HTS.readTemperature() : NAN;  // hoja de datos: -40..120 °C
  float h = htsOk ? HTS.readHumidity() : NAN;     // 0..100 %
  float p = lpsOk ? BARO.readPressure() : NAN;    // 26..126 kPa
  bool okT = valida(t, -40, 120), okH = valida(h, 0, 100), okP = valida(p, 26, 126);
  if (okT) ultimaTemp = t;
  if (!(okT || okH || okP)) return;
  Serial.print(F("{\"nodo\":\"")); Serial.print(NODO);
  Serial.print(F("\",\"seq\":")); Serial.print(++seq);
  Serial.print(F(",\"lecturas\":{"));
  bool primero = true;
  if (okT) { Serial.print(F("\"temp_c\":")); Serial.print(t, 1); primero = false; }
  if (okH) { if (!primero) Serial.print(','); Serial.print(F("\"humedad_pct\":")); Serial.print(h, 1); primero = false; }
  if (okP) { if (!primero) Serial.print(','); Serial.print(F("\"presion_kpa\":")); Serial.print(p, 2); }
  Serial.println(F("}}"));
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_ALERTA, OUTPUT);
  led(false);
  htsOk = HTS.begin();
  lpsOk = BARO.begin();
  ultimoContacto = millis();
}

void loop() {
  unsigned long ahora = millis();

  // 1. Órdenes y latidos por serie, sin bloquear.
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      if (linea == "LATIDO") ultimoContacto = ahora;
      else if (aplicarOrden(linea)) ultimoContacto = ahora;
      linea = "";
    } else if (linea.length() < 128) {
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
    estadoSeguro();
  }

  // 4. Telemetría.
  if (ahora - ultimaLectura >= PERIODO_MS) {
    ultimaLectura = ahora;
    leerYEnviar();
    if (modoSeguro) estadoSeguro();  // reevalúa la alerta local con la última temperatura
  }
}
