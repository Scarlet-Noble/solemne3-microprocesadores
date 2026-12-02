// Nodo n1 (sensores) — esqueleto. Rol: Hardware y firmware.
// Envía una línea JSON por USB serie por cada lectura válida:
//   {"nodo":"n1","seq":12,"lecturas":{"humedad_suelo_pct":41.5,"temp_aire_c":24.6}}
// El puente agrega "ts" (el Arduino no tiene reloj).
// Reglas del enunciado: bucle con millis() sin delay() largos; descartar NaN
// y valores fuera del rango de la hoja de datos; leer a la frecuencia que el
// sensor permite (DHT11: máx. 1 lectura por segundo).

const char *NODO = "n1";
const unsigned long PERIODO_MS = 2000;  // TODO: según la hoja de datos de sus sensores

unsigned long ultimaLectura = 0;
unsigned long seq = 0;

// TODO: reemplazar por la lectura real de sus sensores (ver docs/ficha.md).
float leerHumedadSuelo() { return analogRead(A0) * 100.0 / 1023.0; }
float leerTemperatura() { return NAN; }  // TODO: DHT11 u otro

// Rango válido según la hoja de datos de cada sensor.
bool valida(float v, float minimo, float maximo) { return !isnan(v) && v >= minimo && v <= maximo; }

void setup() {
  Serial.begin(115200);
}

void loop() {
  unsigned long ahora = millis();
  if (ahora - ultimaLectura >= PERIODO_MS) {
    ultimaLectura = ahora;
    float hum = leerHumedadSuelo();
    float temp = leerTemperatura();
    bool okHum = valida(hum, 0, 100);
    bool okTemp = valida(temp, 0, 50);
    if (okHum || okTemp) {
      Serial.print(F("{\"nodo\":\""));
      Serial.print(NODO);
      Serial.print(F("\",\"seq\":"));
      Serial.print(++seq);
      Serial.print(F(",\"lecturas\":{"));
      bool primero = true;
      if (okHum) { Serial.print(F("\"humedad_suelo_pct\":")); Serial.print(hum, 1); primero = false; }
      if (okTemp) { if (!primero) Serial.print(','); Serial.print(F("\"temp_aire_c\":")); Serial.print(temp, 1); }
      Serial.println(F("}}"));
    }
  }
  // Nada bloqueante aquí: otras tareas periódicas van con su propio temporizador millis().
}
