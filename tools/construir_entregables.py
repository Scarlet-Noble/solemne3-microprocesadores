#!/usr/bin/env python3
"""Genera docs/informe.pdf (<= 6 páginas) y docs/presentacion.pptx a partir del repositorio.

Requiere: pip install reportlab python-pptx   ·   Uso: python tools/construir_entregables.py
Los resultados de las pruebas de caos salen de docs/evidencia/; si existe modelo/model.json se
usan sus métricas reales, si no se declara que el modelo aún no se publicó.
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIAGRAMA = RAIZ / "docs" / "diagrama-arquitectura.png"
MODELO = RAIZ / "modelo" / "model.json"
EQ = json.loads((RAIZ / "proyecto.json").read_text())["equipo"]

def metricas_modelo():
    if MODELO.exists():
        m = json.loads(MODELO.read_text())
        x = m.get("metricas", {})
        return {"version": m.get("version"), "modelo": x.get("mae_modelo"), "pers": x.get("mae_persistencia"),
                "mejora": x.get("mejora_pct")}
    return None

MM = metricas_modelo()
if MM:
    Q3 = (f"Sí. La compuerta publicó el modelo (versión {MM['version']}): MAE del modelo {MM['modelo']} °C contra "
          f"{MM['pers']} °C de la persistencia en validación ({MM['mejora']} % de mejora). El puente lo descarga y valida "
          "versión, esquema y hash antes de usarlo.")
else:
    Q3 = ("No, con los datos disponibles. Se entrenó dos veces el 07-12 (horizonte de 10 min, 2 nodos): con 101 ejemplos el MAE del modelo fue 0,196 °C contra "
          "0,125 °C de la persistencia, y con 108 ejemplos 0,286 °C contra 0,112 °C. La compuerta no publicó model.json en ninguna y se mantiene la persistencia más "
          "tendencia lineal. En ~1,5 h la temperatura casi no varió (≈28 °C): suponer que no cambia ya es muy buena predicción y el ridge sobreajusta el ruido del sensor. "
          "Hace falta mayor rango de temperatura y más horas de datos; la compuerta evitó instalar un modelo peor.")

TITULO = "Solemne 3 — Microprocesadores: arquitectura IoT con agente"
SUB = f"Equipo {EQ} · Globo con enlace LoRa: alerta anticipada de temperatura alta"

FICHA = [
    ("Proyecto", "Globo con enlace LoRa: la carga se calienta al sol; se avisa antes de pasar el límite térmico"),
    ("Sensores", "Nano 33 BLE Sense (n1): temperatura y humedad (HTS221), presión (LPS22HB). n2 (PC): receptor LoRa de n1"),
    ("Variable crítica", "Temperatura del aire (temp_c)"),
    ("Horizonte", "10 min: tiempo para reaccionar antes de cruzar el umbral"),
    ("Actuador", "LED RGB integrado del Nano (representa la acción de protección)"),
    ("Decisión", "Encender el LED si la proyección de temp_c supera 30 °C en menos de 30 min"),
    ("Estado seguro", "LED apagado tras 60 s sin orden válida ni latido; alerta local fija si temp_c > 35 °C"),
    ("Límites", "4 acciones por hora, 5 min entre acciones, máximo 300 s encendido"),
]

CAOS = [
    ("1", "Desconectar el USB del Nano", "n1 fuera de línea en 1 s; vuelve 4 s tras reconectar", "caos1.txt"),
    ("2", "Líder (Raspberry) deja de funcionar", "El PC asume como líder en 12 s; la Raspberry lo recupera 7 s tras volver; nodo a modo seguro a los 60 s", "caos2.txt, modo-seguro.txt"),
    ("3", "Detener Mosquitto 40 s", "Cola de 9 mensajes reenviada al volver; 34 lecturas en ambos backends, 0 saltos de seq", "caos3.txt"),
    ("4", "Cortar internet (80 s)", "Medición continua (seq 2087→2123), orden manual desde el PC encendió el LED, exportación reintenta sin afectar", "caos4.txt"),
    ("5", "Orden sin permiso y orden vencida", "La ACL no entrega la orden de «nodo»; la vencida se descarta («orden vencida»)", "caos5.txt"),
    ("6", "Calentar el sensor", "Agente proyecta cruce en 10,2 min, decide «encender 120 s»; la orden llega al Nano y el LED se enciende", "caos6.txt"),
    ("7", "Clave del LLM inválida", "«LLM no disponible (HTTPError): modo reglas»; decide y deja informe igual", "caos7.txt"),
]

ANALISIS = [
    ("¿Qué aporta el agente frente a una regla fija en el Arduino?",
     "La regla fija del Nano solo reacciona cuando temp_c ya pasó 35 °C. El agente proyecta la tendencia (0,085 °C/min en la prueba 6) "
     "y actúa 10,2 min antes del cruce de 30 °C, deja un informe con el motivo y recuerda si acertó (memoria.jsonl: «acertó modelo (real 28.32)»). "
     "Además aplica los límites de la ficha y se puede auditar."),
    ("¿Qué acciones hace el agente sin un humano y por qué solo esas?",
     "Solo encender o apagar el LED, con duración máxima de 300 s, 4 acciones por hora y 5 min entre ellas (politicas.json). Es una acción reversible y "
     "de bajo riesgo. Nunca cambia firmware ni umbrales: los propone y el nodo los valida. Una orden manual manda 10 min sobre el agente."),
    ("¿El modelo le gana a la persistencia?", Q3),
    ("¿Por qué los nodos solo abren conexiones salientes?",
     "Un nodo que no escucha no tiene un puerto que atacar desde la red: el Nano solo habla por USB con su puente y el puente solo se conecta al broker. "
     "Toda orden se valida antes de aplicarse (esquema, id, vencimiento, acción permitida), y la prueba 5 mostró que una orden de un usuario sin permiso "
     "no llega y que una vencida se descarta."),
    ("¿Qué QoS en telemetría y órdenes, y qué pasa si se corta la red?",
     "QoS 1 en ambas. La telemetría pasa por una cola SQLite que solo se borra tras el PUBACK: en la prueba 3 se acumularon 9 mensajes y se reenviaron sin saltos de seq. "
     "Las órdenes llevan id y vencimiento, así que un reenvío no se aplica dos veces ni tarde. El salto LoRa es de mejor esfuerzo (sin reintentos); su pérdida se mide con un contador propio."),
    ("Según la hoja de datos, ¿cuándo discrepan dos lecturas y cuál se usa?",
     "HTS221: ±0,5 °C de temperatura (15–40 °C) y ±3,5 %HR de humedad; LPS22HB: ±0,1 hPa de presión. En este montaje n2 no es un sensor distinto sino la copia de n1 "
     "recibida por LoRa, por lo que solo difieren por el desfase de hasta 5 s del envío. El valor de referencia es el de n1 (origen); los de n2 sirven para medir el enlace."),
    ("¿Qué límite de un plan gratuito afectó al sistema?",
     "Los runners de GitHub Actions no alcanzan la red local, así que el agente en la nube lee el dataset exportado a Hugging Face cada 10 min (latencia de hasta 10 min). "
     "También el cuello de la Raspberry 3 B+ (905 MB de RAM, avisos de bajo voltaje) obliga a mantener el puente liviano y la cola local, y el modelo necesitó ≥100 ejemplos "
     "(más de 1,5 h de datos) antes de que la compuerta pudiera evaluarlo."),
]

PENDIENTES = [
    "Ficha: aprobación del docente y número de equipo definitivo (hoy eqXX).",
    "Agente con Google Drive real (Apps Script publicado y carpeta compartida con el docente); las pruebas se hicieron con el Drive falso.",
    "Pruebas 1, 2 y 4 se simularon por software desde la red; en la demo se repiten físicamente.",
    "n2 no tiene sensores propios: si cae la Raspberry también deja de recibir datos (con un segundo Arduino sería independiente).",
]

# ---------------------------------------------------------------- PDF
def informe():
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ss = getSampleStyleSheet()
    base = ParagraphStyle("b", parent=ss["Normal"], fontName="Helvetica", fontSize=9, leading=11.5)
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=17, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=3)
    peq = ParagraphStyle("p", parent=base, fontSize=8, leading=10)
    def tabla(filas, anchos, cab=None):
        data = ([[Paragraph(f"<b>{c}</b>", peq) for c in cab]] if cab else []) + [[Paragraph(str(c), peq) for c in f] for f in filas]
        t = Table(data, colWidths=anchos, repeatRows=1 if cab else 0)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7") if cab else colors.white),
                               ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        return t

    out = RAIZ / "docs" / "informe.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                            title=TITULO, author=f"Equipo {EQ}")
    W = A4[0] - 3.6 * cm
    e = [Paragraph(TITULO, h1), Paragraph(SUB, base), Spacer(1, 6)]
    e += [Paragraph("1. Proyecto y ficha", h2), tabla(FICHA, [3.2 * cm, W - 3.2 * cm])]
    e += [Paragraph("2. Arquitectura implementada", h2)]
    if DIAGRAMA.exists():
        e += [Image(str(DIAGRAMA), width=W, height=W * 658 / 1378)]
    e += [Spacer(1, 4), Paragraph(
        "Un solo Arduino (Nano 33 BLE Sense) conectado a la Raspberry Pi mide y controla el LED. El puente de la Raspberry lo publica en Mosquitto (QoS 1, cola local, Last Will) "
        "y reenvía la telemetría por un enlace LoRa punto a punto (LoRa-E5, 915 MHz, SF7) al PC, cuyo puente la publica como nodo n2. Ambos brokers se enlazan con un bridge sobre "
        "micro/eqXX/#; cada máquina corre su backend FastAPI con SQLite y el dashboard. El líder (Raspberry, latido cada 5 s, relevo a los 15 s) exporta el dataset a Hugging Face, "
        "descarga model.json y decision.json y los publica tras validarlos. <b>Cambio respecto de la mínima:</b> el PC no tiene Arduino; recibe a n1 por LoRa, lo que además permite medir la pérdida del enlace.", base)]
    e += [Paragraph("3. Implementación por componente", h2)]
    comp = [
        ("Firmware (n1)", "Nano 33 BLE Sense: lecturas cada 2 s con millis(), descarta NaN y valores fuera de rango, órdenes ORDEN,id,acción,duración,vence con descarte de vencidas, repetidas y duración sobre 300 s; modo seguro a los 60 s (medido: 60 s exactos)."),
        ("Redes y MQTT", "Mosquitto 2.0 (Raspberry) y 2.1 (Mac) con allow_anonymous false, usuarios por rol (nodo, backend, agente, lider, bridge), ACL de mínimo privilegio, persistencia, Last Will y bridge probado en ambos sentidos."),
        ("Clúster", "Elección por latido retenido; el respaldo asume en 12 s y la Raspberry recupera el liderazgo en 7 s. Cada máquina guarda su propia base."),
        ("Backend y frontend", "FastAPI + SQLite: /api/lecturas, /estado, /decisiones, /ordenes, /actuador/{nombre} (token), /stream (SSE), /salud. Dashboard sin CDNs con aviso de sistema degradado y orden manual con confirmación. Más de 40 pruebas automáticas en GitHub Actions."),
        ("Datos y modelo", "El líder exporta un CSV por máquina cada 10 min a Hugging Face; el workflow entrena un ridge en Python puro y solo publica model.json si su error de validación es menor que el de la persistencia."),
        ("Agente", "Reglas (sin LLM): observa → proyecta → decide → actúa → recuerda; decision.json e informes con id determinista, guardarraíles en politicas.json y modo reglas si falla el LLM."),
    ]
    e += [tabla(comp, [3.2 * cm, W - 3.2 * cm])]
    e += [Paragraph("4. Pruebas de caos (tiempos medidos el 07-12-2026)", h2),
          tabla(CAOS, [0.8 * cm, 4.2 * cm, W - 8.2 * cm, 3.2 * cm], ["#", "Falla provocada", "Resultado medido", "Evidencia (docs/evidencia/)"])]
    e += [Spacer(1, 3), Paragraph("Las pruebas 1, 2 y 4 se simularon por software (unbind USB, detener servicios, quitar la ruta por defecto); en la demostración se repiten físicamente.", peq)]
    e += [Paragraph("5. Preguntas de análisis", h2)]
    for i, (q, a) in enumerate(ANALISIS, 1):
        e += [Paragraph(f"<b>{i}. {q}</b>", base), Paragraph(a, base), Spacer(1, 3)]
    e += [Paragraph("6. Estado y pendientes", h2)] + [Paragraph("• " + p, base) for p in PENDIENTES]
    e += [Spacer(1, 4), Paragraph("Herramientas de IA usadas: Claude Code (Anthropic) para la base del repositorio, el software, el firmware del Nano, el salto LoRa y el registro de pruebas; cada integrante revisó y debe poder explicar su parte.", peq)]
    doc.build(e)
    from reportlab.lib.utils import ImageReader  # noqa: F401
    import subprocess
    try:
        paginas = int(subprocess.run(["mdls", "-name", "kMDItemNumberOfPages", "-raw", str(out)], capture_output=True, text=True).stdout.strip())
    except Exception:
        paginas = None
    print(f"docs/informe.pdf generado ({paginas if paginas else '?'} páginas)")

# ---------------------------------------------------------------- PPT
def presentacion():
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    p = Presentation(); p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
    azul = RGBColor(0x1F, 0x3A, 0x5F)
    def slide(titulo, lineas=None, imagen=None, tabla=None):
        s = p.slides.add_slide(p.slide_layouts[6])
        tb = s.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12), Inches(0.9)).text_frame
        tb.text = titulo; r = tb.paragraphs[0].runs[0]; r.font.size = Pt(32); r.font.bold = True; r.font.color.rgb = azul
        top = 1.4
        if imagen:
            s.shapes.add_picture(str(imagen), Inches(0.6), Inches(top), width=Inches(12.1)); top += 5.2
        if lineas:
            box = s.shapes.add_textbox(Inches(0.7), Inches(top), Inches(12), Inches(5.5)).text_frame; box.word_wrap = True
            for i, l in enumerate(lineas):
                par = box.paragraphs[0] if i == 0 else box.add_paragraph()
                par.text = "• " + l; par.font.size = Pt(20 if len(lineas) <= 3 else 15); par.space_after = Pt(8)
        if tabla:
            rows, cols = len(tabla), len(tabla[0])
            t = s.shapes.add_table(rows, cols, Inches(0.6), Inches(1.4), Inches(12.1), Inches(0.5 * rows)).table
            for i, fila in enumerate(tabla):
                for j, c in enumerate(fila):
                    t.cell(i, j).text = str(c)
                    for par in t.cell(i, j).text_frame.paragraphs:
                        par.font.size = Pt(13 if i else 14); par.font.bold = (i == 0)
            t.columns[0].width = Inches(0.6)
        return s
    s = slide(TITULO, [SUB, "Medir · Transmitir · Guardar y mostrar · Predecir · Decidir y actuar · Resistir"])
    slide("El proyecto y la ficha", [f"{k}: {v}" for k, v in FICHA[:6]])
    slide("Arquitectura implementada", imagen=DIAGRAMA if DIAGRAMA.exists() else None,
          lineas=["Cambio respecto de la mínima: un solo Arduino; el PC recibe a n1 por LoRa como n2"])
    slide("1 · Medir y 2 · Transmitir", ["Nano 33 BLE Sense: temperatura, humedad y presión cada 2 s (millis, descarta NaN y fuera de rango)",
          "Puente serie→MQTT: hora UTC, cola SQLite hasta el PUBACK, Last Will",
          "Mosquitto con ACL por rol, bridge Raspberry↔Mac y enlace LoRa 915 MHz entre los dos LoRa-E5"])
    slide("3 · Guardar y mostrar", ["FastAPI + SQLite en ambas máquinas; /api/estado, /lecturas, /decisiones, /stream, orden manual con token",
          "Dashboard en vivo con aviso de sistema degradado y botón de orden manual con confirmación", "Más de 40 pruebas automáticas en GitHub Actions"])
    slide("4 · Predecir", ["El líder exporta el dataset a Hugging Face cada 10 min", "GitHub Actions entrena un ridge y solo publica model.json si gana a la persistencia",
          (f"Resultado: MAE {MM['modelo']} vs {MM['pers']} (persistencia)" if MM else "Resultado (108 ejemplos): MAE modelo 0,286 vs persistencia 0,112 → la compuerta no lo publicó")])
    slide("5 · Decidir y actuar: el agente", ["Reglas sin LLM: observa → proyecta → decide → actúa → recuerda",
          "Prueba real: tendencia 0,085 °C/min, cruce en 10,2 min → «encender 120 s» → LED encendido",
          "Guardarraíles: 4 acciones/h, 5 min entre acciones, máximo 300 s; nunca toca firmware ni umbrales"])
    slide("6 · Resistir: pruebas de caos", tabla=[["#", "Falla", "Resultado medido"]] + [[a, b, c] for a, b, c, _ in CAOS])
    slide("Análisis", [q + " — " + a.split(". ")[0] + "." for q, a in ANALISIS[:4]])
    slide("Limitaciones y siguientes pasos", PENDIENTES)
    out = RAIZ / "docs" / "presentacion.pptx"; p.save(out); print(f"{out.relative_to(RAIZ)} generado ({len(p.slides)} diapositivas)")

if __name__ == "__main__":
    informe(); presentacion()
