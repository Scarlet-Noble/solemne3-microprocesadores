# Google Drive del agente

Carpeta `Agente_eqXX/` en Drive (compartida con el docente como **lector**):

```
Agente_eqXX/
├── agente.md        descripción del proyecto y la decisión de la ficha
├── politicas.json   guardarraíles (la copia de referencia está en agente/politicas.json)
├── memoria.jsonl    una línea por decisión: qué decidió, qué pasó, si acertó
├── decision.json    última decisión (la descarga el puente del líder)
└── informes/        un informe por decisión, id determinista: eqXX-YYYYMMDDTHHMM
```

El agente escribe a través de un **Apps Script publicado como aplicación web** con una clave
(una cuenta de servicio no tiene cuota en "Mi unidad"). El código del Apps Script está en
[`apps_script.gs`](apps_script.gs) (instrucciones de instalación dentro) y la URL/clave van en los secretos
`DRIVE_ENDPOINT_URL` / `DRIVE_ENDPOINT_KEY`. El script solo acepta los archivos de la lista de arriba, y
rechaza que el agente modifique `agente.md` o `politicas.json` (las cambia una persona).

Para ensayar sin Drive: `python tools/drive_falso.py <carpeta> <clave>` (misma API).
