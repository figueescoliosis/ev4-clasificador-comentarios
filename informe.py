"""Genera Informe_Ev4.docx a partir de resultados.json y de las salidas guardadas en evidencias/."""
import json
import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
import gzip

R = json.load(open("resultados.json", encoding="utf-8"))
CI = json.load(open("evidencias/ci.json", encoding="utf-8")) if os.path.exists("evidencias/ci.json") else {}
EQ = R["equipo"]
T = {f["variante"]: f for f in R["tabla"]}
BASE = T["Base Keras (.keras, con optimizador)"]
F32 = T["TFLite float32 (referencia)"]
DR = T["TFLite dynamic range (int8)"]
F16 = T["TFLite float16"]
P50, P80, P95 = (T[f"Poda {s} % + fine-tuning (.keras)"] for s in (50, 80, 95))
OX = T["ONNX float32 (ONNX Runtime)"]
OXR = next(f for k, f in T.items() if k.startswith("ONNX float32 + embedding"))
ELEG = T["ONNX int8 dinámico + embedding recortado"]
pct = lambda v: f"{v * 100:.2f} %".replace(".", ",")
n = lambda v, d=1: f"{v:.{d}f}".replace(".", ",")
leer = lambda ruta: open(ruta, encoding="utf-8").read().strip() if os.path.exists(ruta) else "(pendiente)"

ROJO = RGBColor(0xEB, 0x2E, 0x2A)  # rojo INACAP (mismo del informe de la Ev3)
doc = Document()
for sec in doc.sections:
    sec.top_margin = sec.bottom_margin = Cm(2.5); sec.left_margin = sec.right_margin = Cm(2.5)
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
st.font.size = Pt(11)
st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
st.paragraph_format.line_spacing = 1.15
for nombre, tam in [("Heading 1", 16), ("Heading 2", 13)]:
    hs = doc.styles[nombre]
    hs.font.name = "Calibri"; hs.font.size = Pt(tam); hs.font.bold = True; hs.font.color.rgb = ROJO
    rf = hs.element.rPr.rFonts
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rf.attrib.pop(qn(a), None)
    rf.set(qn("w:ascii"), "Calibri"); rf.set(qn("w:hAnsi"), "Calibri")
    hs.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT


def campo_pagina(par):
    for tipo, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        r = par.add_run()
        if tipo:
            e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tipo)
        else:
            e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt
        r._r.append(e); r.font.size = Pt(9)


sec = doc.sections[0]
sec.different_first_page_header_footer = True  # la portada va sin encabezado ni pie
hp = sec.header.paragraphs[0]; hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
hp.add_run().add_picture("evidencias/logo_inacap.png", width=Cm(5))
fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = fp.add_run("Machine Learning  ·  Evaluación Sumativa 4  ·  Benjamín Figueroa – Raphael Cid  ·  Página ")
r.font.size = Pt(9); r.font.color.rgb = RGBColor(0x59, 0x59, 0x59)
campo_pagina(fp)


def sombrear(celda, color):
    tc = celda._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), color)
    tc.append(s)


def tabla(enc, filas, resaltar=None, chica=False):
    t = doc.add_table(rows=1, cols=len(enc))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for c, txt in zip(t.rows[0].cells, enc):
        c.text = ""
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
        r = c.paragraphs[0].add_run(txt); r.bold = True; r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        if chica: r.font.size = Pt(8.5)
        sombrear(c, "EB2E2A")
    for i, f in enumerate(filas):
        cells = t.add_row().cells
        for c, txt in zip(cells, f):
            c.text = ""
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = c.paragraphs[0].add_run(str(txt))
            if chica: r.font.size = Pt(8.5)
            if resaltar is not None and i == resaltar:
                r.bold = True; sombrear(c, "FBE9E7")
    doc.add_paragraph()
    return t


def consola(texto, titulo=None):
    if titulo:
        p = doc.add_paragraph(); r = p.add_run(titulo); r.italic = True; r.font.size = Pt(9)
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    c = t.rows[0].cells[0]
    sombrear(c, "F2F2F2")
    c.text = ""
    for i, linea in enumerate(texto.splitlines()):
        p = c.paragraphs[0] if i == 0 else c.add_paragraph()
        p.paragraph_format.space_after = Pt(0); p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(linea); r.font.name = "Consolas"; r.font.size = Pt(7.5)
    doc.add_paragraph()


def h(txt, nivel=1):
    doc.add_heading(txt, nivel)


def p(txt, negrita=None):
    par = doc.add_paragraph()
    if negrita:
        par.add_run(negrita).bold = True
    par.add_run(txt)
    return par


def vinetas(items):
    for it in items:
        doc.add_paragraph(it, style="List Bullet")


# ------------------------------------------------------------------ portada
for _ in range(2):
    doc.add_paragraph()
lp = doc.add_paragraph(); lp.alignment = WD_ALIGN_PARAGRAPH.CENTER
lp.add_run().add_picture("evidencias/logo_inacap.png", width=Cm(11))
for _ in range(3):
    doc.add_paragraph()
tp = doc.add_paragraph(); tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = tp.add_run("Evaluación Sumativa 4"); r.font.size = Pt(30); r.font.color.rgb = ROJO
borde = OxmlElement("w:pBdr"); b = OxmlElement("w:bottom")
for k, v in (("w:val", "single"), ("w:sz", "6"), ("w:space", "6"), ("w:color", "595959")):
    b.set(qn(k), v)
borde.append(b); tp._p.get_or_add_pPr().append(borde)
for txt, tam, neg in [("Implementación en producción del clasificador LSTM de comentarios", 14, False),
                      ("", 11, False),
                      ("Asignatura: Machine Learning (TIEL26)", 12, False),
                      ("Unidad de aprendizaje: Implementación modelo Deep Learning", 12, False),
                      ("Carrera: Ingeniería en Informática", 12, False),
                      ("", 11, False),
                      ("Integrantes: Benjamín Figueroa – Raphael Cid", 12, True),
                      ("Docente: Enso Guidotti", 12, False),
                      ("Fecha: 10 de diciembre de 2026", 12, False)]:
    par = doc.add_paragraph(); par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = par.add_run(txt); r.font.size = Pt(tam); r.bold = neg
doc.add_page_break()

# índice de contenidos (Word lo completa al abrir: clic derecho > Actualizar campo)
ip = doc.add_paragraph(); r = ip.add_run("Índice"); r.bold = True; r.font.size = Pt(16); r.font.color.rgb = ROJO
par = doc.add_paragraph()
for tipo, txt in (("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None), ("end", None)):
    r = par.add_run()
    if tipo:
        e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), tipo)
        if tipo == "begin": e.set(qn("w:dirty"), "true")
    else:
        e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt
    r._r.append(e)
doc.add_page_break()

# ------------------------------------------------------------------ 1. punto de partida
h("1. Punto de partida")
p("Se parte del modelo LSTM de la Evaluación 3 (modelo_resenas_unidad3.keras), sin reentrenarlo ni modificar el "
  "dataset. El conjunto de prueba se reconstruye con el mismo código de la Ev3: train_test_split con test_size=0,2, "
  f"stratify=y y random_state=42 sobre comentarios_ampliado.csv, lo que da {R['n_test']} comentarios de prueba "
  "(100 por clase). Como el vectorizador (TextVectorization) quedó guardado dentro del .keras, no hubo que "
  f"reconstruirlo: se exportó su vocabulario ({R['vocab']} tokens) a vocabulario.json. El accuracy reproducido sobre "
  f"X_test es {pct(R['acc_base'])}, idéntico al informado en la Ev3 (293 de 300).")
p("Equipo de medición: ", None).runs[0].bold = True
tabla(["Componente", "Valor"], [
    ["CPU", EQ["cpu"] + " (todas las mediciones con 1 hilo)"],
    ["Memoria", f"{EQ['ram_gb']} GB"],
    ["Sistema operativo", EQ["so"]],
    ["Software", f"Python {EQ['python']}, TensorFlow {EQ['tensorflow']}, Keras {EQ['keras']}, "
                 f"tf2onnx {EQ['tf2onnx']}, ONNX Runtime {EQ['onnxruntime']}"],
])
p("Método de latencia: un comentario por invocación, 30 llamadas de calentamiento y luego 300 repeticiones "
  "medidas con time.perf_counter(); se reporta el promedio y el percentil 95 en milisegundos. TensorFlow se "
  "limitó a 1 hilo (intra_op e inter_op), el intérprete de TFLite se creó con num_threads=1 y ONNX Runtime con "
  "intra_op_num_threads=1.")
tabla(["Métrica (línea base)", "Valor"], [
    ["Accuracy X_test", pct(BASE["accuracy"])],
    ["Parámetros", f"{R['parametros']:,}".replace(",", ".")],
    ["Tamaño en disco (.keras, incluye estado del optimizador)", f"{n(BASE['tam_kb'])} KB"],
    ["Tamaño de referencia (TFLite float32 sin optimizar)", f"{n(F32['tam_kb'])} KB"],
    ["Latencia Keras: media / p95", f"{n(BASE['lat_media_ms'], 2)} ms / {n(BASE['lat_p95_ms'], 2)} ms"],
    ["Latencia TFLite float32: media / p95", f"{n(F32['lat_media_ms'], 2)} ms / {n(F32['lat_p95_ms'], 2)} ms"],
])
p("La latencia del modelo Keras es alta porque cada llamada pasa por el modo eager de TensorFlow, incluye la "
  "búsqueda del texto en el vocabulario y arrastra toda la maquinaria de entrenamiento; el mismo cálculo en el "
  "intérprete de TFLite toma una fracción de milisegundo. Esa diferencia ya muestra el trecho entre el notebook y "
  "producción.")

# ------------------------------------------------------------------ 2. optimización
h("2. Optimización")
h("2.1 Cuantificación post-entrenamiento (TFLite)", 2)
p("La LSTM con tamaño de lote dinámico no se convierte a TFLite, así que se reconstruyó el modelo sobre enteros "
  "(Embedding → LSTM → Dense → Dense, con los mismos pesos) con batch fijo = 1. Se generaron tres archivos: float32 "
  "sin optimizar (referencia), dynamic range (pesos en int8, tf.lite.Optimize.DEFAULT) y float16. Cada uno se "
  "evaluó sobre los 300 comentarios de X_test con el intérprete de TFLite, uno por uno.")
tabla(["Variante", "Accuracy", "Tamaño", "% de la ref.", "Media", "p95"], [
    [k, pct(f["accuracy"]), f"{n(f['tam_kb'])} KB", f"{n(f['pct_ref'])} %", f"{n(f['lat_media_ms'], 2)} ms",
     f"{n(f['lat_p95_ms'], 2)} ms"] for k, f in [("TFLite float32", F32), ("TFLite dynamic range", DR),
                                                ("TFLite float16", F16)]])
p(f"Dynamic range reduce el archivo a un {n(DR['pct_ref'])} % de la referencia sin perder ni un acierto, pero "
  "la latencia prácticamente no cambia (ver análisis, pregunta a).")

h("2.2 Poda por magnitud con fine-tuning", 2)
p("Se pusieron en cero los pesos de menor valor absoluto de cada matriz (embedding, kernel y recurrente de la LSTM "
  "y las dos densas; los sesgos no se podan) para tres niveles de sparsity: 50 %, 80 % y 95 % (este último solo "
  "para la prueba de regresión de la CI). Luego se hicieron 3 épocas de fine-tuning con Adam sobre X_train, "
  "volviendo a aplicar la máscara después de cada época para que los ceros se mantengan.")
tabla(["Sparsity objetivo", "Sparsity real", "Acc. sin fine-tuning", "Acc. con fine-tuning", ".keras en disco",
       "gzip .keras", "Pesos (.h5)", "gzip pesos"],
      [[f"{s} %", pct(f["sparsity_real"]), pct(f["acc_sin_ft"]), pct(f["accuracy"]), f"{n(f['tam_kb'])} KB",
        f"{n(f['gzip_kb'])} KB", f"{n(f['pesos_kb'])} KB", f"{n(f['gzip_pesos_kb'])} KB"]
       for s, f in [(50, P50), (80, P80), (95, P95)]]
      + [["0 % (base)", "0,00 %", pct(R["acc_base"]), "—", "—", "—", f"{n(R['pesos_base_kb'])} KB",
          f"{n(R['gzip_base_kb'])} KB"]], chica=True)
p(f"La poda al 80 % deja el accuracy en {pct(P80['accuracy'])} después del fine-tuning, pero el archivo pesa lo "
  "mismo que sin podar: un cero en float32 ocupa los mismos 4 bytes que cualquier otro número. Solo al comprimir "
  f"con gzip se nota el ahorro ({n(P80['gzip_pesos_kb'])} KB frente a {n(R['gzip_base_kb'])} KB de los pesos sin "
  "podar). El .keras podado pesa más que el original porque incluye el estado de Adam del fine-tuning, que es denso. "
  f"La latencia tampoco baja (p95 de {n(P80['lat_p95_ms'], 1)} ms, igual que la base), porque las operaciones "
  "densas multiplican igual los ceros.")

h("2.3 Conversión a ONNX y ONNX Runtime", 2)
p("Con Keras 3 tf2onnx.convert.from_keras falla, así que se envolvió el modelo en un tf.function con entrada "
  "(None, 20) int32 y se usó tf2onnx.convert.from_function con opset 17. El archivo se ejecuta con ONNX Runtime "
  "(1 hilo) y se comparó contra Keras en todo X_test.")
p("Además se probaron dos mejoras sobre el ONNX: (1) recortar el Embedding a las filas del vocabulario real "
  f"({R['vocab']} de 2.000; los índices mayores nunca aparecen porque el vectorizador no puede generarlos), lo que "
  "no cambia ninguna predicción; y (2) cuantificación dinámica de ONNX Runtime (quantize_dynamic, pesos int8), "
  "equivalente al dynamic range de TFLite.")
tabla(["Variante", "Accuracy", "Misma clase que Keras", "Tamaño", "Media", "p95"], [
    [k, pct(f["accuracy"]), "Sí, 300/300" if f.get("misma_clase_que_keras") else "No", f"{n(f['tam_kb'])} KB",
     f"{n(f['lat_media_ms'], 2)} ms", f"{n(f['lat_p95_ms'], 2)} ms"]
    for k, f in [("ONNX float32", OX), ("ONNX float32 + embedding recortado", OXR),
                 ("ONNX int8 dinámico + embedding recortado", ELEG)]])

# ------------------------------------------------------------------ 3. comparación
h("3. Comparación y decisión")
p(f"Criterios: calidad = accuracy ≥ {pct(R['acc_base'] - 0.02)} (base − 2 pp); velocidad = p95 ≤ 20 ms con 1 hilo; "
  f"recursos = artefacto ≤ 50 % de {n(R['ref_tflite_f32_kb'])} KB (TFLite float32) = "
  f"{n(R['ref_tflite_f32_kb'] / 2)} KB.")
orden = list(T.values())
ok = lambda b: "✔" if b else "✘"
ARCH = {"Base Keras (.keras, con optimizador)": "modelo_resenas_unidad3.keras",
        "TFLite float32 (referencia)": "artefactos/modelo_f32.tflite",
        "TFLite dynamic range (int8)": "artefactos/modelo_dr.tflite", "TFLite float16": "artefactos/modelo_f16.tflite",
        "Poda 50 % + fine-tuning (.keras)": "artefactos/podado_50.keras",
        "Poda 80 % + fine-tuning (.keras)": "artefactos/podado_80.keras",
        "Poda 95 % + fine-tuning (.keras)": "artefactos/podado_95.keras",
        "ONNX float32 (ONNX Runtime)": "artefactos/modelo.onnx", OXR["variante"]: "artefactos/modelo_recortado.onnx",
        ELEG["variante"]: "artefactos/modelo_int8.onnx"}
gzkb = lambda v: f"{n(len(gzip.compress(open(ARCH[v], 'rb').read())) / 1024)}"
tabla(["Variante", "Acc. X_test", "Δ vs base", "Tamaño (KB)", "Tamaño gzip (KB)", "% ref.", "Media (ms)", "p95 (ms)",
       "Calidad / Veloc. / Recursos", "¿Cumple los 3?"],
      [[f["variante"], pct(f["accuracy"]), f"{n(f['dif_pp'], 2)} pp", n(f["tam_kb"]), gzkb(f["variante"]),
        f"{n(f['pct_ref'])} %", n(f["lat_media_ms"], 2), n(f["lat_p95_ms"], 2),
        f"{ok(f['ok_calidad'])} {ok(f['ok_velocidad'])} {ok(f['ok_recursos'])}",
        "Sí" if f["ok_calidad"] and f["ok_velocidad"] and f["ok_recursos"] else "No"] for f in orden],
      resaltar=orden.index(ELEG), chica=True)
p("El tamaño gzip de las variantes .keras incluye el estado del optimizador (Adam); para la poda, la tabla de la "
  "sección 2.2 muestra el gzip de solo los pesos, que es donde se ve el efecto de los ceros.")
p("Variante elegida: ONNX int8 dinámico con embedding recortado (modelo.onnx, "
  f"{n(ELEG['tam_kb'])} KB).", None).runs[0].bold = True
vinetas([
    f"Cumple los tres criterios: mismo accuracy que la base ({pct(ELEG['accuracy'])}, predice la misma clase que "
    f"Keras en los 300 comentarios), p95 de {n(ELEG['lat_p95_ms'], 2)} ms (10 veces bajo el límite) y "
    f"{n(ELEG['pct_ref'])} % del tamaño de referencia.",
    "TFLite dynamic range también cumple y es algo más rápido, pero para ejecutarlo sin TensorFlow hay que instalar "
    "otro runtime (LiteRT / tflite-runtime) y la LSTM quedó atada a batch = 1. ONNX Runtime pesa mucho menos que "
    "TensorFlow, acepta lotes de cualquier tamaño y es el estándar que se puede servir igual en local o en la nube.",
    "El servidor de la tienda tiene 1 vCPU y poca memoria compartida: el proceso del servicio solo carga numpy, "
    "onnxruntime y FastAPI (sin los cientos de MB de TensorFlow), y con ~1,4 ms por comentario un solo núcleo "
    "atiende cientos de comentarios por segundo, suficiente para un día de campaña de descuentos.",
    "Las variantes podadas se descartan: no reducen ni el tamaño en disco ni la latencia, y su única ventaja (gzip) "
    "no aplica al cargar el modelo en memoria.",
])

# ------------------------------------------------------------------ 4. plan
h("4. Plan de acción de implementación")
h("4.1 Alternativas de despliegue", 2)
tabla(["Criterio", "Servidor local de la tienda (1 vCPU)",
       "Nube: servicio cloud de ML (p. ej. Vertex AI / SageMaker endpoint)", "Edge (navegador / app con ONNX Runtime Web)"], [
    ["Latencia", "~1,4 ms de modelo + red interna: la más baja", "Modelo igual de rápido, pero suma la latencia a "
     "Internet (decenas de ms) y arranque en frío si escala a cero", "Sin red, pero depende del equipo del cliente; "
     "no sirve para redes sociales ni marketplace (no corren nuestro código)"],
    ["Costo", "Cero adicional: el servidor ya existe; el modelo usa < 50 KB y un núcleo casi ocioso",
     "Pago por hora de endpoint dedicado (decenas de USD al mes aunque no haya tráfico) o por invocación",
     "Cero de servidor, pero hay que mantener versiones en cada canal"],
    ["Privacidad de clientes", "Los comentarios no salen de la infraestructura de la tienda (Ley 19.628)",
     "Los textos viajan a un tercero; se necesita contrato, región y anonimización",
     "Buena para el sitio web, pero el modelo y el vocabulario quedan expuestos al público"],
    ["Disponibilidad", "Un solo servidor: si se cae, se cae el servicio; se mitiga con reinicio automático y cola",
     "Alta, con autoescalado ante picos de campañas", "Alta para el sitio web; no cubre los otros canales"],
    ["Mantención", "La hace el equipo: actualizar dependencias, monitoreo propio",
     "El proveedor gestiona infraestructura; más configuración inicial y dependencia del proveedor",
     "Cada actualización depende de que el cliente recargue la app/página"],
], chica=True)
p("Recomendación: servidor local, sirviendo el modelo ONNX con FastAPI. ", None).runs[0].bold = True
doc.paragraphs[-1].add_run(
    "El modelo es tan liviano (47 KB, ~1,4 ms) que no justifica pagar un endpoint cloud; los comentarios de clientes "
    "no salen de la tienda y el servidor existente alcanza con holgura incluso en campañas. Como el artefacto es "
    "ONNX y el servicio no depende de nada específico del servidor, si el tráfico crece se puede mover el mismo "
    "contenedor a la nube (Cloud Run o un endpoint de ML) sin tocar el modelo. Edge computing se descarta como "
    "solución principal porque solo cubre el sitio web.")

h("4.2 Pasos y responsables", 2)
tabla(["#", "Paso", "Responsable", "Resultado"], [
    ["1", "Medir línea base y variantes; elegir modelo (optimizar.py)", "Raphael Cid", "resultados.json, modelo.onnx"],
    ["2", "Exportar vocabulario y verificar vectorizado sin TensorFlow", "Benjamín Figueroa", "verificar_vectorizado.py: 0 diferencias"],
    ["3", "Implementar servicio FastAPI con /clasificar y /salud", "Benjamín Figueroa", "app.py"],
    ["4", "Pruebas automáticas y pipeline de GitHub Actions", "Raphael Cid", "tests/, ci.yml en verde"],
    ["5", "Instalar en el servidor como servicio (systemd o contenedor) con 1 worker y reinicio automático", "Benjamín Figueroa", "Servicio en puerto interno"],
    ["6", "Conectar sitio web, redes sociales y marketplace al endpoint (cola si el servicio no responde)", "Raphael Cid", "Comentarios clasificados al llegar"],
    ["7", "Monitoreo, revisión semanal de muestras y procedimiento de rollback documentado", "Ambos", "Tablero y bitácora"],
])
h("4.3 Riesgos principales", 2)
vinetas([
    "Comentarios reales distintos a las plantillas (la Ev3 mostró 6/8 con comentarios propios): el accuracy real "
    "puede ser menor al 97,67 %. Mitigación: revisar a mano una muestra semanal y reentrenar con comentarios reales.",
    "Diferencia de vectorizado entre entrenamiento y servicio (tildes, mayúsculas, signos): mitigado con la "
    "verificación contra TextVectorization y un test en la CI.",
    "Pico de tráfico en campañas compitiendo con otros servicios por la única vCPU: 1 hilo, límite de 1.000 "
    "caracteres por comentario y cola de reintento en los canales.",
    "Caída del servidor: reinicio automático y los canales guardan los comentarios pendientes para clasificarlos después.",
    "Que una versión nueva del modelo empeore sin que nadie lo note: la CI bloquea modelos que no cumplen los umbrales.",
])
h("4.4 Monitoreo en operación", 2)
vinetas([
    "Técnico: GET /salud cada minuto, latencia p95 y tasa de errores 4xx/5xx por hora (logs de uvicorn).",
    "Del modelo: distribución de clases por día (un salto de 'malo' puede ser un problema real o del modelo), "
    "porcentaje de palabras desconocidas ([UNK]) por comentario como señal de cambio de vocabulario, y probabilidad "
    "máxima promedio (si baja, el modelo está menos seguro).",
    "De calidad: el equipo de atención etiqueta a mano 50 comentarios a la semana y se compara con el modelo.",
])
h("4.5 Vuelta a una versión anterior", 2)
p("Cada versión del modelo se guarda en el repositorio con un tag (por ejemplo modelo-v1) junto a su vocabulario, "
  "porque modelo y vocabulario solo funcionan juntos. El servicio lee la ruta del modelo desde la variable de "
  "entorno MODELO: volver atrás es apuntarla al archivo de la versión anterior (o hacer git revert / checkout del "
  "tag) y reiniciar el servicio, lo que toma segundos. La CI corre de nuevo sobre la versión restaurada para "
  "confirmar que vuelve a pasar.")
h("4.6 ¿Para qué sirve ONNX frente al formato propio de cada librería?", 2)
p("El .keras solo lo abre Keras/TensorFlow y guarda cosas que no se necesitan para predecir (estado del "
  "optimizador, configuración de entrenamiento). ONNX describe el modelo como un grafo de operaciones estándar con "
  "sus pesos, independiente de la librería con que se entrenó. Eso permite entrenar en TensorFlow y ejecutar con "
  "ONNX Runtime, un motor pequeño y optimizado para inferencia que existe para Python, C#, Java, JavaScript o "
  "móviles; aplicar optimizaciones genéricas (como la cuantificación dinámica que usamos); y cambiar la librería de "
  "entrenamiento en el futuro sin rehacer el servicio. En nuestro caso significó sacar TensorFlow del servidor.")

# ------------------------------------------------------------------ 5. implementación y CI
h("5. Implementación y CI")
h("5.1 Servicio", 2)
p("app.py (FastAPI) carga modelo/modelo.onnx y modelo/vocabulario.json al iniciar. POST /clasificar recibe "
  "{\"texto\": \"...\"} y devuelve la clase y las tres probabilidades; GET /salud devuelve el estado y el modelo "
  "cargado. Las entradas inválidas (texto vacío, solo espacios, sin campo texto, tipo distinto de string o más de "
  "1.000 caracteres) se rechazan con error 422 y un mensaje claro. Se ejecuta con: uvicorn app:app --port 8000.")
p("El vectorizado replica TextVectorization sin TensorFlow: pasa a minúsculas, quita los mismos signos de "
  "puntuación, separa por espacios, busca cada palabra en el vocabulario (1 = [UNK]), corta en 20 y rellena con 0. "
  "Un detalle encontrado: tf.strings.lower solo pasa a minúsculas las letras ASCII, así que 'ÉXITO' queda 'Éxito' "
  "y no 'éxito'. Si el servicio usara str.lower() de Python, esas palabras tendrían otro índice; por eso se trabaja "
  "sobre los bytes UTF-8 igual que TensorFlow.")
p("Instrucciones para ejecutar el servicio (local, Windows/Linux/macOS con Python 3.10 o superior):", None).runs[0].bold = True
consola("git clone https://github.com/figueescoliosis/ev4-clasificador-comentarios.git\n"
        "cd ev4-clasificador-comentarios          (o descomprimir el .zip entregado y entrar a la carpeta)\n"
        "python -m venv .venv\n"
        ".venv\\Scripts\\activate                     (Linux/macOS: source .venv/bin/activate)\n"
        "pip install -r requirements.txt\n"
        "uvicorn app:app --port 8000               -> documentación interactiva en http://127.0.0.1:8000/docs\n"
        "python demo_servicio.py                   (en otra terminal: prueba con los 8 comentarios propios)\n"
        "pytest -v                                 (pruebas automáticas, las mismas que corre la CI)\n\n"
        "Reproducir la optimización (requiere TensorFlow, Python 3.12):\n"
        "pip install -r requirements-optimizacion.txt\n"
        "python optimizar.py && python verificar_vectorizado.py && python informe.py")
consola(leer("evidencias/verificacion_vectorizado.txt"), "Verificación del vectorizado contra TextVectorization (verificar_vectorizado.py):")
consola(leer("evidencias/demo_servicio.txt"), "Servicio levantado con uvicorn y probado por HTTP con los 8 comentarios propios de la Ev3 (demo_servicio.py):")
p("El servicio predice las mismas clases que el modelo de la Ev3 en probar.py (6 de 8, mismos aciertos y mismos "
  "fallos). Las probabilidades se mueven levemente (por ejemplo 0,51/0,45 pasa a 0,53/0,44) por el redondeo de "
  "los pesos a int8, sin cambiar ninguna clase.")

h("5.2 Integración continua", 2)
p(f"Repositorio: {CI.get('repo', '(pendiente)')}. El workflow .github/workflows/ci.yml corre en cada push y pull "
  "request en ubuntu-latest con Python 3.12: instala solo requirements.txt (sin TensorFlow) y ejecuta pytest. "
  "Las pruebas (tests/test_servicio.py) verifican:")
tabla(["Prueba", "Qué verifica", "Umbral y justificación"], [
    ["test_salud", "GET /salud responde 200 y estado ok", "—"],
    ["test_formato_respuesta", "Campos clase y probabilidades, clase válida, probabilidades suman 1 y la clase es la de mayor probabilidad", "—"],
    ["test_entradas_invalidas", "Vacío, solo espacios, sin campo, número y > 1.000 caracteres → 422", "—"],
    ["test_vectorizado", "65 casos (15 especiales con tildes/signos + 50 de X_test) dan los mismos ids que TextVectorization", "Igualdad exacta"],
    ["test_accuracy_minima", "Accuracy sobre un subconjunto fijo de 150 comentarios de X_test", "≥ 0,95: la base logra 0,98 (147/150) en este subconjunto; se toleran ~2 pp como en el criterio de calidad"],
    ["test_latencia_p95", "p95 de 200 peticiones HTTP completas (incluye FastAPI)", "≤ 20 ms: criterio de velocidad"],
    ["test_tamano_modelo", "Tamaño del archivo del modelo", "≤ 82 KB: 50 % de la referencia TFLite float32"],
], chica=True)
if os.path.exists("evidencias/github_actions.jpg"):
    from docx.shared import Cm
    doc.add_picture("evidencias/github_actions.jpg", width=Cm(16))
    par = doc.add_paragraph(); r = par.add_run("Historial de GitHub Actions: #1 exitosa, #2 fallida a propósito con el "
                                               "modelo podado al 95 %, #3 exitosa después de revertir."); r.italic = True; r.font.size = Pt(9)
for clave, titulo in [("ok", "Ejecución exitosa"), ("falla", "Ejecución fallida provocada a propósito")]:
    e = CI.get(clave, {})
    p(f"{titulo}: ", None).runs[0].bold = True
    doc.paragraphs[-1].add_run(f"{e.get('descripcion', '(pendiente)')} {e.get('url', '')}")
    if e.get("log"):
        consola(e["log"])

# ------------------------------------------------------------------ 6. análisis
h("6. Análisis")
p("", "(a) ¿Qué hace la cuantificación, qué se sacrifica y por qué la mejora de velocidad es menor a la esperada?")
p("La cuantificación guarda los pesos con menos bits: en dynamic range cada matriz pasa de float32 (4 bytes por "
  "número) a int8 (1 byte) más una escala para volver al valor aproximado. Lo que se sacrifica es precisión: cada "
  "peso queda redondeado a uno de 256 valores posibles, y en modelos sensibles eso puede cambiar algunas "
  f"predicciones. En el nuestro no cambió ninguna ({pct(DR['accuracy'])} igual que la base) y el archivo bajó a "
  f"un {n(DR['pct_ref'])} %. Pero la velocidad casi no cambió ({n(F32['lat_media_ms'], 2)} ms contra "
  f"{n(DR['lat_media_ms'], 2)} ms): el modelo tiene solo ~39 mil parámetros, así que el cálculo en sí es mínimo y la "
  "mayor parte del tiempo se va en el costo fijo de cada llamada (copiar la entrada, invocar el intérprete, los 20 "
  "pasos secuenciales de la LSTM, que no se pueden paralelizar). Además, en dynamic range las activaciones siguen en "
  "float y hay que convertir entre int8 y float en cada capa. La cuantificación brilla en modelos grandes, donde "
  "leer los pesos de memoria es el cuello de botella.")
p("", "(b) ¿Por qué un modelo podado al 80 % no pesa 80 % menos ni responde más rápido, y por qué puede caer al azar sin fine-tuning?")
p(f"Podar pone pesos en cero, pero no los saca de la matriz: la matriz sigue teniendo las mismas dimensiones y un "
  f"cero en float32 ocupa 4 bytes igual que cualquier número. Por eso el archivo pesa lo mismo; solo un compresor "
  f"como gzip aprovecha las secuencias de ceros ({n(P80['gzip_pesos_kb'])} KB contra {n(R['gzip_base_kb'])} KB). "
  "Y la CPU multiplica igual los ceros en una operación densa, así que la velocidad no cambia; para ganar tiempo "
  "habría que usar formatos y operaciones dispersas o poda estructurada (eliminar neuronas completas). Sin "
  f"fine-tuning el modelo pierde de golpe la mayoría de sus conexiones y las que quedan estaban ajustadas para "
  f"trabajar junto con las eliminadas: al 80 % bajamos a {pct(P80['acc_sin_ft'])} y al 95 % a "
  f"{pct(P95['acc_sin_ft'])}, que es exactamente el azar con 3 clases balanceadas (el modelo predice siempre la misma "
  "clase). El fine-tuning deja que los pesos restantes se reacomoden: el 80 % volvió a "
  f"{pct(P80['accuracy'])}, pero el 95 % solo llegó a {pct(P95['accuracy'])} porque quedan demasiado pocos pesos.")
p("", "(c) Si clasifica bien en el notebook pero peor en el servicio, ¿qué pudo fallar y qué detectaría la CI?")
p("La causa más probable es que el servicio no transforme el texto igual que en el entrenamiento: pasar a "
  "minúsculas también las letras con tilde (nosotros lo encontramos: TensorFlow no lo hace), quitar signos distintos "
  "(¿, ¡), usar otro vocabulario o uno desordenado, un largo distinto de 20, rellenar a la izquierda en vez de a la "
  "derecha, o confundir el orden de las clases (bueno, malo, neutro). También puede ser que se cargó otro archivo de "
  "modelo o que el vocabulario no corresponde a ese modelo. Ninguno de estos errores lanza una excepción: el servicio "
  "responde con formato correcto pero predice peor.")
p("La CI detecta lo que se puede comprobar con datos fijos: cambios en el vectorizado (el test compara ids con "
  "TextVectorization), un modelo o vocabulario equivocado o degradado (el accuracy del subconjunto baja, como en la "
  "falla provocada con el modelo podado al 95 %), respuestas mal formadas, entradas inválidas aceptadas, modelos "
  "más pesados o más lentos. Lo que no detecta: que los comentarios reales de los clientes sean distintos a los del "
  "dataset (data drift), que cambie el lenguaje con el tiempo, problemas de la máquina real (la CI corre en otro "
  "equipo, con otra carga) ni errores en el dataset original, porque el subconjunto de prueba sale de las mismas "
  "plantillas. Para eso está el monitoreo en operación.")

# ------------------------------------------------------------------ 7. conclusión
h("7. Conclusión")
p("Aprendimos que llevar el modelo a producción no consiste en mejorar el accuracy, sino en quitarle todo lo que "
  "no hace falta para predecir: pasar de un .keras de 503 KB que tarda más de 100 ms por comentario a un ONNX de 47 KB "
  "que responde en ~1,4 ms, con exactamente las mismas predicciones y sin TensorFlow. También aprendimos que hay que "
  "medir antes de afirmar: la poda no redujo ni el tamaño ni la latencia, y la cuantificación no aceleró el modelo. "
  "Con más tiempo agregaríamos comentarios reales al conjunto de prueba de la CI, probaríamos poda estructurada y "
  "dejaríamos el servicio en un contenedor con monitoreo automático de la distribución de clases.")

doc.save("Informe_Ev4.docx")
print("Informe_Ev4.docx generado")
