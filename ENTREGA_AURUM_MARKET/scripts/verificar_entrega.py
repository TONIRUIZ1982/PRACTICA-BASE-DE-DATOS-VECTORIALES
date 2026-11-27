"""Validate exported artifact headers, IDs, positions, input provenance and replay."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aurum_market.diagnostics import select_error_cases
from aurum_market.official import DUPLICATE_COLUMNS, SEARCH_COLUMNS, rows, validate_outputs, verify


def validate(result_dir, data_dir, evidence_dir):
    data, audit = verify(data_dir)
    catalogue = {r["product_id"]: r for r in data["catalogo_productos.csv.gz"]}
    search = rows(result_dir / "resultados_busqueda.csv")
    duplicates = rows(result_dir / "resultados_duplicados.csv")
    if list(search[0]) != SEARCH_COLUMNS or list(duplicates[0]) != DUPLICATE_COLUMNS:
        raise ValueError("Cabeceras o su orden incorrectos")
    for row in search:
        row["rank"] = int(row["rank"])
        row["score"] = float(row["score"])
    for row in duplicates:
        row["score"] = float(row["score"])
    metrics = json.loads((result_dir / "metricas_desarrollo.json").read_text(encoding="utf-8"))
    validate_outputs(search, duplicates, metrics, data, catalogue)
    rankings = json.loads((evidence_dir / "ranking_desarrollo.json").read_text(encoding="utf-8"))
    diagnostics = json.loads(
        (evidence_dir / "diagnostico_ranking.json").read_text(encoding="utf-8")
    )
    cases = json.loads((result_dir / "casos_error_informe.json").read_text(encoding="utf-8"))
    if cases != select_error_cases(rankings, diagnostics):
        raise ValueError("Los tres casos del informe no coinciden con las evidencias")
    operations = json.loads(
        (evidence_dir / "eventos_y_persistencia.json").read_text(encoding="utf-8")
    )
    expected_sequence = list(range(1, 25))
    for stage in operations["passes"]:
        if [event["sequence"] for event in stage["trace"]] != expected_sequence:
            raise ValueError("Secuencia de replay incorrecta")
    first, second = [stage["snapshot"] for stage in operations["passes"]]
    restarted = operations["after_restart"]
    if not operations["restart_verified"] or not (
        first["count"] == second["count"] == restarted["count"] == 15000
        and first["sha256"] == second["sha256"] == restarted["sha256"]
    ):
        raise ValueError("Fallo de idempotencia o de persistencia")
    return {
        "snapshot": audit["snapshot_id"],
        "verified_inputs": len(audit["verified"]),
        "search_rows": len(search),
        "duplicate_rows": len(duplicates),
        "report_error_cases": len(cases),
        "events_per_pass": 24,
        "replays": len(operations["passes"]),
        "persisted_products": restarted["count"],
        "replay_sha256": restarted["sha256"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--data", type=Path, default=Path("data/official"))
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    print(json.dumps(validate(args.results, args.data, args.evidence or args.results), indent=2))
