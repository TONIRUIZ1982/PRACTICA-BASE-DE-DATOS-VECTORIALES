"""Development-only truncation comparison; never opens blind evaluation inputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time
from collections import defaultdict
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from statistics import fmean

import numpy as np
from tokenizers import Tokenizer

from .embeddings import (
    MODEL,
    REVISION,
    TOKENIZER,
    WEIGHTS,
    Encoder,
    encode_catalogue,
    model_files,
    represented,
)
from .metrics import ESCI_GRADES, ranking_metrics
from .official import fuse, lexical_index, lexical_rank, product, rows, slim
from .reports import file_hash, write_json

DEVELOPMENT_FILES = {
    "catalogo_productos.csv.gz": "catalog_records",
    "consultas_desarrollo.csv": "development_queries",
    "relevancias_desarrollo.csv": "development_qrels",
}
LIMITS = (64, 96, 192, 384)
METRICS = ("ndcg@10", "recall@10", "mrr@10")


def load_development(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8-sig"))
    data, verified = {}, {}
    for name, key in DEVELOPMENT_FILES.items():
        path = directory / name
        sha = file_hash(path)
        if sha != manifest["files"][f"datos/alumnado/{name}"]:
            raise ValueError(f"SHA-256 incorrecto: {name}")
        data[name] = rows(path)
        if len(data[name]) != manifest["counts"][key]:
            raise ValueError(f"Recuento incorrecto: {name}")
        verified[name] = {"rows": len(data[name]), "sha256": sha}
    return data, {"snapshot_id": manifest["snapshot_id"], "files": verified}


def token_lengths(tokenizer, texts, prefix):
    tokenizer.no_padding()
    tokenizer.no_truncation()
    return np.asarray(
        [
            len(item.ids)
            for item in tokenizer.encode_batch(
                [f"{prefix}: {text.strip() or '[sin texto]'}" for text in texts]
            )
        ],
        dtype=np.int32,
    )


def coverage(lengths, limit):
    lost = np.maximum(lengths - limit, 0)
    return {
        "count": int(len(lengths)),
        "truncated": int(np.count_nonzero(lost)),
        "truncated_fraction": float(np.mean(lost > 0)),
        "tokens_removed_fraction": float(lost.sum() / lengths.sum()),
        "mean_original_tokens": float(lengths.mean()),
        "mean_retained_tokens": float(np.minimum(lengths, limit).mean()),
    }


def paired_comparison(current, baseline, seed=42):
    values = np.asarray(current) - np.asarray(baseline)
    if len(values) == 0 or len(current) != len(baseline):
        raise ValueError("Comparación pareada requiere igual número no nulo de consultas")
    rng = np.random.default_rng(seed)
    means = values[rng.integers(0, len(values), size=(10000, len(values)))].mean(axis=1)
    return {
        "mean_delta": float(values.mean()),
        "wins": int(np.sum(values > 1e-12)),
        "ties": int(np.sum(np.abs(values) <= 1e-12)),
        "losses": int(np.sum(values < -1e-12)),
        "bootstrap_95_percentile": np.percentile(means, [2.5, 97.5]).tolist(),
        "query_deltas": values.tolist(),
    }


def run(data_dir, model_dir, cache, output):
    if output.exists():
        raise ValueError("Usa un directorio de salida nuevo para conservar evidencias")
    data, provenance = load_development(data_dir)
    raw = data["catalogo_productos.csv.gz"]
    queries = data["consultas_desarrollo.csv"]
    if len(raw) != 15000 or len(queries) != 8:
        raise ValueError("El experimento requiere 15.000 productos y ocho consultas de desarrollo")
    products = [product(p) for p in raw]
    ids = np.asarray([p["product_id"] for p in products])
    if len(set(ids)) != len(ids):
        raise ValueError("IDs duplicados")
    qrels = defaultdict(dict)
    for row in data["relevancias_desarrollo.csv"]:
        if row["product_id"] not in set(ids) or row["product_id"] in qrels[row["query_id"]]:
            raise ValueError("Juicio duplicado o producto desconocido")
        if ESCI_GRADES[row["esci_label"]] != int(row["relevance"]):
            raise ValueError("Relevancia inconsistente")
        qrels[row["query_id"]][row["product_id"]] = row["esci_label"]
    if set(qrels) != {q["query_id"] for q in queries}:
        raise ValueError("Consultas sin juicios o desconocidas")
    output.mkdir(parents=True)
    texts = [represented(p) for p in raw]
    qtexts = [q["query_text"] for q in queries]
    model_files(model_dir)
    tokenizer = Tokenizer.from_file(str(model_dir / TOKENIZER))
    lengths = token_lengths(tokenizer, texts, "passage")
    qlengths = token_lengths(tokenizer, qtexts, "query")
    index = lexical_index(products)
    lexical = [lexical_rank(index, products, q) for q in qtexts]
    measured_ids = np.sort(np.random.default_rng(42).choice(len(raw), 256, replace=False))
    benchmark_texts = [texts[i] for i in measured_ids]
    protocol = {
        "scope": "development_only_not_blind_evaluation",
        "limits": list(LIMITS),
        "product_count": len(raw),
        "query_count": len(queries),
        "retrieval": "exhaustive cosine float64 over L2 vectors; no ANN",
        "candidate_count": 40,
        "k": 10,
        "fixed_text": "title + brand + color + text[:360], raw catalogue; passage: prefix",
        "query_prefix": "query:",
        "dimension": 384,
        "model": MODEL,
        "revision": REVISION,
        "weights_sha256": file_hash(model_dir / WEIGHTS),
        "tokenizer_sha256": file_hash(model_dir / TOKENIZER),
        "token_counts_include_special_tokens": True,
        "document_token_percentiles": {
            str(p): float(np.percentile(lengths, p)) for p in [0, 50, 90, 95, 99, 100]
        },
        "query_token_lengths": qlengths.tolist(),
        "catalogue_text_sha256": hashlib.sha256(
            json.dumps(texts, ensure_ascii=False).encode()
        ).hexdigest(),
        "timing": {
            "sample_documents": 256,
            "sample_ids": ids[measured_ids].tolist(),
            "warmup_sample_passes": 1,
            "repetitions": 3,
            "encoder_batch_size": 24,
            "catalogue_chunk_size": 480,
            "threads": 4,
            "unit": "milliseconds per 256-document pass; not query latency",
        },
        "execution_order": [96, 64, 192, 384],
        "selection_rule": "highest development nDCG@10, then Recall@10, then smallest limit",
        "bootstrap": "10000 paired query resamples, seed42, descriptive 95% percentile interval; only 8 queries",
        "frozen_reference_max_tokens": 96,
        "read_inputs": list(DEVELOPMENT_FILES),
        "provenance": provenance,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "host": {"platform": platform.platform(), "python": platform.python_version()},
        "packages": {p: version(p) for p in ["numpy", "onnxruntime", "tokenizers", "rank-bm25"]},
    }
    write_json(output / "protocol.json", protocol)
    variants = []
    baseline_qvectors = None
    for limit in protocol["execution_order"]:
        print(f"TRUNCATION limit={limit}", flush=True)
        encoder = Encoder(model_dir, threads=4, max_tokens=limit)
        encoder.encode(benchmark_texts, "passage")
        timings = []
        for _ in range(3):
            start = time.perf_counter()
            encoder.encode(benchmark_texts, "passage")
            timings.append(1000 * (time.perf_counter() - start))
        # Same key and encoding order as the existing pipeline; a valid 96 cache is reused.
        key = hashlib.sha256(
            json.dumps([REVISION, limit, "full", texts], ensure_ascii=False).encode()
        ).hexdigest()
        cached = (cache / f"{key}.npy").is_file()
        start = time.perf_counter()
        vectors = encode_catalogue(encoder, raw, cache, "full")
        materialization = time.perf_counter() - start
        qvectors = encoder.encode(qtexts)
        if baseline_qvectors is None:
            baseline_qvectors = qvectors.copy()
        query_difference = float(np.max(np.abs(qvectors - baseline_qvectors)))
        if not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5):
            raise ValueError("Vectores de caché sin normalizar")
        dense = vectors.astype(np.float64)
        dense /= np.linalg.norm(dense, axis=1, keepdims=True)
        per_query = []
        for query, vector, lex in zip(queries, qvectors, lexical, strict=True):
            qvector = vector.astype(np.float64)
            qvector /= np.linalg.norm(qvector)
            scores = dense @ qvector
            order = np.lexsort((ids, -scores))[:40]
            exact_hits = [
                {
                    **products[i],
                    "rank": rank,
                    "score": float(scores[i]),
                    "score_kind": "cosine_exact",
                }
                for rank, i in enumerate(order, 1)
            ]
            hits = {
                "bm25": lex[:10],
                "dense_exact": exact_hits[:10],
                "hybrid_exact": fuse(exact_hits, lex),
            }
            per_query.append(
                {
                    "query_id": query["query_id"],
                    "query": query["query_text"],
                    "rankings": {method: slim(values) for method, values in hits.items()},
                    "metrics": {
                        method: ranking_metrics(
                            [h["product_id"] for h in values], qrels[query["query_id"]]
                        )
                        for method, values in hits.items()
                    },
                }
            )
        summary = {
            method: {
                metric: fmean(q["metrics"][method][metric] for q in per_query) for metric in METRICS
            }
            for method in ["bm25", "dense_exact", "hybrid_exact"]
        }
        item = {
            "max_tokens": limit,
            "document_coverage": coverage(lengths, limit),
            "query_coverage": coverage(qlengths, limit),
            "query_vector_max_abs_difference_vs96": query_difference,
            "cache_reused": cached,
            "cache_sha256": file_hash(cache / f"{key}.npy"),
            "cache_load_or_encode_seconds": materialization,
            "encoding_256_documents_ms": timings,
            "encoding_256_documents_median_ms": float(np.median(timings)),
            "summary": summary,
            "per_query": per_query,
        }
        write_json(output / f"limit_{limit}.json", item)
        variants.append(item)
        print(json.dumps({"max_tokens": limit, "summary": summary}), flush=True)
        del encoder, dense, vectors
    variants.sort(key=lambda v: v["max_tokens"])
    baseline = next(v for v in variants if v["max_tokens"] == 96)
    for item in variants:
        item["paired_vs96"] = {
            method: paired_comparison(
                [q["metrics"][method]["ndcg@10"] for q in item["per_query"]],
                [q["metrics"][method]["ndcg@10"] for q in baseline["per_query"]],
            )
            for method in ["dense_exact", "hybrid_exact"]
        }
    best = {
        method: max(
            variants,
            key=lambda v: (
                v["summary"][method]["ndcg@10"],
                v["summary"][method]["recall@10"],
                -v["max_tokens"],
            ),
        )["max_tokens"]
        for method in ["dense_exact", "hybrid_exact"]
    }
    report = {
        "protocol": protocol,
        "variants": variants,
        "best_development_limits": best,
        "reference_configuration_changed": False,
        "blind_inputs_read": False,
        "limitations": [
            "Eight development queries; descriptive results, not generalization proof",
            "The 360-character text field cap is held fixed, not compared",
            "Exact ranking isolates representation; these values are not HNSW benchmarks",
            "Document-encoding timings use identical 256-document samples, not per-query requests",
            "Reference 96-token configuration and blind predictions remain frozen by user request",
        ],
    }
    write_json(output / "comparacion_truncamiento.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/official"))
    parser.add_argument("--model-dir", type=Path, default=Path(".cache/e5-small"))
    parser.add_argument("--cache", type=Path, default=Path(".cache/official-vectors"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.data, args.model_dir, args.cache, args.output)
    print(
        json.dumps(
            {
                "best_development_limits": result["best_development_limits"],
                "output": str(args.output),
            }
        )
    )


if __name__ == "__main__":
    main()
