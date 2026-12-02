"""Entrena el modelo de la variable crítica con compuerta contra la persistencia. Rol: Datos y agente.

Corre en GitHub Actions (.github/workflows/entrenamiento.yml). Pasos:
  1. Descargar el dataset del equipo desde Hugging Face (HF_DATASET_REPO).
  2. Armar pares (historia -> valor a horizonte_min de proyecto.json).
  3. Separar entrenamiento / validación en orden temporal (sin mezclar).
  4. Error de la persistencia: predecir que la variable no cambia.
  5. Entrenar el modelo (p. ej. regresión lineal sobre los últimos valores).
  6. COMPUERTA: solo si error_modelo < error_persistencia se escribe model.json
     con version, esquema, coeficientes y hash. Imprimir ambos errores en el log
     (es la evidencia que se revisa).
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PROYECTO = json.loads((RAIZ / "proyecto.json").read_text(encoding="utf-8"))


def mae(reales: list[float], predichos: list[float]) -> float:
    return sum(abs(a - b) for a, b in zip(reales, predichos)) / max(len(reales), 1)


def error_persistencia(serie: list[float], pasos: int) -> float:
    """Error de suponer que el valor dentro de `pasos` muestras es el actual."""
    return mae(serie[pasos:], serie[:-pasos] if pasos else serie)


def main() -> None:
    # TODO(datos): cargar dataset, entrenar, comparar con error_persistencia y aplicar la compuerta.
    raise SystemExit("entrenar.py: esqueleto — falta implementar (ver docstring)")


if __name__ == "__main__":
    main()
