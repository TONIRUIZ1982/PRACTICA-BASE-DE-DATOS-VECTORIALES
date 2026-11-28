"""Build the report and SVG from a completed official run (no placeholder metrics)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.graphics import renderSVG
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .diagnostics import select_error_cases
from .report_truncation import append_truncation
from .reports import write_json

FONT_DIR = Path(reportlab.__file__).resolve().parent / "fonts"
for registered, bundled in (("AurumSans", "Vera.ttf"), ("AurumSans-Bold", "VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(registered, str(FONT_DIR / bundled)))
pdfmetrics.registerFontFamily("AurumSans", normal="AurumSans", bold="AurumSans-Bold")

INK = colors.HexColor("#142934")
TEAL = colors.HexColor("#07685F")
PALE = colors.HexColor("#EAF3EF")
MUTED = colors.HexColor("#425F69")
LABELS = {"bm25": "BM25 léxico", "dense": "E5 denso", "hybrid": "E5 + BM25 (RRF)"}

styles = {
    "kicker": ParagraphStyle(
        "kicker", fontName="AurumSans-Bold", fontSize=9, leading=13, textColor=TEAL, spaceAfter=13
    ),
    "title": ParagraphStyle(
        "title", fontName="AurumSans-Bold", fontSize=29, leading=33, textColor=INK, spaceAfter=14
    ),
    "h2": ParagraphStyle(
        "h2",
        fontName="AurumSans-Bold",
        fontSize=13,
        leading=17,
        textColor=TEAL,
        spaceBefore=12,
        spaceAfter=5,
    ),
    "body": ParagraphStyle(
        "body",
        fontName="AurumSans",
        fontSize=11.2,
        leading=16.2,
        alignment=TA_LEFT,
        textColor=INK,
        spaceAfter=8,
    ),
    "small": ParagraphStyle(
        "small", fontName="AurumSans", fontSize=9, leading=12, textColor=MUTED, spaceAfter=6
    ),
}


def diagram(for_svg=False):
    normal = "Helvetica" if for_svg else "AurumSans"
    bold = "Helvetica-Bold" if for_svg else "AurumSans-Bold"
    scene = Drawing(478, 225)
    nodes = [
        (8, 145, 140, "01 / Datos oficiales", "CSV + manifiesto", "UUIDv5 · SHA-256"),
        (174, 145, 140, "02 / Representación", "E5 multilingüe ONNX", "384D · media + L2"),
        (340, 145, 140, "03 / Qdrant", "HNSW + coseno", "Marca indexada · SDK"),
        (8, 38, 140, "04 / Controles", "Idempotencia · reinicio", "Replay en otra colección"),
        (174, 38, 140, "05 / Referencias", "BM25 · exacta NumPy", "Juicios ESCI de desarrollo"),
        (340, 38, 140, "06 / Salidas", "Ranking y duplicados", "CSV · métricas · informe"),
    ]
    for x, y, w, title, first, second in nodes:
        scene.add(Rect(x, y, w, 62, rx=7, ry=7, fillColor=PALE, strokeColor=None))
        scene.add(String(x + 9, y + 43, title, fontName=bold, fontSize=10, fillColor=TEAL))
        scene.add(String(x + 9, y + 26, first, fontName=normal, fontSize=9, fillColor=INK))
        scene.add(String(x + 9, y + 12, second, fontName=normal, fontSize=8, fillColor=MUTED))

    def arrow(x1, y1, x2, y2):
        scene.add(Line(x1, y1, x2, y2, strokeColor=TEAL, strokeWidth=1.3))
        if x2 == x1:
            scene.add(
                Polygon([x2, y2, x2 - 3, y2 + 6, x2 + 3, y2 + 6], fillColor=TEAL, strokeColor=None)
            )
        else:
            scene.add(
                Polygon([x2, y2, x2 - 6, y2 - 3, x2 - 6, y2 + 3], fillColor=TEAL, strokeColor=None)
            )

    arrow(149, 177, 172, 177)
    arrow(315, 177, 338, 177)
    arrow(410, 143, 410, 103)
    arrow(78, 143, 78, 103)
    arrow(244, 143, 244, 103)
    arrow(315, 69, 338, 69)
    scene.scale(0.97, 1)
    return scene


def builder(folder, evidence_folder=None):
    def load(name):
        path = folder / name
        if not path.is_file() and evidence_folder is not None:
            path = evidence_folder / name
        return json.loads(path.read_text(encoding="utf-8"))

    m = load("metricas_desarrollo.json")
    cfg = load("configuracion_final.json")
    index = load("ingesta.json")
    events = load("eventos_y_persistencia.json")
    filt = load("filtros.json")
    rankings = load("ranking_desarrollo.json")
    dev = load("duplicados_desarrollo.json")
    if not events["restart_verified"] or not events["idempotent"]:
        raise ValueError("No se puede emitir el informe final sin replay y reinicio verificados")
    error_cases = select_error_cases(rankings, load("diagnostico_ranking.json"))
    story = []

    def p(text, style="body"):
        story.append(Paragraph(text, styles[style]))

    def section(i, title):
        if i > 1:
            story.append(PageBreak())
        p(f"BASES DE DATOS VECTORIALES  /  {i:02d}", "kicker")
        p(title, "title")

    def tab(rows, widths, compact=False):
        safe = [[Paragraph(escape(str(value)), styles["small"]) for value in row] for row in rows]
        table = Table(safe, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PALE),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4 if compact else 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3 if compact else 5),
                    ("LINEBELOW", (0, 0), (-1, 0), 1, TEAL),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor("#C5D8D5")),
                ]
            )
        )
        story.extend([table, Spacer(1, 10)])

    d = dev["calibration"]
    section(1, "Aurum Market")
    p("Búsqueda semántica y control de catálogo", "h2")
    p("Práctica de PontIA · Antonio José Ruiz Expósito", "small")
    p(
        "El reto es encontrar productos aunque el cliente no use las palabras del título, "
        "respetar restricciones como la marca y detectar altas que puedan repetir una ficha. "
        "El sistema no genera respuestas ni usa un LLM para reordenar."
    )
    p("Resultado y recomendación", "h2")
    p(
        f"En la ejecución de referencia, sobre ocho consultas de desarrollo, se seleccionó "
        f"<b>{LABELS[m['selected']]}</b> "
        f"entre los dos recorridos con componente semántico. El nDCG@10 observado fue "
        f"<b>{m['ndcg_at_10']:.3f}</b>; la fidelidad media de los vecinos aproximados frente a "
        f"la búsqueda exacta fue <b>{m['ann_recall_at_10']:.3f}</b>. La regla de duplicados obtuvo "
        f"<b>F1 {d['f1']:.3f}</b> sobre los mismos ejemplos usados para calibrar."
    )
    p(
        "El recorrido está pensado para una prueba controlada. No es todavía una validación de "
        "producción: el conjunto de desarrollo es pequeño y los juicios de la evaluación ciega "
        "no están disponibles. Antes de automatizar decisiones comerciales, ampliaría la "
        "evaluación y enviaría los posibles duplicados a revisión humana."
    )
    p("Cobertura comprobada", "h2")
    tab(
        [
            ["Control", "Resultado"],
            ["Datos oficiales", "9 archivos con SHA-256 y recuentos verificados"],
            ["Ingesta y persistencia", "15.000 fichas; doble ingesta, doble replay y reinicio"],
            ["Resultados ciegos", "120 filas de búsqueda y 14 decisiones; sin etiquetas ocultas"],
        ],
        [155, 335],
    )

    section(2, "Arquitectura y datos")
    draw = diagram()
    story.append(draw)
    renderSVG.drawToFile(diagram(for_svg=True), str(folder / "arquitectura.svg"))
    p("Contrato del catálogo", "h2")
    p(
        "El UUIDv5 oficial identifica el punto en Qdrant. El product_id comercial identifica la "
        "ficha en los resultados. Cada punto conserva título, marca, color, idioma, texto, versión "
        "y estado. Marca se normaliza con NFKC, espacios y casefold para la consulta; la "
        "grafía visible se conserva por separado. Los vacíos se mantienen como cadena vacía "
        "y no se imputan. El catálogo original no se edita."
    )
    p("Representación y recuperación", "h2")
    p(
        f"{escape(cfg['model'])}, revisión fijada, se ejecuta localmente en ONNX. Concatena título, "
        "marca, color y un extracto del texto; respeta query: y passage:; calcula media en tokens "
        f"válidos y norma L2. Se limita a {cfg['max_tokens']} tokens. Coseno alto indica más "
        "similitud; el score RRF, si se usa, expresa prioridad de ranking y no probabilidad."
    )
    p(
        "Se comparan BM25 (explicable por vocabulario), E5 denso y E5 con fusión ponderada RRF "
        "de rangos BM25. Se conservan los rankings y la configuración para repetir la elección."
    )

    section(3, "Calidad, índice y latencia")
    tab(
        [
            ["Configuración", "nDCG@10", "Recall@10", "MRR@10"],
            *[
                [LABELS[k], f"{v['ndcg@10']:.3f}", f"{v['recall@10']:.3f}", f"{v['mrr@10']:.3f}"]
                for k, v in m["comparison"].items()
            ],
        ],
        [185, 102, 102, 101],
    )
    p(
        "nDCG usa E=3, S=2, C=1, I=0. Recall y MRR usan E+S. Recall divide por todos los "
        f"positivos juzgados de cada consulta y hace media macro; su máximo teórico es "
        f"{m['recall_ceiling_at_10']:.3f} por el límite de diez resultados. Los no juzgados no "
        "aportan ganancia; no implica que sean irrelevantes."
    )
    p(
        f"Se selecciona {LABELS[m['selected']]} por nDCG y Recall de desarrollo entre las "
        "alternativas semánticas. Se prioriza el top-10, no solo el primer resultado relevante. "
        "Al reconstruir HNSW pueden variar candidatos y posiciones; la ejecución de entrega "
        "queda identificada por configuración, evidencias y hashes."
    )
    h = cfg["hnsw"]
    p("Qdrant y oráculo", "h2")
    p(
        f"Qdrant {cfg['engine_version']}; HNSW m={h['m']}, ef_construct={h['ef_construct']}, "
        f"ef_search={h['ef_search']}. Antes de medir: {index['full_second']['indexed']:,} "
        "vectores indexados y estado green. La referencia exacta ordena el producto escalar "
        "de los mismos vectores unitarios con NumPy; se comparan IDs, no nDCG. El planificador "
        "puede elegir escaneo exacto en segmentos pequeños, en especial con filtros."
    )
    p("Latencia local", "h2")
    p(
        f"Se calentaron las ocho consultas y se repitieron cinco veces. De consulta a ranking, "
        f"p50/p95: <b>{m['latency_p50_ms']:.1f} / {m['latency_p95_ms']:.1f} ms</b>; "
        f"con vector precalculado: {m['latency_precomputed_p50_ms']:.1f} / "
        f"{m['latency_precomputed_p95_ms']:.1f} ms. CPU local "
        f"({cfg['host']['logical_threads']} hilos lógicos), ONNX con {cfg['host']['embedding_threads']} "
        f"hilos, Qdrant por loopback ({cfg['engine_mode']}) y cliente secuencial. No pretende comparar proveedores."
    )

    section(4, "Filtros, cambios y duplicados")
    tab(
        [
            ["Filtro nativo", "Marca solicitada", "Resultados"],
            *[[row["workload_id"], row["filter_value"], len(row["hits"])] for row in filt],
        ],
        [130, 210, 150],
    )
    p(
        "La restricción es una condición del índice de payload de Qdrant, no un descarte posterior. "
        "Una marca inexistente devolvió cero resultados."
    )
    p("Replay aislado y lectura tras reinicio", "h2")
    p(
        "Los eventos se aplican en secuencia: ocho actualizaciones, ocho bajas y ocho altas. "
        "Dos pasadas preservaron recuento y huella de vectores y payloads. "
        "Se comprueba la visibilidad por ID y consulta tras cada escritura y se vuelve a "
        "comparar la huella tras reiniciar el servicio. Se usa otra colección para no contaminar "
        "los rankings ni los casos de calibración."
    )
    traces = events["passes"][0]["trace"]
    tab(
        [
            ["Evento y producto", "Operación", "Escritura + visibilidad en ms"],
            *[
                [
                    r["event_id"] + " / " + r["product_id"],
                    r["operation"],
                    f"{r['total_write_and_visibility_ms']:.1f}",
                ]
                for r in traces
                if r["event_id"] in {"EVT-001", "EVT-009", "EVT-017"}
            ],
        ],
        [185, 110, 195],
    )
    p("Duplicados", "h2")
    p(
        f"Modo <b>{d['rule']}</b>, umbral {d['threshold']:.5f}, seleccionado por F1 y desempate "
        f"por acierto de identidad en 14 altas etiquetadas. Precisión {d['precision']:.3f}, "
        f"recall {d['recall']:.3f}, F1 {d['f1']:.3f}; TP/FP/FN/TN: "
        f"{d['tp']}/{d['fp']}/{d['fn']}/{d['tn']}. Identidad correcta en {d['candidate_correct_tp']} "
        "verdaderos positivos. Un falso positivo demora un alta válida; un falso negativo permite "
        "publicar un duplicado. Los negativos se exportan sin candidato."
    )

    section(5, "Qué falla y qué cambiaría")
    evidence = [
        ["Consulta de desarrollo", "Evidencia y atribución"],
        *[[case["query"], case["detail"]] for case in error_cases],
    ]
    tab(evidence, [163, 312])
    p("Interpretación y próximos pasos", "h2")
    p(
        "Una ausencia en el top-10 exacto no se arregla subiendo ef_search: hay que revisar "
        "representación, truncado o disponibilidad de metadatos. Una diferencia entre exacta y "
        "aproximada sí justifica estudiar el índice y los empates en el corte. En los filtros, "
        "un resultado fuera de marca sería un incumplimiento funcional, no una cuestión del modelo."
    )
    p(
        "Para crecer: medir con un conjunto mayor, separar ajuste y validación de duplicados, "
        "añadir trazabilidad de errores por consulta, comprobar permisos de escritura y vigilar "
        "p95 y retrasos de indexación. No cambiar motor o dimensión sin una comparación reproducible."
    )
    p("Fuentes y reproducibilidad", "h2")
    p(
        "Enunciado y README_DATOS.md del caso Aurum Market (PontIA). Amazon Science, "
        "Shopping Queries Dataset (ESCI), Apache-2.0. Intfloat, ficha del modelo "
        "multilingual-e5-small. Documentación de Qdrant para HNSW y payload filters. "
        "El README del proyecto explica cómo regenerar todos los artefactos.",
        "small",
    )
    p(
        "He utilizado herramientas de IA como apoyo durante el desarrollo y la revisión del informe. "
        "Las cifras de este documento proceden de las ejecuciones registradas en las evidencias.",
        "small",
    )

    truncation_path = folder / "comparacion_truncamiento.json"
    if not truncation_path.is_file() and evidence_folder is not None:
        truncation_path = evidence_folder / "comparacion_truncamiento.json"
    if truncation_path.is_file():
        timing_path = truncation_path.with_name("coste_truncamiento_intercalado.json")
        timing = (
            json.loads(timing_path.read_text(encoding="utf-8")) if timing_path.is_file() else None
        )
        append_truncation(
            json.loads(truncation_path.read_text(encoding="utf-8")), section, p, tab, timing
        )

    def chrome(canvas, doc):
        width, height = A4
        canvas.setStrokeColor(TEAL)
        canvas.setLineWidth(2)
        canvas.line(52, height - 40, width - 52, height - 40)
        canvas.setFont("AurumSans", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(52, 33, "AURUM MARKET  /  Validación con el catálogo oficial")
        canvas.drawRightString(width - 52, 33, f"{doc.page:02d}")

    path = folder / "Informe_Aurum_Market.pdf"
    SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=52,
        leftMargin=52,
        topMargin=58,
        bottomMargin=52,
        title="Aurum Market | PontIA",
    ).build(story, onFirstPage=chrome, onLaterPages=chrome)
    write_json(folder / "casos_error_informe.json", error_cases)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    print(builder(args.folder, args.evidence))
