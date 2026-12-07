import json

from puente import lora

LINEA = '{"nodo":"n1","seq":5,"lecturas":{"temp_c":28.0,"humedad_pct":48.0,"presion_kpa":94.48}}'


def test_extraer_rx_y_decodificar():
    rx = f'+TEST: RX "{LINEA.encode().hex().upper()}"'
    assert lora.hex_a_json(lora.extraer_rx(rx))["lecturas"]["temp_c"] == 28.0
    assert lora.extraer_rx("+TEST: LEN:88, RSSI:-45") is None
    assert lora.hex_a_json("ZZ") is None
    assert lora.hex_a_json(b'{"x":1}'.hex()) is None  # sin lecturas


class E5Falso:
    def __init__(self, lineas):
        self.lineas = list(lineas)

    def linea(self):
        return self.lineas.pop(0) if self.lineas else None


def rx_con(lineas):
    s = lora.SerieLoRaRx.__new__(lora.SerieLoRaRx)
    s.nodo, s.e5, s.seq, s.seq_origen, s.perdidos = "n2", E5Falso(lineas), 0, None, 0
    return s


def paquete(ls):
    msg = json.loads(LINEA)
    msg["ls"] = ls
    return f'+TEST: RX "{json.dumps(msg).encode().hex()}"'


def test_rx_reescribe_nodo_y_mide_perdida():
    s = rx_con([paquete(1), "+TEST: LEN:88", paquete(2), paquete(5)])
    crudas = [s.readline() for _ in range(4)]
    assert crudas[1] == b""                             # línea que no es paquete
    recibidos = [json.loads(c) for c in crudas if c]
    assert [m["nodo"] for m in recibidos] == ["n2"] * 3
    assert [m["seq"] for m in recibidos] == [1, 2, 3]  # seq propia, sin saltos
    assert s.perdidos == 2                              # faltaron 3 y 4 de origen
