"""Datos, evaluación y operaciones de Aurum Market sobre el snapshot oficial."""

from __future__ import annotations

import argparse
import csv
import gzip
import math
import os
import platform
import re
import subprocess
import time
import unicodedata
import uuid
from collections import defaultdict
from importlib.metadata import version
from itertools import pairwise
from pathlib import Path
from statistics import fmean

import numpy as np
from rank_bm25 import BM25Okapi

from .embeddings import (
    DIM,
    MAX_TOKENS,
    MODEL,
    REVISION,
    WEIGHTS,
    Encoder,
    encode_catalogue,
    represented,
)
from .metrics import ESCI_GRADES, ann_recall, duplicate_metrics, ranking_metrics
from .operations import apply_events
from .reports import file_hash, write_json
from .store import Store, wait_for

FILES = {
    "catalogo_productos.csv.gz": "catalog_records",
    "catalogo_muestra.csv": "sample_records",
    "consultas_desarrollo.csv": "development_queries",
    "relevancias_desarrollo.csv": "development_qrels",
    "consultas_evaluacion.csv": "evaluation_queries",
    "consultas_filtradas.csv": "filtered_queries",
    "eventos_catalogo.csv": "catalog_events",
    "altas_desarrollo.csv": "duplicate_development_cases",
    "altas_evaluacion.csv": "duplicate_evaluation_cases",
}
NS = uuid.UUID("34ef9344-7a3f-5eb2-b30b-aceff745758d")
SEARCH_COLUMNS = ["evaluation_id", "rank", "product_id", "score"]
DUPLICATE_COLUMNS = ["incoming_id", "predicted_duplicate", "matched_product_id", "score"]
METRIC_KEYS = {
    "ndcg_at_10": "ndcg@10",
    "recall_at_10": "recall@10",
    "mrr_at_10": "mrr@10",
}
EF = 64
FETCH = 40
REPS = 5


def rows(path):
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def flag(text):
    if text.casefold() not in {"true", "false"}:
        raise ValueError(f"Booleano inválido: {text}")
    return text.casefold() == "true"


def normalize(value):
    if value is None:
        return ""
    return " ".join(unicodedata.normalize("NFKC", value).split())


def brand_key(value):
    return normalize(value).casefold()


def product(row):
    if str(uuid.uuid5(NS, row["product_id"])) != row["record_id"]:
        raise ValueError(f"UUID fuera del contrato: {row['product_id']}")
    return {
        **{key: normalize(row[key]) for key in ("title", "color", "locale", "text")},
        "brand": brand_key(row["brand"]),
        "brand_display": normalize(row["brand"]),
        "record_id": row["record_id"],
        "product_id": row["product_id"],
        "catalog_version": int(row["catalog_version"]),
        "active": flag(row["active"]),
    }


def verify(directory):
    import json

    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8-sig"))
    data, audit = {}, {}
    for filename, count_key in FILES.items():
        path = directory / filename
        found = file_hash(path)
        if found != manifest["files"][f"datos/alumnado/{filename}"]:
            raise ValueError(f"SHA-256 incorrecto: {filename}")
        data[filename] = rows(path)
        if len(data[filename]) != manifest["counts"][count_key]:
            raise ValueError(f"Recuento incorrecto: {filename}")
        audit[filename] = {"rows": len(data[filename]), "sha256": found}
    return data, {"snapshot_id": manifest["snapshot_id"], "verified": audit}


def words(text):
    val = unicodedata.normalize("NFKD", text.casefold())
    return re.findall(r"[a-z0-9]+", "".join(c for c in val if not unicodedata.combining(c)))


def write_csv(path, columns, values):
    with path.open("w", encoding="utf-8", newline="") as stream:
        out = csv.DictWriter(stream, columns)
        out.writeheader()
        out.writerows(values)


def ids(hits):
    return [hit["product_id"] for hit in hits]


def lexical_index(products):
    return BM25Okapi(
        [
            words((p["title"] + " ") * 2 + p["brand"] + " " + p["color"] + " " + p["text"][:220])
            or ["sintexto"]
            for p in products
        ]
    )


def lexical_rank(index, products, query, k=FETCH):
    scores = index.get_scores(words(query))
    order = sorted(range(len(products)), key=lambda i: (-scores[i], products[i]["product_id"]))[:k]
    return [
        {**products[i], "rank": rank, "score": float(scores[i]), "score_kind": "bm25"}
        for rank, i in enumerate(order, 1)
    ]


def fuse(dense, lexical, k=10):
    by_id, scores = {}, defaultdict(float)
    for weight, ranking in ((1.0, dense), (0.65, lexical)):
        for rank, hit in enumerate(ranking, 1):
            pid = hit["product_id"]
            by_id.setdefault(pid, hit)
            scores[pid] += weight / (60 + rank)
    order = sorted(scores, key=lambda pid: (-scores[pid], pid))[:k]
    return [
        {**by_id[pid], "rank": rank, "score": scores[pid], "score_kind": "rrf"}
        for rank, pid in enumerate(order, 1)
    ]


def slim(hits):
    return [
        {key: hit[key] for key in ("product_id", "rank", "title", "brand", "score", "score_kind")}
        for hit in hits
    ]


def ready(store, expected):
    def probe():
        info = store.client.get_collection(store.name)
        return {
            "indexed": info.indexed_vectors_count,
            "status": info.status.value,
            "count": store.count(),
        }

    timing = wait_for(
        probe,
        lambda state: state["count"] == state["indexed"] == expected and state["status"] == "green",
        timeout=300,
    )
    return {**timing, **probe()}


def indexed(store, products, vectors):
    store.ensure(force_hnsw=True)
    if store.count() != 0:
        raise ValueError("Usa un --run-id nuevo: no se eliminarán colecciones existentes")
    start = time.perf_counter()
    store.ingest(products, vectors, batch_size=192)
    return {"seconds": time.perf_counter() - start, **ready(store, len(products))}


def evaluate(store, products, index, data, vectors, encoder):
    dev = data["consultas_desarrollo.csv"]
    qrels = defaultdict(dict)
    for row in data["relevancias_desarrollo.csv"]:
        if ESCI_GRADES[row["esci_label"]] != int(row["relevance"]):
            raise ValueError("Juicio ESCI inconsistente")
        qrels[row["query_id"]][row["product_id"]] = row["esci_label"]
    qvecs = encoder.encode([r["query_text"] for r in dev])
    names = ["bm25", "dense", "hybrid"]
    metrics = {name: [] for name in names}
    evidence, errors = [], []
    pids = [p["product_id"] for p in products]
    for row, vector in zip(dev, qvecs, strict=True):
        query, qid = row["query_text"], row["query_id"]
        dense = store.search(vector, k=FETCH, ef=EF)
        lex = lexical_rank(index, products, query)
        result = {"bm25": lex[:10], "dense": dense[:10], "hybrid": fuse(dense, lex)}
        exact = sorted(
            zip(pids, vectors @ vector, strict=True), key=lambda pair: (-pair[1], pair[0])
        )[:10]
        oracle = [row[0] for row in exact]
        engine_exact = ids(store.search(vector, k=10, exact=True))
        scores = {name: ranking_metrics(ids(hits), qrels[qid]) for name, hits in result.items()}
        for name in names:
            metrics[name].append(scores[name])
        evidence.append(
            {
                "query_id": qid,
                "query": query,
                "exact_top10": oracle,
                "qdrant_exact_top10": engine_exact,
                "exact_agreement_at_10": ann_recall(oracle, engine_exact),
                "ann_recall_at_10": ann_recall(oracle, ids(result["dense"])),
                "metrics": scores,
                "rankings": {name: slim(hits) for name, hits in result.items()},
            }
        )
        absent = sorted(
            pid for pid, value in qrels[qid].items() if value == "E" and pid not in oracle
        )
        lost = [pid for pid in oracle if pid not in ids(result["dense"])]
        if lost:
            errors.append(
                {
                    "query": query,
                    "type": "índice candidato",
                    "product": lost[0],
                    "detail": "En exacta, fuera de ANN; puede ser empate cerca del corte.",
                }
            )
        if absent:
            errors.append(
                {
                    "query": query,
                    "type": "ranking exacto",
                    "product": absent[0],
                    "detail": "Producto E ausente en el top-10 exacto; ANN no explica esa ausencia.",
                }
            )
    summary = {
        name: {metric: fmean(m[metric] for m in all_rows) for metric in METRIC_KEYS.values()}
        for name, all_rows in metrics.items()
    }
    chosen = max(
        ("dense", "hybrid"),
        key=lambda name: (summary[name]["ndcg@10"], summary[name]["recall@10"], name == "dense"),
    )
    return chosen, summary, evidence, errors, qvecs


def rank_live(store, products, index, query, vector, chosen, k=10, brand=None):
    if brand is not None:
        # No postfiltrado: se aplica la condición nativa al generar candidatos.
        return store.search(vector, k=k, brand=brand_key(brand), ef=EF)
    dense = store.search(vector, k=max(k, FETCH), ef=EF)
    if chosen == "dense":
        return dense[:k]
    if not dense:
        return []
    return fuse(dense, lexical_rank(index, products, query, k=max(k, FETCH)), k)


def benchmark(store, products, index, data, encoder, chosen):
    queries = [r["query_text"] for r in data["consultas_desarrollo.csv"]]
    for q in queries:
        rank_live(store, products, index, q, encoder.encode([q])[0], chosen)
    cached = encoder.encode(queries)
    e2e, lookup = [], []
    for _ in range(REPS):
        for query, vector in zip(queries, cached, strict=True):
            start = time.perf_counter()
            rank_live(store, products, index, query, vector, chosen)
            lookup.append((time.perf_counter() - start) * 1000)
            start = time.perf_counter()
            rank_live(store, products, index, query, encoder.encode([query])[0], chosen)
            e2e.append((time.perf_counter() - start) * 1000)
    return {"e2e": e2e, "precomputed": lookup, "warmup_queries": len(queries), "reps": REPS}


def dup_candidates(store, encoder, items, by_pid):
    vectors = encoder.encode([represented(row) for row in items], "passage")
    evidence = []
    for row, vec in zip(items, vectors, strict=True):
        query = set(words(row["title"]))
        candidates = []
        for hit in store.search(vec, k=10, ef=EF):
            other = by_pid[hit["product_id"]]
            title = set(words(other["title"]))
            overlap = len(query & title) / max(1, len(query | title))
            same = bool(brand_key(row["brand"]) and brand_key(row["brand"]) == other["brand"])
            candidates.append(
                {
                    "product_id": hit["product_id"],
                    "cosine": hit["score"],
                    "title_jaccard": overlap,
                    "same_brand": same,
                    "combined": 0.70 * hit["score"] + 0.25 * overlap + 0.05 * same,
                }
            )
        if not candidates:
            raise ValueError("La detección de duplicados requiere un catálogo no vacío")
        evidence.append({"incoming_id": row["incoming_id"], "candidates": candidates})
    return evidence


def pick(evidence, rule):
    return min(evidence["candidates"], key=lambda hit: (-hit[rule], hit["product_id"]))


def calibrate(dev, evidence):
    labels = [flag(row["is_duplicate"]) for row in dev]
    grid = []
    for rule in ("cosine", "combined"):
        best = [pick(item, rule) for item in evidence]
        scores = sorted({c[rule] for c in best})
        cuts = [
            scores[0],
            *((a + b) / 2 for a, b in pairwise(scores)),
            math.nextafter(scores[-1], math.inf),
        ]
        for cut in cuts:
            decisions = [hit[rule] >= cut for hit in best]
            quality = duplicate_metrics(labels, decisions)
            identities = sum(
                p and label and hit["product_id"] == row["reference_product_id"]
                for p, label, hit, row in zip(decisions, labels, best, dev, strict=True)
            )
            grid.append(
                {"rule": rule, "threshold": cut, "candidate_correct_tp": identities, **quality}
            )
    selection = max(
        grid,
        key=lambda row: (
            row["f1"],
            row["candidate_correct_tp"],
            row["precision"],
            row["rule"] == "cosine",
            row["threshold"],
        ),
    )
    details = []
    for row, item, label in zip(dev, evidence, labels, strict=True):
        candidate = pick(item, selection["rule"])
        decision = candidate[selection["rule"]] >= selection["threshold"]
        details.append(
            {
                **item,
                "label": label,
                "reference": row["reference_product_id"],
                "predicted": decision,
                "chosen": candidate,
            }
        )
    return selection, grid, details


def mutation_test(store, catalogue, vectors, raw_events, encoder, run_restart):
    ingestion = indexed(store, catalogue, vectors)
    by_pid = {p["product_id"]: (p, v) for p, v in zip(catalogue, vectors, strict=True)}
    changed = [product(r) for r in raw_events if r["operation"] == "UPSERT"]
    new_vectors = {
        p["product_id"]: v
        for p, v in zip(
            changed, encoder.encode([represented(p) for p in changed], "passage"), strict=True
        )
    }
    changes, expectation = [], {}
    for row in raw_events:
        pid = row["product_id"]
        op = row["operation"]
        if op == "DELETE":
            original, vector = by_pid[pid]
            if original["record_id"] != row["record_id"]:
                raise ValueError("UUID incompatible en baja")
            state = None
        elif op == "UPSERT":
            state = product(row)
            vector = new_vectors[pid]
        else:
            raise ValueError(f"Operación desconocida: {op}")
        kind = "delete" if op == "DELETE" else "update" if pid in by_pid else "upsert"
        expectation[pid] = (row["record_id"], state)
        changes.append(
            {
                "product_id": pid,
                "sequence": int(row["sequence"]),
                "operation": kind,
                "product": state,
                "vector": vector,
                "record_id": row["record_id"],
            }
        )
    reports = []
    for pass_no in (1, 2):
        trace = apply_events(store, changes)
        for event, expected in zip(raw_events, trace, strict=True):
            expected["event_id"] = event["event_id"]
            expected["record_id"] = event["record_id"]
            expected["version"] = int(event["catalog_version"])
        for rid, state in expectation.values():
            point = store.get(rid)
            if ((state is None) != (point is None)) or (
                point is not None and point.payload != state
            ):
                raise AssertionError(f"Estado incorrecto en {rid}, replay {pass_no}")
        reports.append({"pass": pass_no, "trace": trace, "snapshot": store.snapshot()})
    first, second = [r["snapshot"] for r in reports]
    if first["sha256"] != second["sha256"] or second["count"] != len(catalogue):
        raise AssertionError("El segundo replay no conserva la colección")
    after = None
    if run_restart:
        run_restart()

        def probe():
            try:
                return store.snapshot()
            except Exception:
                return None

        wait_for(probe, bool, timeout=90)
        after = store.snapshot()
        if after["sha256"] != second["sha256"] or after["count"] != second["count"]:
            raise AssertionError("Estado distinto tras reiniciar")
    return {
        "initial_index": ingestion,
        "passes": reports,
        "idempotent": True,
        "after_restart": after,
        "restart_verified": after is not None,
    }


def validate_outputs(search, duplicate, metrics, data, by_pid):
    groups = defaultdict(list)
    for row in search:
        if set(row) != set(SEARCH_COLUMNS) or row["product_id"] not in by_pid:
            raise ValueError("Fila de búsqueda inválida")
        if not math.isfinite(row["score"]):
            raise ValueError("Score de búsqueda inválido")
        groups[row["evaluation_id"]].append(row)
    if set(groups) != {r["evaluation_id"] for r in data["consultas_evaluacion.csv"]}:
        raise ValueError("IDs de consulta ciega incorrectos")
    for group in groups.values():
        if sorted(r["rank"] for r in group) != list(range(1, 11)) or len(set(ids(group))) != 10:
            raise ValueError("Top-10 incompleto o con duplicados")
    incoming = [r["incoming_id"] for r in duplicate]
    if len(incoming) != 14 or set(incoming) != {
        r["incoming_id"] for r in data["altas_evaluacion.csv"]
    }:
        raise ValueError("IDs de altas ciegas incorrectos")
    for row in duplicate:
        if set(row) != set(DUPLICATE_COLUMNS) or row["predicted_duplicate"] not in {
            "true",
            "false",
        }:
            raise ValueError("Fila de duplicados inválida")
        target = row["matched_product_id"]
        if row["predicted_duplicate"] == "true" and target not in by_pid:
            raise ValueError("Candidato positivo inválido")
        if row["predicted_duplicate"] == "false" and target != "":
            raise ValueError("Un resultado negativo debe dejar el candidato vacío")
        if not math.isfinite(row["score"]):
            raise ValueError("Score de duplicado inválido")
    for key in [*METRIC_KEYS, "latency_p50_ms", "latency_p95_ms"]:
        if key not in metrics or not math.isfinite(metrics[key]):
            raise ValueError(f"Métrica inválida: {key}")


def config(args, chosen, selection, store, encoder, audit):
    return {
        "snapshot": audit["snapshot_id"],
        "model": MODEL,
        "revision": REVISION,
        "weights": WEIGHTS,
        "weights_sha256": file_hash(args.model_dir / WEIGHTS),
        "dimension": DIM,
        "max_tokens": MAX_TOKENS,
        "passage": "title + brand + color + text[:360]; prefijo passage:",
        "query": "prefijo query:",
        "pooling": "masked mean + L2",
        "metric": "Cosine",
        "engine_version": store.client.info().version,
        "engine_url": args.url,
        "collection": store.name,
        "engine_mode": "native_loopback" if args.native_binary else "compose_loopback",
        "hnsw": {
            "m": 16,
            "ef_construct": 100,
            "ef_search": EF,
            "full_scan_threshold_kb": 10,
            "indexing_threshold_kb": 1,
        },
        "retrieval": chosen,
        "hybrid": {"lexical_weight": 0.65, "rrf_constant": 60, "candidates": FETCH},
        "duplicate": selection,
        "packages": {
            name: version(name)
            for name in (
                "numpy",
                "qdrant-client",
                "rank-bm25",
                "onnxruntime",
                "tokenizers",
                "reportlab",
            )
        },
        "host": {
            "system": platform.platform(),
            "processor": platform.processor(),
            "logical_threads": os.cpu_count(),
            "embedding_threads": encoder.threads,
            "python": platform.python_version(),
        },
    }


def run(args):
    if not re.fullmatch(r"[a-z0-9_]{2,38}", args.run_id):
        raise ValueError("run-id: 2 a 38 caracteres a-z, 0-9 o guion bajo")
    args.output.mkdir(parents=True, exist_ok=False)
    data, audit = verify(args.data)
    audit_path = args.output / "auditoria_datos.json"
    write_json(audit_path, audit)
    sample = [product(row) for row in data["catalogo_muestra.csv"]]
    full = [product(row) for row in data["catalogo_productos.csv.gz"]]
    if not all(p["active"] for p in full):
        raise ValueError("El snapshot inicial debe contener solo productos activos")
    by_pid = {p["product_id"]: p for p in full}
    if len(by_pid) != len(full) or not all(by_pid[p["product_id"]] == p for p in sample):
        raise ValueError("Catálogo o muestra incompatibles")
    base = "aurum_practica_official_" + args.run_id
    stores = [
        Store(args.url, base + suffix, scope="official") for suffix in ("_sample", "", "_events")
    ]
    trial, store, events = stores
    try:
        store.client.info()
        encoder = Encoder(args.model_dir)
        # Usar filas crudas para reutilizar exactamente los embeddings de la precarga.
        cache = Path(".cache/official-vectors")
        sm_vec = encode_catalogue(encoder, data["catalogo_muestra.csv"], cache, "sample")
        smoke = indexed(trial, sample, sm_vec)
        smoke_hits = trial.search(encoder.encode(["taladro inalámbrico"])[0])
        if len(smoke_hits) != 10:
            raise AssertionError("La muestra no devuelve un top-10")
        print("Muestra validada", flush=True)
        vectors = encode_catalogue(encoder, data["catalogo_productos.csv.gz"], cache, "full")
        start = time.perf_counter()
        first = indexed(store, full, vectors)
        before = store.snapshot()
        store.ingest(full, vectors, batch_size=192)
        second = ready(store, len(full))
        after = store.snapshot()
        if before["sha256"] != after["sha256"] or after["count"] != len(full):
            raise AssertionError("Ingesta no idempotente")
        index_info = {
            "sample": smoke,
            "sample_top10": ids(smoke_hits),
            "full_first": first,
            "full_second": second,
            "before": before,
            "after": after,
            "total_seconds": time.perf_counter() - start,
        }
        write_json(args.output / "ingesta.json", index_info)
        print("Catálogo e idempotencia de ingesta validados", flush=True)
        index = lexical_index(full)
        chosen, summary, evidence, errors, _ = evaluate(store, full, index, data, vectors, encoder)
        bench = benchmark(store, full, index, data, encoder, chosen)
        write_json(args.output / "latencias.json", bench)
        filters = []
        for row in data["consultas_filtradas.csv"]:
            if (row["filter_field"], row["filter_operator"]) != ("brand", "equals"):
                raise ValueError("Filtro fuera del contrato")
            qvec = encoder.encode([row["query_text"]])[0]
            hits = rank_live(
                store, full, index, row["query_text"], qvec, chosen, brand=row["filter_value"]
            )
            if not hits or any(h["brand"] != brand_key(row["filter_value"]) for h in hits):
                raise AssertionError("Filtro nativo vacío o fuga de marca")
            filters.append({**row, "hits": slim(hits)})
        sentinel = store.search(encoder.encode(["prueba filtro"])[0], brand="__marca_inexistente__")
        if sentinel:
            raise AssertionError("La marca inexistente devolvió productos")
        write_json(args.output / "filtros.json", filters)
        write_json(args.output / "ranking_desarrollo.json", evidence)
        write_json(args.output / "diagnostico_ranking.json", errors)
        dup_dev = data["altas_desarrollo.csv"]
        selection, grid, decisions = calibrate(
            dup_dev, dup_candidates(store, encoder, dup_dev, by_pid)
        )
        write_json(
            args.output / "duplicados_desarrollo.json",
            {"calibration": selection, "grid": grid, "cases": decisions},
        )
        search, duplicate = [], []
        blind = data["consultas_evaluacion.csv"]
        for row, vec in zip(blind, encoder.encode([r["query_text"] for r in blind]), strict=True):
            for hit in rank_live(store, full, index, row["query_text"], vec, chosen):
                search.append(
                    {
                        "evaluation_id": row["evaluation_id"],
                        "rank": hit["rank"],
                        "product_id": hit["product_id"],
                        "score": hit["score"],
                    }
                )
        for item in dup_candidates(store, encoder, data["altas_evaluacion.csv"], by_pid):
            cand = pick(item, selection["rule"])
            score = cand[selection["rule"]]
            pred = score >= selection["threshold"]
            duplicate.append(
                {
                    "incoming_id": item["incoming_id"],
                    "predicted_duplicate": str(pred).lower(),
                    "matched_product_id": cand["product_id"] if pred else "",
                    "score": score,
                }
            )
        metrics = {key: summary[chosen][name] for key, name in METRIC_KEYS.items()}
        positives = [r["metrics"]["dense"]["judged_relevant"] for r in evidence]
        metrics["recall_ceiling_at_10"] = fmean(min(1.0, 10 / n) if n else 0 for n in positives)
        metrics.update(
            {
                "latency_p50_ms": float(np.percentile(bench["e2e"], 50)),
                "latency_p95_ms": float(np.percentile(bench["e2e"], 95)),
                "latency_precomputed_p50_ms": float(np.percentile(bench["precomputed"], 50)),
                "latency_precomputed_p95_ms": float(np.percentile(bench["precomputed"], 95)),
                "selected": chosen,
                "comparison": summary,
                "queries_development": len(evidence),
                "relevance_binary": ["E", "S"],
                "ann_recall_at_10": fmean(r["ann_recall_at_10"] for r in evidence),
                "duplicate_development": selection,
            }
        )
        validate_outputs(search, duplicate, metrics, data, by_pid)
        write_csv(args.output / "resultados_busqueda.csv", SEARCH_COLUMNS, search)
        write_csv(args.output / "resultados_duplicados.csv", DUPLICATE_COLUMNS, duplicate)
        write_json(args.output / "metricas_desarrollo.json", metrics)
        write_json(
            args.output / "configuracion_final.json",
            config(args, chosen, selection, store, encoder, audit),
        )
        print("Resultados verificados; replay y persistencia en curso", flush=True)
        changes = mutation_test(
            events,
            full,
            vectors,
            data["eventos_catalogo.csv"],
            encoder,
            args.restart_handler if args.restart else None,
        )
        write_json(args.output / "eventos_y_persistencia.json", changes)
        print(f"Validación oficial completada: {args.output}", flush=True)
    finally:
        for client in stores:
            client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/official"))
    parser.add_argument("--model-dir", type=Path, default=Path(".cache/e5-small"))
    parser.add_argument("--url", default=os.getenv("QDRANT_URL", "http://127.0.0.1:16333"))
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--restart", action="store_true", help="Reiniciar sólo el Qdrant de Compose"
    )
    parser.add_argument(
        "--native-binary",
        type=Path,
        help="Ejecutable Qdrant local opcional; por defecto se usa Compose",
    )
    args = parser.parse_args()
    if args.native_binary:
        from .native import NativeQdrant

        with NativeQdrant(args.native_binary, args.url, Path(".cache/native-qdrant")) as instance:
            args.restart_handler = instance.restart
            run(args)
    else:
        args.restart_handler = lambda: subprocess.run(
            ["docker", "compose", "restart", "qdrant"], check=True
        )
        run(args)


if __name__ == "__main__":
    main()
