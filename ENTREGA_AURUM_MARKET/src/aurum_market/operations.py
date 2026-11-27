"""Ordered replay with read-by-ID and query visibility."""

import time

import numpy as np

from .store import wait_for


def apply_events(store, changes):
    seq = [row["sequence"] for row in changes]
    if len(seq) != len(set(seq)) or any(type(v) is not int or v < 1 for v in seq):
        raise ValueError("Secuencia inválida")
    for row in changes:
        store._vector(row["vector"])
        if row["operation"] not in {"delete", "update", "upsert"}:
            raise ValueError("Operación inválida")
        if row["operation"] != "delete" and (
            row["product"]["record_id"] != row["record_id"]
            or row["product"]["product_id"] != row["product_id"]
        ):
            raise ValueError("ID de evento incoherente")

    return [_apply_event(store, row) for row in sorted(changes, key=lambda e: e["sequence"])]


def _apply_event(store, row):
    start = time.perf_counter()
    pid, rid, product, vector = [row[k] for k in ("product_id", "record_id", "product", "vector")]
    if row["operation"] == "delete":
        store.delete_product(rid)
        by_id = wait_for(lambda: store.get(rid), lambda p: p is None)
        by_search = wait_for(lambda: store.search(vector, only_product=rid), lambda hits: not hits)
    else:
        store.ingest([product], [vector])
        normalized = np.asarray(vector) / np.linalg.norm(vector)
        by_id = wait_for(
            lambda: store.get(rid),
            lambda p: (
                p is not None
                and p.payload == product
                and np.allclose(p.vector, normalized, atol=1e-6)
            ),
        )
        by_search = wait_for(
            lambda: store.search(vector, only_product=rid),
            lambda hits: (
                bool(hits)
                and hits[0]["product_id"] == pid
                and hits[0]["title"] == product["title"]
                and hits[0]["brand"] == product["brand"]
            ),
        )
    return {
        "sequence": row["sequence"],
        "operation": row["operation"],
        "product_id": pid,
        "total_write_and_visibility_ms": 1000 * (time.perf_counter() - start),
        "id_poll": by_id,
        "vector_poll": by_search,
        "count": store.count(),
    }
