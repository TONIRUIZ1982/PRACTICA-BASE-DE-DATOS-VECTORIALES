"""Two report pages for the measured development-only experiment."""


def append_truncation(report, section, p, tab, timing_recheck=None):
    variants = report["variants"]
    protocol = report["protocol"]
    if protocol["scope"] != "development_only_not_blind_evaluation" or report["blind_inputs_read"]:
        raise ValueError("El experimento de truncamiento debe estar limitado a desarrollo")
    if len(variants) != 4 or {v["max_tokens"] for v in variants} != {64, 96, 192, 384}:
        raise ValueError("Faltan configuraciones del experimento")
    baseline = next(v for v in variants if v["max_tokens"] == 96)
    best = next(
        v for v in variants if v["max_tokens"] == report["best_development_limits"]["hybrid_exact"]
    )
    alternative = max(
        (v for v in variants if v["max_tokens"] != 96),
        key=lambda v: (
            v["summary"]["hybrid_exact"]["ndcg@10"],
            v["summary"]["hybrid_exact"]["recall@10"],
            -v["max_tokens"],
        ),
    )
    section(6, "Truncamiento: calidad")
    p("Experimento adicional, solo con desarrollo", "h2")
    p(
        "Se varía únicamente el límite de tokens: 64, 96, 192 y 384. Mismos 15.000 productos, "
        "ocho consultas, juicios, pesos, prefijos y texto construido. Se usa coseno exacto exhaustivo "
        "y RRF con los mismos 40 candidatos para aislar la representación del efecto de ANN. "
        "Estos resultados no sustituyen el benchmark HNSW de la ejecución de referencia.",
        "small",
    )
    quality = [["Tokens", "Método", "nDCG@10", "Recall@10", "MRR@10"]]
    for variant in variants:
        for method, label in [("dense_exact", "Denso exacto"), ("hybrid_exact", "Exacto + BM25")]:
            values = variant["summary"][method]
            quality.append(
                [
                    variant["max_tokens"],
                    label,
                    *[f"{values[m]:.3f}" for m in ["ndcg@10", "recall@10", "mrr@10"]],
                ]
            )
    tab(quality, [48, 155, 96, 96, 95], compact=True)
    p("Cobertura y coste del encoder", "h2")
    costs = [
        ["Tokens", "Textos recortados", "% catálogo", "ms / 256: inicial", "ms / 256: alternado"]
    ]
    for variant in variants:
        stats = variant["document_coverage"]
        costs.append(
            [
                variant["max_tokens"],
                stats["truncated"],
                f"{100 * stats['truncated_fraction']:.2f}",
                f"{variant['encoding_256_documents_median_ms']:.0f}",
                (
                    f"{timing_recheck['timings'][str(variant['max_tokens'])]['median_ms']:.0f}"
                    if timing_recheck
                    else "No medido"
                ),
            ]
        )
    tab(costs, [45, 105, 80, 130, 130], compact=True)
    p(
        "Coste: mediana de tres pasadas sobre los mismos 256 textos, tras calentamiento; "
        "CPU, cuatro hilos y lotes de 24. Es tiempo por lote de documentos, no latencia de consulta. "
        "El orden y la carga del equipo pueden influir. Las ocho consultas caben completas.",
        "small",
    )
    if timing_recheck:
        p(
            "Se repite el coste en tres rondas con orden alternado por la anomalía inicial de 192 tokens. "
            "Se conservan ambas mediciones; no se deduce que un límite mayor sea siempre más rápido.",
            "small",
        )
    maximum = protocol["document_token_percentiles"]["100"]
    p(
        f"El texto construido más largo tiene {maximum:.0f} tokens: 384 evita este segundo recorte. "
        "Se mantiene text[:360] en todos los casos; no equivale a evaluar las fichas originales completas.",
        "small",
    )

    section(7, "Truncamiento: decisión")
    p("Cambio del híbrido exacto frente a 96 tokens", "h2")
    comparisons = [["Tokens", "Cambio nDCG", "G / E / P", "Intervalo bootstrap 95 %"]]
    for variant in variants:
        if variant["max_tokens"] == 96:
            continue
        paired = variant["paired_vs96"]["hybrid_exact"]
        lower, upper = paired["bootstrap_95_percentile"]
        comparisons.append(
            [
                variant["max_tokens"],
                f"{paired['mean_delta']:+.3f}",
                f"{paired['wins']} / {paired['ties']} / {paired['losses']}",
                f"[{lower:+.3f}, {upper:+.3f}]",
            ]
        )
    tab(comparisons, [55, 105, 95, 235], compact=True)
    p(
        "G/E/P: consultas que ganan, empatan o pierden. Intervalos descriptivos obtenidos con "
        "10.000 remuestreos pareados, semilla 42. Solo hay ocho consultas: no demuestran "
        "generalización ni sustituyen una validación independiente.",
        "small",
    )
    limit = alternative["max_tokens"]
    p(f"Por consulta: 96 frente a {limit} tokens", "h2")
    detail = [["Consulta de desarrollo", "nDCG 96", f"nDCG {limit}", "Cambio"]]
    for base, other in zip(baseline["per_query"], alternative["per_query"], strict=True):
        if base["query_id"] != other["query_id"]:
            raise ValueError("Consultas desalineadas en la comparación")
        a, b = (row["metrics"]["hybrid_exact"]["ndcg@10"] for row in (base, other))
        detail.append([base["query"], f"{a:.3f}", f"{b:.3f}", f"{b - a:+.3f}"])
    tab(detail, [260, 75, 75, 80], compact=True)
    p("Conclusión y configuración conservada", "h2")
    p(
        f"El mejor límite para el híbrido en desarrollo es {best['max_tokens']} tokens "
        f"(nDCG {best['summary']['hybrid_exact']['ndcg@10']:.3f}). "
        f"La tabla por consulta muestra la mejor alternativa distinta de 96: {limit}. "
        "La elección debe ponderar coste, cobertura y diferencias por intención.",
        "small",
    )
    p(
        "Se conserva la configuración de referencia de 96 tokens y sus dos CSV ciegos por "
        "la restricción expresa de no modificar esa evaluación. Este estudio queda identificado "
        "como evidencia adicional de desarrollo; no mezcla ni renombra métricas de la entrega original.",
        "small",
    )
