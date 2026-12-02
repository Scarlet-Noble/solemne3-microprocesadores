"""Agente del proyecto (reglas, sin LLM obligatorio). Rol: Datos y agente.

Se define y recuerda en Google Drive (carpeta Agente_eqXX/: agente.md,
politicas.json, memoria.jsonl, informes/). Corre en GitHub Actions
(workflow_dispatch) o en el PC. Ciclo:
  1. Observar: dataset reciente + predicción de model.json.
  2. Proyectar la tendencia de la variable crítica.
  3. Decidir con reglas (proyecto.json -> decision): ¿cruza el umbral antes de anticipacion_min?
  4. Respetar los guardarraíles de politicas.json (acciones permitidas,
     acciones/hora, minutos entre acciones, alertas/hora).
  5. Actuar: escribir decision.json en su carpeta de Drive (vía el Apps Script
     con clave, DRIVE_ENDPOINT_URL / DRIVE_ENDPOINT_KEY). El puente del líder la
     descarga, la valida y publica la orden.
  6. Avisar, dejar un informe con id determinista (equipo + hora) y anotar en
     memoria.jsonl si la decisión anterior acertó.
  Sin internet: guardar en caché y sincronizar después (prueba de caos 4).
  LLM opcional (Gemini/Ollama) solo para redactar el informe; si la clave
  falla, seguir en modo reglas (prueba de caos 7).
  Nunca cambia firmware ni umbrales de un nodo: solo los propone.
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PROYECTO = json.loads((RAIZ / "proyecto.json").read_text(encoding="utf-8"))
POLITICAS = json.loads((Path(__file__).parent / "politicas.json").read_text(encoding="utf-8"))


def main() -> None:
    # TODO(agente): implementar el ciclo descrito arriba.
    raise SystemExit("agente.py: esqueleto — falta implementar (ver docstring)")


if __name__ == "__main__":
    main()
