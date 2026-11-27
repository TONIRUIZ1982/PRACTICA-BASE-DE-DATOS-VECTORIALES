"""Recheck encoding cost with interleaved conditions; no ranking or blind inputs."""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402

from aurum_market.embeddings import Encoder, represented  # noqa: E402
from aurum_market.truncation import load_development  # noqa: E402

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--data", type=Path, required=True)
parser.add_argument("--experiment", type=Path, required=True)
parser.add_argument("--model-dir", type=Path, default=Path(".cache/e5-small"))
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
if args.output.exists():
    raise ValueError("Usa un archivo de salida nuevo")
report = json.loads(args.experiment.read_text(encoding="utf-8"))
data, provenance = load_development(args.data)
assert provenance == report["protocol"]["provenance"]
by_id = {p["product_id"]: p for p in data["catalogo_productos.csv.gz"]}
sample_ids = report["protocol"]["timing"]["sample_ids"]
texts = [represented(by_id[pid]) for pid in sample_ids]
limits = report["protocol"]["limits"]
encoders = {limit: Encoder(args.model_dir, threads=4, max_tokens=limit) for limit in limits}
for limit in limits:
    encoders[limit].encode(texts, "passage")
    print(f"Warmup {limit}", flush=True)
rng = np.random.default_rng(42)
orders = [rng.permutation(limits).tolist() for _ in range(3)]
timings = {limit: [] for limit in limits}
for order in orders:
    for limit in order:
        started = time.perf_counter()
        encoders[limit].encode(texts, "passage")
        elapsed = 1000 * (time.perf_counter() - started)
        timings[limit].append(elapsed)
        print(json.dumps({"limit": limit, "ms": elapsed}), flush=True)
result = {
    "reason": "Investigate nonmonotonic sequential timing; no quality metrics recomputed",
    "scope": "development_only_not_blind_evaluation",
    "sample_ids": sample_ids,
    "sample_documents": len(texts),
    "orders": orders,
    "warmup_passes_per_condition": 1,
    "repetitions": 3,
    "threads": 4,
    "batch_size": 24,
    "unit": "milliseconds per 256-document pass; not query latency",
    "timings": {
        str(limit): {"samples_ms": values, "median_ms": float(np.median(values))}
        for limit, values in timings.items()
    },
    "blind_inputs_read": False,
}
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: v["median_ms"] for k, v in result["timings"].items()}))
