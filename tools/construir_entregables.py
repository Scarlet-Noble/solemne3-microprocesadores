#!/usr/bin/env python3
"""Genera docs/informe.pdf (máximo 6 páginas) y docs/presentacion.pptx.

Basado en el generador original del equipo eq01. Revisión documental local.
Requiere: pip install reportlab python-pptx pypdf
Uso: python tools/construir_entregables.py
No conecta al hardware, GitHub, MQTT ni a servicios externos.
Los registros históricos se transcriben de las fuentes indicadas; no se simulan mediciones.
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIAGRAMA = RAIZ / "docs" / "diagrama-arquitectura.png"
MONTAJE = RAIZ / "docs" / "montaje.jpg"
MODELO = RAIZ / "modelo" / "model.json"
PROYECTO = json.loads((RAIZ / "proyecto.json").read_text(encoding="utf-8"))
EQ = PROYECTO["equipo"]
TITULO = "Solemne 3: arquitectura IoT con agente"
SUB = "Globo con enlace LoRa y alerta térmica anticipada"
INTEGRANTES = ["Uriel Navarrete", "Javier Farías", "Javiera Morán", "Guillermo Navarro", "Vicente Abarca", "Gianella Catalán"]
RECURSOS = RAIZ / "docs" / "recursos_unab"
# Fechas de las corridas se conservan en CORRIDAS para trazabilidad interna.
REPO = "https://github.com/Scarlet-Noble/solemne3-microprocesadores"
COMMIT = "v1.0"
CI_RUN = "48418462147"  # pruebas.yml en main: 42 pruebas aprobadas y firmware compilado
ROJO = "A6192E"
OSCURO = "222222"
GRIS = "555555"
CLARO = "F4F4F4"

# Datos históricos: resultados de entrenamiento, no recálculos ni datos sintéticos.
CORRIDAS = [
    ("07-12", 101, 0.1960, 0.1246, "docs/evidencia/modelo.txt"),
    ("07-12", 108, 0.2855, 0.1117, "docs/evidencia/modelo.txt"),
    ("07-12", 122, 0.1376, 0.1081, "47887030380"),
    ("08-12", 287, 0.1546, 0.1502, "48000574097"),
    ("08-12", 287, 0.1546, 0.1502, "48136558157"),
    ("09-12", 287, 0.1546, 0.1502, "48225682687"),
    ("09-12", 287, 0.1546, 0.1502, "48366437926"),
]
RUNS = [r for *_, r in CORRIDAS if r.isdigit()]
NUMEROS = {5: "cinco", 6: "seis", 7: "siete", 8: "ocho"}

def metricas_modelo():
    """Conserva la lectura de model.json del generador original, si existe."""
    if MODELO.exists():
        m = json.loads(MODELO.read_text(encoding="utf-8"))
        x = m.get("metricas", {})
        return {"version": m.get("version"), "modelo": x.get("mae_modelo"),
                "pers": x.get("mae_persistencia"), "mejora": x.get("mejora_pct")}
    return None

MM = metricas_modelo()

def decimal(n):
    return f"{n:.4f}".replace(".", ",")

if MM:
    Q3 = (f"La copia local contiene model.json, versión {MM['version']}, con MAE del modelo {MM['modelo']} "
          f"y de persistencia {MM['pers']}. La presencia del archivo no acredita su descarga o uso en el prototipo; "
          "su utilización requiere validación en el prototipo.")
else:
    Q3 = (f"En las {NUMEROS.get(len(CORRIDAS), len(CORRIDAS))} ejecuciones de entrenamiento, Ridge obtuvo un error mayor que la persistencia. "
          "La última corrida, con 287 ejemplos, obtuvo 0,1546 °C frente a 0,1502 °C. "
          "La compuerta mantuvo la persistencia como referencia operativa y evitó desplegar un modelo de mayor error. "
          "La predicción de respaldo conserva el último valor, mientras el agente analiza además la tendencia lineal.")

# Se conservan las colecciones del generador original, con redacción y fuentes revisadas.
FICHA = [
    ("Proyecto", "Monitoreo de la temperatura de la carga electrónica de un globo y aviso anticipado de sobrecalentamiento."),
    ("Sensores", "HTS221 (temperatura y humedad) y LPS22HB (presión); integrados en el Nano, único origen físico."),
    ("Variable crítica", "Temperatura (temp_c), en °C."),
    ("Horizonte", f"{PROYECTO['horizonte_min']} min de predicción; ventana de decisión de hasta {PROYECTO['decision']['anticipacion_min']} min."),
    ("Actuador", "LED RGB integrado (canal rojo): representa una alerta, no un mecanismo de enfriamiento."),
    ("Decisión", f"Alertar si se alcanza o proyecta superar {PROYECTO['decision']['umbral']:g} °C dentro de la ventana de decisión."),
    ("Estado seguro", "Tras 60 s sin contacto válido, LED apagado, salvo alerta local si la temperatura supera 35 °C."),
    ("Límites", "Ficha y politicas.json: 300 s encendido, 4 acciones/h y 5 min entre acciones."),
]

CAOS = [
    ("1", "Desconexión USB del Nano", "n1 fuera de línea en 1,3 s; recuperación 2,8 s tras reconectar. n2 (vía LoRa desde n1) cae a los 6 s: sin adquisición independiente.", "caos1.txt"),
    ("2", "Apagado de la Raspberry líder", "PC líder en 16 s; dashboard del PC disponible. La Raspberry recupera el rol y los nodos vuelven en ≈1 min. Apagado ordenado, no corte de corriente.", "caos2.txt"),
    ("3", "Detención de Mosquitto", "Corte de 42 s; cola de 21 mensajes reenviada en orden. 49 lecturas (seq 27–75) en cada backend, sin saltos.", "caos3.txt"),
    ("4", "Retiro de ruta a internet", "100 s con la LAN intacta. Medición (seq 865–901) y orden manual siguen; el agente usa caché y Drive se sincroniza al volver.", "caos4.txt"),
    ("5", "Orden sin permiso y orden vencida", "El broker rechaza la primera por ACL (PUBACK 135); la segunda es descartada por el puente. LED apagado.", "caos5.txt"),
    ("6", "Calentamiento del sensor", "Con 29,57 °C proyecta el cruce en 3,5 min y decide encender; dos órdenes chocan con la prioridad manual y la aceptada (37,9 °C) enciende el LED. Informe en Drive real.", "caos6.txt"),
    ("7", "Clave del LLM inválida", "«LLM no disponible: modo reglas»; decide igual y escribe en Drive real (esta vez «ninguna», por el mínimo de 5 min).", "caos7.txt"),
]

ANALISIS = [
    ("Anticipación frente al control local", "La regla local del firmware reacciona a una temperatura superior a 35 °C en modo seguro. El agente, en cambio, evalúa la evolución de las mediciones y puede avisar antes de alcanzar 30 °C. En el ensayo 6, con 29,57 °C y una tendencia de 0,124 °C/min, calculó un cruce en (30 - 29,57) / 0,124 = 3,5 min y decidió encender. Es una estimación, no un tiempo futuro medido. Las dos primeras órdenes fueron rechazadas por una orden manual vigente; la aceptada llegó con la temperatura ya en 37,9 °C, encendió el LED y dejó el informe en Drive."),
    ("Acciones y restricciones", "El agente solo puede ordenar encender o apagar el LED, además de registrar decisiones y emitir alertas si el canal está configurado. La acción es reversible y de bajo riesgo. No modifica firmware ni umbrales; solo puede proponer cambios. La orden manual tiene prioridad durante 10 min. La política (politicas.json, en Drive y como copia local) coincide con la ficha: 300 s, 4 acciones/h y 5 min entre acciones; en el ensayo 6 se observaron el mínimo entre acciones y la prioridad manual."),
    ("Comparación predictiva", Q3),
    ("Seguridad de las comunicaciones", "El Nano no expone servicios de red: utiliza USB serie; los puentes inician conexiones hacia el broker y el líder hacia servicios externos. Así se reduce la exposición a conexiones directas no autorizadas y la explotación de servicios abiertos. El broker y la API sí escuchan en la red local; no equivale a seguridad total. Las listas de control de acceso (ACL) restringen las operaciones por usuario y las órdenes se validan antes de ejecutarse."),
    ("Calidad de servicio y desconexiones", "MQTT utiliza QoS 1 (calidad de servicio: entrega al menos una vez), tanto en telemetría como en órdenes. Una confirmación PUBACK permite retirar la telemetría de la cola SQLite. Puede haber duplicados: el backend identifica registros repetidos y las órdenes llevan identificador y vencimiento. LoRa no usa este mecanismo de confirmación: el enlace es de mejor esfuerzo y el receptor registra pérdidas. En el ensayo 3, con un corte de 42 s, la cola llegó a 21 mensajes, se reenviaron en orden y no hubo saltos en las 49 lecturas examinadas."),
    ("Discrepancia entre mediciones", "El HTS221 especifica exactitud de ±0,5 °C entre 15 y 40 °C y ±3,5 puntos porcentuales de humedad relativa entre 20 y 80 %HR [2]. El LPS22HB presenta una exactitud absoluta típica de ±1 hPa sin calibración de un punto, entre 0 y 65 °C [3]. Para dos sensores independientes, la suma de las exactitudes orienta un criterio inicial de discrepancia: 1 °C, 7 puntos de %HR o 2 hPa, según variable y condiciones; no son límites garantizados. Aquí n2 reproduce n1 por LoRa; no hay comparación entre sensores independientes. El agente promedia lecturas recientes de ambos identificadores: la retransmisión puede alterar la ponderación. La mejora es preservar el origen físico, evitar duplicar observaciones y definir una regla de selección para una segunda fuente real."),
    ("Restricciones de servicios externos", "Las cuentas de servicio no disponen de cuota propia de almacenamiento en Drive [5]. Para abordar esta restricción se implementó un endpoint de Apps Script, que recibe solicitudes autenticadas de escritura de informes y memoria. El endpoint se usó con Drive real en los ensayos 4, 6 y 7 (informes y memoria.jsonl en la carpeta Agente_eq01/); no se registró el agotamiento de una cuota del plan gratuito."),
]

PENDIENTES = [
    "Incorporar una segunda fuente sensorial para mantener la adquisición cuando falle el nodo original.",
    "Ampliar la adquisición con variación térmica controlada y distinguir las observaciones por su origen físico; separar las ventanas de entrenamiento y validación para evitar solapamientos.",
    "Corregir dos efectos vistos en el ensayo 6: una orden manual vencida activa la prioridad manual de 10 min, y las decisiones rechazadas por el puente cuentan como acciones en la memoria del agente.",
]

FUENTES = [
    ("[1] Arduino. (s. f.). Nano 33 BLE Sense. Documentación de la placa.", "https://docs.arduino.cc/hardware/nano-33-ble-sense"),
    ("[2] STMicroelectronics. (s. f.). HTS221: sensor de humedad y temperatura. Ficha técnica.", "https://www.st.com/en/mems-and-sensors/hts221.html"),
    ("[3] STMicroelectronics. (s. f.). LPS22HB: barómetro digital. Ficha técnica.", "https://www.st.com/resource/en/datasheet/lps22hb.pdf"),
    ("[4] Equipo eq01. (2026). Repositorio, código y registros experimentales (versión v1.0).", REPO+"/tree/"+COMMIT),
    ("[5] Google for Developers. (s. f.). Google Drive API: resolución de errores de almacenamiento.", "https://developers.google.com/workspace/drive/api/guides/handle-errors"),
]

# ---------------------------------------------------------------- PDF
# El diseño conserva ReportLab y los nombres de las funciones del script original.
def informe():
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, PageBreak
    from reportlab.lib.utils import ImageReader
    from pypdf import PdfReader
    from xml.sax.saxutils import escape

    red, gray = colors.HexColor("#"+ROJO), colors.HexColor("#"+GRIS)
    base = ParagraphStyle("base", fontName="Helvetica", fontSize=10.2, leading=13.4, alignment=TA_JUSTIFY, spaceAfter=7)
    h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=16, leading=19, textColor=red, spaceAfter=9)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=15, spaceBefore=7, spaceAfter=4)
    peq = ParagraphStyle("peq", parent=base, fontSize=8.5, leading=10.5, alignment=TA_LEFT, spaceAfter=3)
    cap = ParagraphStyle("cap", parent=peq, fontSize=8.5, textColor=gray, alignment=TA_CENTER, spaceBefore=4, spaceAfter=6)
    port = ParagraphStyle("port", fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=red, spaceAfter=8)
    sub = ParagraphStyle("sub", fontName="Helvetica", fontSize=14, leading=18, spaceAfter=12)
    meta = ParagraphStyle("meta", parent=base, alignment=TA_LEFT, fontSize=10, leading=13, spaceAfter=3)
    tbl = ParagraphStyle("tbl", parent=peq, fontSize=8.8, leading=11, spaceAfter=0)
    tblhead = ParagraphStyle("tblhead", parent=tbl, fontName="Helvetica-Bold", textColor=colors.white)
    W = A4[0] - 4.0*cm - 12  # espacio útil dentro del marco
    e = []
    def P(t, st=base): return Paragraph(t, st)
    def h(t): e.append(P(t,h1))
    def hsub(t): e.append(P(t,h2))
    def body(t): e.append(P(t))
    def caption(t): e.append(P(t,cap))
    def tabla(filas, anchos, cab=None):
        def celda(c):
            c = str(c)
            if c.startswith("caos") and c.endswith(".txt"):
                return P(f'<link href="{REPO}/blob/{COMMIT}/docs/evidencia/{c}" color="#A6192E">{escape(c)}</link>',tbl)
            return P(escape(c),tbl)
        data = ([[P(escape(str(c)),tblhead) for c in cab]] if cab else []) + [[celda(c) for c in f] for f in filas]
        t = Table(data, colWidths=anchos, repeatRows=1 if cab else 0, hAlign="CENTER")
        cmds = [("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),("LINEBELOW",(0,0),(-1,-1),0.3,colors.HexColor("#D4D4D4"))]
        if cab: cmds += [("BACKGROUND",(0,0),(-1,0),red),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#F4F4F4")])]
        else: cmds += [("ROWBACKGROUNDS",(0,0),(-1,-1),[colors.white,colors.HexColor("#F4F4F4")])]
        t.setStyle(TableStyle(cmds)); return t
    def img(path,w,hmax):
        iw,ih=ImageReader(str(path)).getSize(); scale=min(w/iw,hmax/ih)
        return Image(str(path),width=iw*scale,height=ih*scale)
    def page(): e.append(PageBreak())
    def frame(c,doc):
        c.setStrokeColor(red); c.setLineWidth(1.2); c.line(2*cm,A4[1]-1.3*cm,A4[0]-2*cm,A4[1]-1.3*cm)
        c.setFont("Helvetica",8); c.setFillColor(gray)
        c.drawString(2*cm,A4[1]-1.05*cm,"UNIVERSIDAD ANDRÉS BELLO  |  PROGRAMACIÓN DE MICROPROCESADORES")
        c.line(2*cm,1.35*cm,A4[0]-2*cm,1.35*cm)
        c.drawString(2*cm,1.0*cm,"Solemne 3 · Equipo "+EQ)
        c.drawRightString(A4[0]-2*cm,1.0*cm,str(doc.page))

    # 1. Identificación, contexto y objetivos (portada compacta para respetar el límite).
    e.extend([P(TITULO,port),P(SUB,sub),P("Asignatura: Programación de Microprocesadores · NRC 8339",meta),P("Docente: Efraín Campusano · Grupo B / Equipo "+EQ,meta),P("Integrantes: "+", ".join(INTEGRANTES),meta),P("Fecha de entrega: 10 de diciembre de 2026",meta),Spacer(1,8)])
    h("1. Introducción y contexto del problema")
    body("La exposición de una carga electrónica a condiciones ambientales variables puede elevar su temperatura y comprometer su funcionamiento. El prototipo estudia cómo medir esa variable, transmitirla a través de un enlace inalámbrico y generar una alerta antes de alcanzar un umbral térmico. Se plantea como un sistema de Internet de las cosas (IoT), en el que dispositivos físicos y servicios informáticos intercambian información para apoyar una decisión.")
    hsub("1.1 Objetivos")
    body("<b>Objetivo general.</b> Implementar y evaluar un sistema de monitoreo ambiental con comunicación LoRa, predicción térmica y un agente que pueda emitir una alerta física, manteniendo servicios disponibles ante fallas.")
    body("<b>Objetivos específicos.</b> Adquirir y validar temperatura, humedad y presión; distribuir y almacenar las mediciones; comparar una predicción a 10 minutos con una referencia simple; aplicar decisiones acotadas sobre el LED; y analizar la recuperación del sistema mediante siete pruebas de caos.")
    hsub("1.2 Alcance del prototipo")
    body("El montaje dispone de un Arduino Nano 33 BLE Sense, dos módulos LoRa-E5 y dos computadores (Raspberry Pi y PC). El segundo identificador de nodo corresponde a una retransmisión, no a otro Arduino con sensores propios. Se evalúan la comunicación, el procesamiento y la alerta térmica en las condiciones registradas, sin atribuir al prototipo una operación en vuelo ni una capacidad de enfriamiento que no se haya demostrado [4].")
    hsub("Índice")
    e.append(tabla([("1. Introducción y contexto del problema", "1"),("2. Arquitectura y adquisición", "2"),("3. Comunicación, almacenamiento y continuidad", "3"),("4. Datos y evaluación predictiva", "4"),("5. Agente y evaluación experimental", "5"),("6. Discusión, conclusiones y referencias", "6")],[W*.89,W*.11]))

    # 2. Montaje y parámetros.
    page(); h("2. Arquitectura y adquisición")
    body("El Arduino incorpora los sensores HTS221, para temperatura y humedad relativa, y LPS22HB, para presión atmosférica [1–3]. La Raspberry Pi recibe las mediciones por USB serie; el enlace LoRa transmite una copia hacia el PC. LoRa es una tecnología de comunicación inalámbrica de largo alcance y baja tasa de datos. En este montaje se configura un enlace punto a punto a 915 MHz, con factor de expansión SF7 y ancho de banda de 125 kHz, según el código [4].")
    if DIAGRAMA.exists():
        e.append(img(DIAGRAMA,W,6.4*cm)); caption("Figura 1. Arquitectura implementada. Fuente: diagrama del repositorio del equipo [4].")
    if MONTAJE.exists():
        foto=img(MONTAJE,4.2*cm,6.0*cm)
        t=Table([[foto,P("<b>Montaje físico.</b> Se observa una Raspberry Pi, una placa de formato Nano y dos módulos con antena. La imagen respalda la presencia de los componentes; no permite certificar el recorrido completo de los cables ni una prueba funcional. Las mediciones salen del Nano conectado por USB, y el receptor LoRa publica la copia como n2.")]],colWidths=[4.5*cm,W-4.5*cm]); t.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5)]));e.append(t);caption("Figura 2. Montaje experimental. Fuente: registro fotográfico del equipo.")
    else: body("La fotografía del montaje no está disponible en esta copia local.")
    hsub("2.1 Parámetros de adquisición y control")
    e.append(tabla([("Lectura", "Cada 2 s (0,5 Hz); temporización no bloqueante con millis()."),("Temperatura / humedad", "HTS221; °C y %HR. Rango de validación: −40 a 120 °C; 0 a 100 %HR."),("Presión", "LPS22HB; 26 a 126 kPa."),("Actuador", FICHA[4][1]),("Decisión", FICHA[5][1]+" "+FICHA[3][1])],[W*.29,W*.71],["Parámetro","Configuración del prototipo"]));caption("Tabla 1. Parámetros definidos en firmware y proyecto.json [4]. Los rangos no equivalen a exactitud.")

    # 3. Redes, respaldo y visualización.
    page(); h("3. Comunicación, almacenamiento y continuidad")
    hsub("3.1 Flujo de información y calidad de servicio")
    body("El programa del Arduino descarta lecturas inválidas o fuera de rango y envía las válidas en formato JSON (texto estructurado). Un programa puente en Python añade la fecha y hora de recepción y publica la telemetría, es decir, las mediciones transmitidas a distancia. MQTT distribuye esos mensajes mediante publicación y suscripción; Mosquitto actúa como intermediario o broker. Los brokers de la Raspberry y el PC se vinculan mediante un bridge, un enlace que comparte los mensajes del equipo.")
    body(ANALISIS[4][1])
    hsub("3.2 Clúster y liderazgo")
    body("El clúster es el conjunto de las dos máquinas que cooperan para mantener los servicios disponibles. La Raspberry tiene prioridad como líder: coordina la exportación de datos y la descarga de modelos y decisiones. Emite un latido cada 5 s; cuando el respaldo deja de observar un latido válido durante 15 s, puede asumir el rol. Un mensaje retenido antiguo no demuestra que el líder continúe activo. El relevo observado fue de 16 s tras apagar la Raspberry, y su regreso como líder, de unos 46 s tras volver a arrancarla, en el ensayo 2 [4].")
    body("Esta elección mantiene los servicios de procesamiento y visualización, pero no garantiza adquisición independiente si falla el único Arduino o su conexión. Una partición de red también puede producir liderazgo simultáneo temporal, pues no se utiliza un protocolo de consenso con quórum.")
    hsub("3.3 Almacenamiento y visualización")
    body("Cada máquina ejecuta FastAPI, que proporciona la interfaz de programación (API) para consultar y controlar el sistema, y SQLite, una base de datos local. El dashboard o panel web muestra lecturas, estado de los nodos, líder, predicción, actuador y decisiones. La actualización se realiza mediante SSE (eventos enviados por el servidor), sin depender de servicios externos para la interfaz. El flujo de integración continua de GitHub Actions registró 42 pruebas Python aprobadas y compilación de firmware exitosa [4].")
    hsub("3.4 Seguridad de las comunicaciones")
    body(ANALISIS[3][1])
    body("El ensayo 5 demuestra que una publicación no autorizada no llegó a los suscriptores y que el puente descartó una orden vencida. No demuestra cifrado de extremo a extremo; TLS no está acreditado en la configuración consultada.")
    e.append(tabla([("Telemetría y órdenes", "QoS 1; identificadores, cola y vencimiento según tipo."),("Latido / relevo", "5 s / 15 s de ausencia; 16 s observados en el ensayo."),("Orden manual", "Autenticada; prioridad de 10 min sobre el agente.")],[W*.34,W*.66],["Mecanismo","Función"]));caption("Tabla 2. Controles de continuidad y comunicación [4].")

    # 4. Modelo y discrepancias.
    page();h("4. Datos y evaluación predictiva")
    hsub("4.1 Preparación de los datos")
    body("El líder está configurado para exportar los datos cada 10 minutos a Hugging Face, plataforma de alojamiento de conjuntos de datos. El entrenamiento agrupa las mediciones por identificador de nodo, las remuestrea cada 60 s y utiliza ventanas de 10 observaciones anteriores. El objetivo es estimar la temperatura 10 minutos después. Una ventana de datos de un minuto por observación reduce el volumen de cálculo frente a la lectura original de 2 s. El código realiza una división cronológica y selecciona el parámetro de regularización de la regresión Ridge dentro del conjunto de entrenamiento [4].")
    hsub("4.2 Comparación con la persistencia")
    body("La persistencia predice que la temperatura futura será igual a la actual. Ridge es una regresión que penaliza coeficientes demasiado grandes para reducir el ajuste excesivo al ruido. El error absoluto medio (MAE) expresa la diferencia absoluta promedio entre la predicción y la observación real, en °C: cuanto menor es, mejor. La compuerta solo permite publicar model.json si el MAE de Ridge es estrictamente menor que el de la persistencia.")
    e.append(tabla([(str(i),str(n),decimal(m),decimal(p),"Rechazado") for i,(_,n,m,p,_) in enumerate(CORRIDAS[:3],1)]+[(f"4–{len(CORRIDAS)}",str(CORRIDAS[-1][1]),decimal(CORRIDAS[-1][2]),decimal(CORRIDAS[-1][3]),"Rechazado")],[W*.14,W*.19,W*.2,W*.22,W*.25],["Ensayo","Ejemplos","MAE Ridge","MAE persist.","Compuerta"]));caption("Tabla 3. Resultados de las ejecuciones de entrenamiento (MAE en °C). Fuente: registro modelo.txt y GitHub Actions [4].")
    body(ANALISIS[2][1])
    body("Las cuatro últimas ejecuciones (8 y 9 de diciembre) obtuvieron métricas iguales porque el conjunto de datos de Hugging Face no creció (287 ejemplos). La diferencia de 0,0044 °C en la última corrida es pequeña, pero no satisface la condición de publicación. Una posible explicación es la escasa variación térmica de los registros iniciales; no se ha demostrado que sea la única causa. La compuerta evita instalar un modelo inferior en esa validación.")
    hsub("4.3 Exactitud y origen de las observaciones")
    body(ANALISIS[5][1])
    body("El entrenamiento usa los dos identificadores y elimina duplicados por nodo y marca de tiempo, no por origen físico. Por ello, dos archivos CSV o dos identificadores no representan necesariamente dos experimentos independientes. La revisión futura debería evaluar ventanas sin solapamiento temporal entre el objetivo de entrenamiento y el inicio de validación.")

    # 5. Agente y evidencias: tabla de pruebas completa.
    page();h("5. Agente y evaluación experimental")
    body("El agente observa los datos, proyecta el riesgo, decide mediante reglas deterministas, genera una orden y registra el resultado para evaluarlo posteriormente. Un modelo de lenguaje (LLM) puede redactar el informe, pero no es necesario para decidir. El puente del líder valida la decisión antes de publicar la orden MQTT; el Arduino verifica su vencimiento, acción y duración.")
    body(ANALISIS[0][1])
    body(ANALISIS[1][1])
    hsub("5.1 Resultados de las pruebas de caos")
    body("Las pruebas de caos provocan fallas controladas para observar la continuidad y recuperación del sistema. La siguiente tabla resume el procedimiento y los resultados de cada ensayo.")
    e.append(tabla(CAOS,[W*.05,W*.24,W*.51,W*.20],["#","Falla / método","Resultado y alcance registrado","Registro [4]"]));caption("Tabla 4. Ensayos de caos. Fuente: docs/evidencia/ y docs/pruebas-caos.md.")
    body("El ensayo adicional de modo seguro registra una orden directa de 300 s y el cambio a modo seguro 60 s después, al detener el puente (modo-seguro.txt). La alerta local a 35 °C es la excepción definida en el firmware. Las siete pruebas se hicieron el 9-12-2026 con hardware y Drive reales; la 4 cortó la ruta de la Raspberry (no el hotspot compartido).")

    # 6. Discusión y referencias.
    page();h("6. Discusión, conclusiones y referencias")
    hsub("6.1 Servicios externos y alcance de la validación")
    body(ANALISIS[6][1])
    body("El sistema dispone de mecanismos de caché local, reintento de exportación y un modo de reglas independiente del LLM. Los registros permiten observar esos comportamientos en los escenarios ensayados, y acreditan el ciclo completo con Drive real (informes y memoria) y el modo reglas sin LLM; no acreditan el envío de una alerta externa (Telegram no se configuró) ni TLS. ")
    hsub("6.2 Limitaciones y trabajo futuro")
    for t in PENDIENTES: body("• "+t)
    hsub("6.3 Conclusiones")
    body("Los registros examinados muestran que el prototipo puede adquirir y distribuir mediciones, almacenar información y generar una alerta térmica mediante reglas. La recuperación del broker y el relevo del líder se observaron en los ensayos registrados. La comparación predictiva muestra que una estrategia simple puede ser más adecuada que un modelo entrenado cuando este no mejora el error de validación; la compuerta cumple su función de selección.")
    body("La redundancia de servicios no equivale a redundancia de sensores. Incorporar una fuente de adquisición independiente permitiría ampliar la continuidad del sistema.")
    hsub("Referencias")
    for label,url in FUENTES:
        e.append(P(escape(label)+(f' <link href="{url}" color="#A6192E">[Fuente]</link>' if url else ""),peq))
    e.append(P('Evidencias: <link href="'+REPO+'/tree/'+COMMIT+'/docs/evidencia" color="#A6192E">registros de caos y modelo</link>; <link href="'+REPO+'/actions/runs/'+CI_RUN+'" color="#A6192E">CI (42 pruebas)</link>; '+', '.join(f'<link href="{REPO}/actions/runs/{r}" color="#A6192E">{r}</link>' for r in RUNS)+'.',peq))
    out=RAIZ/"docs"/"informe.pdf";out.parent.mkdir(parents=True,exist_ok=True)
    tmp=out.with_name("informe_temporal.pdf")
    doc=SimpleDocTemplate(str(tmp),pagesize=A4,leftMargin=2*cm,rightMargin=2*cm,topMargin=1.7*cm,bottomMargin=1.65*cm,title=TITULO,author="Equipo "+EQ)
    doc.build(e,onFirstPage=frame,onLaterPages=frame)
    paginas=len(PdfReader(str(tmp)).pages)
    if paginas>6:
        raise ValueError(f"El informe tiene {paginas} páginas (máximo 6). Se conserva la versión anterior; revisar informe_temporal.pdf.")
    tmp.replace(out)
    print(f"docs/informe.pdf generado ({paginas} páginas; máximo 6)")

# ---------------------------------------------------------------- PPT
# Mantiene python-pptx, la secuencia de la rúbrica y el diagrama original.
def presentacion():
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    from PIL import Image as PILImage
    p=Presentation();p.slide_width=Inches(10.6667);p.slide_height=Inches(8)
    red=RGBColor.from_string(ROJO);dark=RGBColor.from_string(OSCURO);gray=RGBColor.from_string(GRIS);white=RGBColor(255,255,255);light=RGBColor.from_string(CLARO)
    def rect(s,x,y,w,h,color):
        sh=s.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h));sh.fill.solid();sh.fill.fore_color.rgb=color;sh.line.fill.background();return sh
    def text(s,t,x,y,w,h,size=20,bold=False,color=dark,align=PP_ALIGN.LEFT):
        tf=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)).text_frame;tf.clear();tf.word_wrap=True;tf.margin_left=Pt(0);tf.margin_right=Pt(0);tf.margin_top=Pt(0);tf.margin_bottom=Pt(0)
        for i,line in enumerate(t.split('\n')):
            par=tf.paragraphs[0] if i==0 else tf.add_paragraph();par.text=line;par.alignment=align;par.font.name="Arial";par.font.size=Pt(size);par.font.bold=bold;par.font.color.rgb=color;par.space_after=Pt(4)
        return tf
    def slide(titulo,source="Fuente: repositorio eq01 [4]."):
        s=p.slides.add_slide(p.slide_layouts[6])
        banner=RECURSOS/"banner_unab.jpg"; logo=RECURSOS/"logo_unab.png"
        if banner.exists(): s.shapes.add_picture(str(banner),0,0,width=p.slide_width,height=Inches(.94))
        else: rect(s,0,0,10.667,.94,red)
        if logo.exists(): image(s,logo,9.58,.065,.90,.81)
        text(s,titulo,.35,.22,9.03,.55,24 if len(titulo)>43 else 26,True,white)
        rect(s,.35,7.48,9.97,.025,red);text(s,source,.36,7.56,9.25,.33,9,False,gray);text(s,str(len(p.slides)),9.85,7.55,.43,.35,11,False,gray,PP_ALIGN.RIGHT);return s
    def label(s,t,x,y,w): text(s,t,x,y,w,.36,16,True,red)
    def block(s,title,content,x,y,w,h):
        rect(s,x,y,w,h,light);text(s,title,x+.15,y+.13,w-.3,.42,18,True,red);text(s,content,x+.15,y+.65,w-.3,h-.77,17,False,dark)
    def image(s,path,x,y,w,h):
        with PILImage.open(path) as im: iw,ih=im.size
        f=min(w/iw,h/ih);s.shapes.add_picture(str(path),Inches(x+(w-iw*f)/2),Inches(y+(h-ih*f)/2),width=Inches(iw*f),height=Inches(ih*f))
    def table(s,rows,widths,x,y,h,fs=15):
        shape=s.shapes.add_table(len(rows),len(widths),Inches(x),Inches(y),Inches(sum(widths)),Inches(h));t=shape.table
        for j,w in enumerate(widths):t.columns[j].width=Inches(w)
        for i,row in enumerate(rows):
            for j,v in enumerate(row):
                c=t.cell(i,j);c.text=str(v);c.margin_left=Pt(7);c.margin_right=Pt(7);c.margin_top=Pt(5);c.margin_bottom=Pt(5);c.fill.solid();c.fill.fore_color.rgb=red if i==0 else (light if i%2==1 else white);c.vertical_anchor=MSO_ANCHOR.MIDDLE
                for par in c.text_frame.paragraphs:par.font.name="Arial";par.font.size=Pt(fs);par.font.bold=(i==0);par.font.color.rgb=white if i==0 else dark;par.space_after=Pt(0)
        return t
    def notas(s,t): s.notes_slide.notes_text_frame.text=t

    # 1. Portada institucional compacta, basada en la Solemne 2.
    s=p.slides.add_slide(p.slide_layouts[6]);portada=RECURSOS/"portada_unab.jpg"
    if portada.exists(): s.shapes.add_picture(str(portada),0,0,width=p.slide_width,height=p.slide_height)
    else: rect(s,0,0,10.667,8,red)
    text(s,"Solemne 3: arquitectura IoT con agente",2.58,2.16,7.65,1.45,30,True,white)
    text(s,SUB,2.58,3.64,7.65,.88,22,False,white)
    rect(s,.65,4.63,9.4,.018,white)
    text(s,"Programación de Microprocesadores · NRC 8339\nDocente: Efraín Campusano · Grupo B / eq01\n10 de diciembre de 2026",.75,4.82,9.2,1.15,16,False,white,PP_ALIGN.CENTER)
    text(s,"Integrantes: "+", ".join(INTEGRANTES),.65,6.55,9.4,.9,16,False,white)
    text(s,"1",9.85,7.55,.4,.3,11,False,white,PP_ALIGN.RIGHT)
    s=slide("Índice", "Programación de Microprocesadores · Equipo eq01");
    for i,(num,t,desc) in enumerate([("01","Contexto y arquitectura","Problema, montaje y adquisición"),("02","Medir y transmitir","Sensores, LoRa y MQTT"),("03","Guardar y mostrar","Backend, panel web y respaldo"),("04","Predecir","Modelo, referencia y resultados"),("05","Decidir y actuar","Agente y límites"),("06","Resistir","Pruebas de caos"),("07","Analizar","Preguntas de análisis y conclusiones")]):
        y=1.2+i*.86;text(s,num,.5,y,.75,.4,22,True,red);text(s,t,1.4,y,4.25,.42,22,True);text(s,desc,5.65,y+.02,4.4,.55,17,False,gray)
    notas(s,"Los pasos 1 a 6 siguen el ciclo que pide el enunciado: medir, transmitir, guardar y mostrar, predecir, decidir y actuar, y resistir. La demostración en vivo recorre el mismo orden.")
    s=slide("Contextualización y objetivos");block(s,"Problema","La temperatura de la carga electrónica puede aumentar durante la exposición ambiental.",.45,1.35,4.75,2.45);block(s,"Objetivo","Monitorear las variables ambientales y anticipar un riesgo térmico mediante una alerta.",5.45,1.35,4.75,2.45);label(s,"Alcance del prototipo",.45,4.15,9.7);text(s,"El LED representa una acción de protección; no enfría los componentes.\nLa validación se limita al montaje y ensayos documentados.",.45,4.65,9.6,1.7,20)
    notas(s,"Ficha aprobada por el docente (docs/ficha.md): variable crítica temp_c, horizonte 10 min, umbral 30 °C con 30 min de anticipación, actuador LED de alerta. En un globo no hay actuador natural: el LED representa la acción de protección.")
    s=slide("Componentes y variables", "Figura 1. Montaje: fotografía del equipo. Sensores: [1–3].");
    if MONTAJE.exists():image(s,MONTAJE,.45,1.2,3.1,5.8)
    x=3.75 if MONTAJE.exists() else .45;w=6.45 if MONTAJE.exists() else 9.75
    text(s,"Arduino Nano 33 BLE Sense",x,1.35,w,.55,22,True,red);text(s,"HTS221: temperatura y humedad\nLPS22HB: presión atmosférica\nLED RGB integrado: alerta térmica",x,1.98,w,1.7,19);text(s,"Raspberry Pi 3 B+ y PC/Mac",x,4.0,w,.5,20,True,red);text(s,"Dos módulos LoRa-E5, enlace a 915 MHz.\nUn solo origen físico de medición.",x,4.65,w,1.6,18)
    notas(s,"El Nano va por USB a la Raspberry (nodo n1). El PC no tiene Arduino: su LoRa-E5 recibe la telemetría de n1 y la publica como n2. Es el cambio respecto de la arquitectura mínima, justificado en docs/arquitectura.md.")
    s=slide("Arquitectura implementada", "Figura 2. Diagrama de arquitectura del repositorio [4].");
    if DIAGRAMA.exists():image(s,DIAGRAMA,.4,1.23,9.86,4.78)
    text(s,"El PC recibe una copia de n1 por LoRa y la publica como n2. Existe respaldo de servicios, pero no un segundo sensor independiente.",.5,6.15,9.7,1.05,19,True)
    notas(s,"Dos brokers Mosquitto unidos por bridge, un backend con SQLite en cada máquina y servicios en la nube a los que solo el líder abre conexiones: Hugging Face (dataset), GitHub Actions (modelo y agente) y Google Drive (agente).")
    s=slide("1 · Medir y 2 · Transmitir");block(s,"Adquisición","Una lectura cada 2 s (0,5 Hz).\nmillis() permite atender sensores y órdenes sin bloquear el ciclo.",.45,1.3,4.75,2.72);block(s,"Comunicación","USB serie hacia la Raspberry; LoRa reenvía una copia al PC. MQTT distribuye mensajes a los servicios.",5.45,1.3,4.75,2.72);block(s,"QoS 1","Entrega al menos una vez. La cola local conserva telemetría hasta la confirmación del broker.",.45,4.3,4.75,2.65);block(s,"Seguridad","ACL de mínimo privilegio por usuario; Last Will marca el nodo fuera de línea. Órdenes validadas por id, acción y vencimiento.",5.45,4.3,4.75,2.65)
    notas(s,"Usuarios del broker: nodo, backend, agente, lider y bridge, cada uno con su ACL. Telemetría y órdenes en QoS 1. La cola SQLite del puente solo borra un mensaje cuando llega el PUBACK. El enlace LoRa es de mejor esfuerzo: cuenta los paquetes perdidos.")
    s=slide("3 · Guardar y mostrar", f"Fuente: código y CI (ejecución {CI_RUN}) [4].");block(s,"Backend","FastAPI ofrece consultas y órdenes; SQLite almacena las lecturas en cada máquina.",.45,1.35,4.75,2.6);block(s,"Panel web","Muestra mediciones, estado, líder, predicción y actuador. Actualización mediante eventos del servidor (SSE).",5.45,1.35,4.75,2.6);block(s,"Liderazgo","Raspberry: latido cada 5 s. PC: respaldo tras 15 s de ausencia. Relevo observado: 16 s.",.45,4.25,4.75,2.65);block(s,"Pruebas de software","42 pruebas Python aprobadas y compilación del firmware exitosa en integración continua.",5.45,4.25,4.75,2.65)
    notas(s,"Rutas: /api/lecturas, /api/estado, /api/decisiones, POST /api/actuador/{nombre} (con token, queda registrada), /api/stream (SSE) y /api/salud. El dashboard avisa si el sistema está degradado (nodo caído, broker caído, modo reglas o modo seguro) y la orden manual pide confirmación.")
    s=slide("4 · Predecir: evaluación del modelo", "Tabla 1. modelo.txt y GitHub Actions: "+", ".join(RUNS)+" [4].")
    text(s,"Horizonte: 10 min · MAE: error absoluto medio (menor es mejor)",.45,1.24,9.75,.6,18,True)
    filas=[[str(i),str(n),decimal(m),decimal(b),"No publica"] for i,(_,n,m,b,_) in enumerate(CORRIDAS[:3],1)]
    resto=CORRIDAS[3:];_,n,m,b,_=resto[-1]
    filas.append([f"4–{len(CORRIDAS)}",str(n),decimal(m),decimal(b),"No publica"])
    table(s,[["Ensayo","Ejemplos","Ridge (°C)","Persistencia (°C)","Compuerta"]]+filas,[1.3,1.6,2.05,2.6,2.2],.45,1.95,2.9,17)
    text(s,("Ninguna corrida le ganó a la persistencia: no se publicó model.json y el agente usa persistencia y tendencia." if not MM else "Las corridas históricas no superaron la referencia; la presencia de un modelo no acredita su despliegue."),.48,5.1,9.65,.9,19,True,red)
    text(s,f"Corridas 4–{len(CORRIDAS)} (8 y 9 de diciembre): mismas métricas, el dataset no creció. El líder exporta a Hugging Face cada 10 min; el puente solo acepta un model.json con versión, esquema y hash válidos.",.48,6.1,9.65,1.1,15,False,gray)
    notas(s,"Pregunta 3. La compuerta de modelo/entrenar.py publica model.json solo si el MAE del modelo es estrictamente menor que el de la persistencia. Con 287 ejemplos: 0,1546 frente a 0,1502 °C. Posible causa: poca variación térmica en los datos de entrenamiento.")
    s=slide("5 · Decidir y actuar", "Fuente: agente/agente.py, proyecto.json, politicas.json y caos6.txt [4].");text(s,"Observar  →  Proyectar  →  Decidir  →  Actuar  →  Recordar",.45,1.25,9.75,.85,22,True,red);block(s,"Ensayo térmico","29,57 °C; tendencia de +0,124 °C/min.\nCruce proyectado en 3,5 min; orden aceptada a 37,9 °C, LED encendido.",.45,2.2,4.75,2.8);block(s,"Guardarraíles","Política = ficha: 4 acciones/h, 5 min entre acciones, máximo 300 s. Orden manual manda 10 min.",5.45,2.2,4.75,2.8);text(s,"Alerta: LED rojo del Nano (Telegram no configurado). Modo seguro: 60 s sin contacto; alerta local sobre 35 °C.\nEl LLM es opcional; Drive real: decision.json, informes y memoria del agente.",.48,5.35,9.7,1.5,19)
    notas(s,"El agente lee agente.md y politicas.json desde Drive, decide con reglas y escribe decision.json. El puente del líder la valida contra politicas.json y publica la orden en actuador/led_alerta/cmd. Corre con un temporizador de 5 min en la Raspberry y como workflow agente en GitHub Actions.")
    s=slide("6 · Resistir: pruebas de caos (1–4)","Tabla 2. Registros caos1.txt a caos4.txt [4].");table(s,[["N.º","Falla","Resultado / alcance"],["1","USB del Nano","n1 offline en 1,3 s; recuperación en 2,8 s. n2 también cae: depende de n1 por LoRa."],["2","Líder apagado","PC asume en 16 s; la Raspberry recupera el rol ≈1 min tras volver."],["3","Mosquitto","Corte de 42 s; cola de 21 mensajes; 49 lecturas sin saltos."],["4","Internet (ruta)","100 s; medición, orden manual y agente (caché) continúan; Drive se sincroniza al volver."]],[.6,2.2,6.95],.45,1.35,5.35,16);text(s,"Hardware real, 9-12-2026. La 2 fue un apagado ordenado; la 4, un corte de ruta (no del hotspot).",.45,6.87,9.7,.45,14,True,gray)
    notas(s,"Prueba 1: el enunciado pide que el otro nodo siga enviando; aquí n2 cae porque es la copia de n1 por LoRa (decirlo). Prueba 2: respaldo líder en 16 s (< 30 s); la Raspberry vuelve a ser líder 46 s después de arrancar. Prueba 3: sin saltos en seq 27–75 en ambos backends.")
    s=slide("6 · Resistir: pruebas de caos (5–7)","Tabla 3. Registros caos5.txt a caos7.txt y modo-seguro.txt [4].");table(s,[["N.º","Falla","Resultado / alcance"],["5","Orden inválida","ACL: publicación no entregada; orden vencida descartada por el puente."],["6","Calentar sensor","Cruce proyectado en 3,5 min; orden aceptada a 37,9 °C tras la prioridad manual; LED encendido; informe en Drive real."],["7","Clave LLM inválida","«LLM no disponible: modo reglas»; decide igual y escribe en Drive real."]],[.6,2.2,6.95],.45,1.35,4.6,16);text(s,"Modo seguro: cambio observado tras 60 s en un ensayo adicional. Las pruebas 4, 6 y 7 usaron Drive real.",.45,6.2,9.7,1,17,True)
    notas(s,"Prueba 5: PUBACK 135 (no autorizado) por ACL; el firmware además descarta una orden con vencimiento pasado. Prueba 6: las dos primeras decisiones las rechazó la prioridad manual de 10 min y la tercera el mínimo de 5 min; la cuarta encendió el LED. Prueba 7: con clave falsa, «LLM no disponible: modo reglas».")
    preguntas=[["N.º","Pregunta","Respuesta con datos del sistema"],
      ["1","¿Qué aporta el agente que no aporta una regla fija?","La regla del Nano solo reacciona sobre 35 °C. El agente proyecta la tendencia: con 29,57 °C y +0,124 °C/min estimó el cruce de 30 °C en 3,5 min y decidió antes (prueba 6)."],
      ["2","¿Qué hace sin un humano, y por qué solo eso?","Solo enciende o apaga el LED (reversible, baja tensión) y escribe decisión, informe y memoria. Tope: 4 acciones/h, 5 min entre ellas, 300 s. La orden manual manda 10 min."],
      ["3","¿El modelo le gana a la persistencia?","No: 0,1546 °C frente a 0,1502 °C con 287 ejemplos. La compuerta no publicó model.json y el sistema sigue con persistencia y tendencia."],
      ["4","¿Por qué solo conexiones salientes?","El Nano no tiene red (USB serie) y los puentes inician las conexiones. Sin puertos abiertos en el nodo no hay acceso directo ni órdenes inyectadas. Broker y API exigen usuario, ACL y token."]]
    s=slide("7 · Preguntas de análisis (1–4)","Respuestas del informe técnico (docs/informe.pdf) y registros de docs/evidencia [4].");table(s,preguntas,[.6,2.75,6.4],.45,1.25,5.9,14)
    notas(s,"En la defensa, el docente elige quién responde cada pregunta: todos deben poder responder las siete.")
    preguntas=[["N.º","Pregunta","Respuesta con datos del sistema"],
      ["5","¿Qué QoS usaron y qué pasa si se corta la red?","QoS 1 en telemetría y órdenes. La telemetría espera en la cola SQLite hasta el PUBACK (prueba 3: 21 mensajes, sin saltos) y los duplicados se ignoran. Una orden vencida se descarta."],
      ["6","¿Cuándo discrepan dos lecturas, y qué valor se usa?","Suma de exactitudes: HTS221 ±0,5 °C → 1 °C; ±3,5 %HR → 7 puntos; LPS22HB ±1 hPa → 2 hPa. El agente usa el promedio de los últimos 2 min. Hoy n2 es copia de n1: no hay otro sensor."],
      ["7","¿Qué límite de un plan gratuito los afectó?","Una cuenta de servicio no tiene cuota en Mi unidad de Drive. Se resolvió con un Apps Script publicado como endpoint con clave; funcionó con Drive real en las pruebas 4, 6 y 7."]]
    s=slide("7 · Preguntas de análisis (5–7)","Hojas de datos [2–3], Google [5] y registros de docs/evidencia [4].");table(s,preguntas,[.6,2.75,6.4],.45,1.25,4.6,14)
    notas(s,"Pregunta 5: el enlace LoRa no tiene confirmación; el receptor cuenta los paquetes perdidos con su propio contador. Pregunta 6: los límites salen de sumar las exactitudes de dos sensores; no son garantías.")
    s=slide("Discusión y conclusiones");block(s,"Resultados","Comunicación y respuesta del LED registradas. El respaldo mantiene servicios; la compuerta evita publicar un modelo inferior.",.45,1.3,4.75,3.0);block(s,"Limitaciones","Una sola fuente sensorial limita la continuidad de adquisición. n2 depende de n1 por LoRa, y el modelo no superó a la persistencia.",5.45,1.3,4.75,3.0);label(s,"Siguientes pasos",.45,4.65,9.7);text(s,"Ampliar los datos térmicos, conservar el origen de cada medición e incorporar una segunda fuente sensorial independiente.",.45,5.2,9.65,1.35,20)
    s=slide("Referencias", "Fuentes técnicas y registros experimentales.");
    for i,(lab,url) in enumerate(FUENTES):
        y=1.25+i*1.02;text(s,lab,.48,y,9.65,.62,16,False)
        if url:
            tf=text(s,url if i!=3 else REPO,.48,y+.62,9.65,.29,10,False,gray);tf.paragraphs[0].runs[0].hyperlink.address=url
    text(s,"Evidencias experimentales: docs/evidencia/ y GitHub Actions. Identidad gráfica: Universidad Andrés Bello.",.48,6.65,9.65,.65,15,False,gray)
    out=RAIZ/"docs"/"presentacion.pptx";p.save(out);print(f"docs/presentacion.pptx generado ({len(p.slides)} diapositivas)")

if __name__=="__main__":
    informe(); presentacion()
