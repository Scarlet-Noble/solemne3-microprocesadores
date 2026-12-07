"""Imita el Apps Script del agente (agente/drive/apps_script.gs, misma API) para pruebas locales.

Uso:  python tools/drive_falso.py <carpeta> <clave>      → escucha en http://127.0.0.1:8099
      DRIVE_ENDPOINT_URL=http://127.0.0.1:8099 DRIVE_ENDPOINT_KEY=<clave> python agente/agente.py ...
Para la entrega se usa el Apps Script real; esto es solo para ensayar sin Drive.
"""
import json, re, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
RAIZ = Path(sys.argv[1]); CLAVE = sys.argv[2]
OK = re.compile(r"^(agente\.md|politicas\.json|memoria\.jsonl|decision\.json|informes/[A-Za-z0-9_.-]{1,80}\.md)$")
class H(BaseHTTPRequestHandler):
    def _r(self, o):
        b = json.dumps(o).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        if q.get("clave") != CLAVE: return self._r({"ok": False, "error": "clave inválida"})
        if not OK.match(q.get("archivo", "")): return self._r({"ok": False, "error": "archivo no permitido"})
        f = RAIZ / q["archivo"]
        self._r({"ok": True, "contenido": f.read_text()} if f.exists() else {"ok": False, "error": "no existe"})
    def do_POST(self):
        c = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if c.get("clave") != CLAVE: return self._r({"ok": False, "error": "clave inválida"})
        f = RAIZ / c["archivo"]; f.parent.mkdir(parents=True, exist_ok=True)
        if c.get("accion") == "agregar":
            prev = f.read_text() if f.exists() else ""
            if c.get("id") and f'"id": "{c["id"]}"' in prev: return self._r({"ok": True, "duplicado": True})
            f.write_text(prev + c["contenido"])
        else: f.write_text(c["contenido"])
        self._r({"ok": True})
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", 8099), H).serve_forever()
