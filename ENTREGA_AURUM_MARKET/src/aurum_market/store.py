"""Qdrant storage via the native SDK."""

from __future__ import annotations

import hashlib
import json
import re
import time
import uuid

import numpy as np
from qdrant_client import QdrantClient, models

from .data import batches


def record_id(product_id, scope):
    return (
        str(uuid.UUID(product_id))
        if scope == "official"
        else str(uuid.uuid5(uuid.NAMESPACE_URL, "aurum/class/" + product_id))
    )


def wait_for(probe, accept, timeout=30):
    start, attempts = time.perf_counter(), 0
    while True:
        value = probe()
        attempts += 1
        elapsed = time.perf_counter() - start
        if accept(value):
            return {"elapsed_ms": elapsed * 1000, "attempts": attempts}
        if elapsed >= timeout:
            raise TimeoutError(f"Estado no visible tras {attempts} intentos: {value!r}")
        time.sleep(0.1)


class Store:
    def __init__(self, url, collection, dimension=384, scope="official"):
        if not re.fullmatch(r"aurum_practica_[a-z0-9_]+", collection) or scope not in {
            "official",
            "class",
        }:
            raise ValueError("Nombre o scope fuera de la práctica")
        self.client = QdrantClient(url=url, timeout=25, trust_env=False)
        self.name, self.dimension, self.scope = collection, dimension, scope

    def close(self):
        self.client.close()

    def ensure(self, force_hnsw=False):
        if not self.client.collection_exists(self.name):
            self.client.create_collection(
                self.name,
                vectors_config=models.VectorParams(size=self.dimension, distance="Cosine"),
                hnsw_config=models.HnswConfigDiff(m=16, ef_construct=100, full_scan_threshold=10),
                optimizers_config=models.OptimizersConfigDiff(
                    indexing_threshold=1, default_segment_number=1
                ),
                metadata={"activity": "aurum_market", "scope": self.scope},
            )
        info = self.client.get_collection(self.name)
        vector = info.config.params.vectors
        if (
            not isinstance(vector, models.VectorParams)
            or vector.size != self.dimension
            or vector.distance != "Cosine"
            or (info.config.metadata or {}).get("scope") != self.scope
        ):
            raise ValueError("Colección incompatible")
        if force_hnsw and (
            info.config.hnsw_config.full_scan_threshold != 10
            or info.config.optimizer_config.indexing_threshold != 1
        ):
            raise ValueError("Configuración HNSW incompatible")
        self.client.create_payload_index(
            self.name, "brand", models.PayloadSchemaType.KEYWORD, wait=True
        )

    def _vector(self, vector):
        arr = np.asarray(vector, dtype=np.float32)
        if arr.shape != (self.dimension,) or not np.isfinite(arr).all() or np.linalg.norm(arr) == 0:
            raise ValueError("Vector inválido")
        return arr.tolist()

    def ingest(self, products, vectors, batch_size=192):
        if len(products) != len(vectors) or len({p["product_id"] for p in products}) != len(
            products
        ):
            raise ValueError("IDs duplicados o vectores desalineados")
        for pp, vv in zip(batches(products, batch_size), batches(vectors, batch_size), strict=True):
            points = [
                models.PointStruct(
                    id=record_id(p.get("record_id", p["product_id"]), self.scope),
                    vector=self._vector(v),
                    payload=p,
                )
                for p, v in zip(pp, vv, strict=True)
            ]
            self.client.upsert(self.name, points=points, wait=True)
        return self.count()

    def search(self, vector, k=10, brand=None, exact=False, ef=64, only_product=None):
        if type(k) is not int or k < 1:
            raise ValueError("top_k debe ser un entero positivo")
        conditions = []
        if brand is not None:
            conditions.append(
                models.FieldCondition(key="brand", match=models.MatchValue(value=brand))
            )
        if only_product is not None:
            conditions.append(models.HasIdCondition(has_id=[record_id(only_product, self.scope)]))
        hits = self.client.query_points(
            self.name,
            query=self._vector(vector),
            with_payload=True,
            limit=k,
            query_filter=models.Filter(must=conditions) if conditions else None,
            search_params=models.SearchParams(exact=exact, hnsw_ef=ef),
        ).points
        hits.sort(key=lambda p: (-p.score, p.payload["product_id"]))
        return [
            {
                "product_id": p.payload["product_id"],
                "rank": i,
                "title": p.payload["title"],
                "brand": p.payload["brand"],
                "score": float(p.score),
                "score_kind": "similarity",
                "higher_is_better": True,
            }
            for i, p in enumerate(hits, 1)
        ]

    def get(self, pid):
        points = self.client.retrieve(
            self.name, [record_id(pid, self.scope)], with_payload=True, with_vectors=True
        )
        return points[0] if points else None

    def delete_product(self, pid):
        self.client.delete(
            self.name, models.PointIdsList(points=[record_id(pid, self.scope)]), wait=True
        )

    def count(self):
        return self.client.count(self.name, exact=True).count

    def snapshot(self):
        points, offset = [], None
        while True:
            page, offset = self.client.scroll(
                self.name, limit=192, offset=offset, with_vectors=True, with_payload=True
            )
            points.extend({"id": str(p.id), "payload": p.payload, "vector": p.vector} for p in page)
            if offset is None:
                break
        points.sort(key=lambda p: p["id"])
        info = self.client.get_collection(self.name)
        raw = json.dumps(points, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return {
            "count": self.count(),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "indexed_vectors_count": info.indexed_vectors_count,
            "status": info.status.value,
            "config": info.config.model_dump(mode="json"),
        }
