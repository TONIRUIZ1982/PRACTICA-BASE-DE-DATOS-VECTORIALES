"""Select three observed failures without requiring an ANN error to exist."""

from __future__ import annotations


def select_error_cases(rankings, diagnostics):
    cases, used = [], set()

    def add(row, kind, detail, pid):
        if row["query_id"] not in used and len(cases) < 3:
            used.add(row["query_id"])
            cases.append(
                {
                    "query_id": row["query_id"],
                    "query": row["query"],
                    "kind": kind,
                    "detail": detail,
                    "product_id": pid,
                }
            )

    # A loss is attributed to ANN only when both exact references agree.
    for row in rankings:
        observed = {h["product_id"] for h in row["rankings"]["dense"]}
        lost = [pid for pid in row["exact_top10"] if pid not in observed]
        if lost and set(row["exact_top10"]) == set(row["qdrant_exact_top10"]):
            add(
                row,
                "índice",
                f"Índice: {lost[0]} aparece en ambas referencias exactas, "
                f"pero no en el top-10 aproximado. Coinciden {10 - len(lost)}/10 IDs. "
                "Revisar ef_search y empates en desarrollo.",
                lost[0],
            )
            break

    def delta(row, first, second):
        return row["metrics"][first]["ndcg@10"] - row["metrics"][second]["ndcg@10"]

    semantic = sorted(rankings, key=lambda r: (-delta(r, "bm25", "dense"), r["query_id"]))
    for row in semantic:
        if (
            row["query_id"] not in used
            and row["ann_recall_at_10"] == 1
            and delta(row, "bm25", "dense") > 0
        ):
            hit = row["rankings"]["dense"][0]
            add(
                row,
                "representación",
                f"Representación: primer vecino {hit['product_id']}, "
                f"{hit['title'][:85]}. ANN coincide con exacta; nDCG denso "
                f"{row['metrics']['dense']['ndcg@10']:.3f} frente a "
                f"{row['metrics']['bm25']['ndcg@10']:.3f} de BM25. Revisar atributos y texto.",
                hit["product_id"],
            )
            break

    fusion = sorted(rankings, key=lambda r: (-delta(r, "dense", "hybrid"), r["query_id"]))
    for row in fusion:
        if row["query_id"] not in used and delta(row, "dense", "hybrid") > 0:
            d1, h1 = (row["rankings"][key][0]["product_id"] for key in ("dense", "hybrid"))
            add(
                row,
                "fusión",
                f"Fusión: primeros resultados denso/híbrido {d1} / {h1}. "
                f"nDCG denso {row['metrics']['dense']['ndcg@10']:.3f} frente a "
                f"{row['metrics']['hybrid']['ndcg@10']:.3f}. La mejora media no es uniforme.",
                h1,
            )
            break

    # These diagnostics were generated from E judgments and the exact ranking.
    # A perfect ANN recall does not remove representation failures.
    by_query = {row["query"]: row for row in rankings}
    for failure in diagnostics:
        row = by_query.get(failure["query"])
        if row is not None and failure["type"] == "ranking exacto":
            pid = failure["product"]
            if pid not in row["exact_top10"]:
                add(
                    row,
                    "ranking exacto",
                    f"Ranking exacto: {pid}, juzgado E en desarrollo, "
                    "queda fuera del top-10 exacto. El índice ANN no explica esa ausencia. "
                    "Revisar representación, truncamiento y atributos disponibles.",
                    pid,
                )
    if len(cases) != 3:
        raise ValueError(
            "Se requieren tres fallos observados en consultas distintas; faltan evidencias"
        )
    return cases
