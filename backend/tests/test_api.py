"""Pruebas de rutas (se ejecutan en GitHub Actions: .github/workflows/pruebas.yml)."""
from fastapi.testclient import TestClient

from backend.app.main import app

cliente = TestClient(app)


def test_salud():
    r = cliente.get("/api/salud")
    assert r.status_code == 200
    assert r.json()["backend"] == "ok"


def test_lecturas_responde_lista():
    r = cliente.get("/api/lecturas", params={"nodo": "n1"})
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_orden_manual_sin_token_rechazada():
    r = cliente.post("/api/actuador/bomba", json={"accion": "encender"})
    assert r.status_code == 401
