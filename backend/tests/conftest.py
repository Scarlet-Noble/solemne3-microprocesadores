"""Base temporal y MQTT desactivado: las pruebas no necesitan broker."""
import os
import tempfile

_dir = tempfile.mkdtemp(prefix="micro-pruebas-")
os.environ["DB_PATH"] = os.path.join(_dir, "pruebas.db")
os.environ["MODELO_PATH"] = os.path.join(_dir, "no-existe.json")
os.environ["MQTT_DESACTIVADO"] = "1"
os.environ["API_TOKEN"] = "token-de-prueba"
