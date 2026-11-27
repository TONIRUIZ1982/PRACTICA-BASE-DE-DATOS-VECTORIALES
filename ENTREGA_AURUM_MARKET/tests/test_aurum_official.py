from uuid import uuid5

import pytest

from aurum_market.data import batches
from aurum_market.metrics import ann_recall, duplicate_metrics, ranking_metrics
from aurum_market.official import NS, fuse, product, validate_outputs


def test_official_id_and_metadata():
    raw = {
        "product_id": "TEST-A",
        "record_id": str(uuid5(NS, "TEST-A")),
        "brand": "  NIKＥ ",
        "title": "  A  B ",
        "color": "",
        "locale": "es",
        "text": "",
        "catalog_version": "1",
        "active": "True",
    }
    parsed = product(raw)
    assert parsed["brand"] == "nike"
    assert parsed["title"] == "A B"
    assert parsed["color"] == ""
    with pytest.raises(ValueError, match="UUID"):
        product(raw | {"product_id": "TEST-B"})


def test_batch_boundaries():
    assert list(batches(list(range(5)), 2)) == [[0, 1], [2, 3], [4]]
    with pytest.raises(ValueError):
        list(batches([1], 0))


def test_ranking_and_fidelity():
    qrels = {"a": "E", "b": "S", "c": "C", "d": "I"}
    metrics = ranking_metrics(["a", "c", "b"], qrels)
    assert metrics["recall@10"] == 1
    assert metrics["mrr@10"] == 1
    assert 0 < metrics["ndcg@10"] < 1
    assert ann_recall(["a", "b"], ["a", "c"]) == 0.5
    assert duplicate_metrics([True, False], [True, True])["precision"] == 0.5


def test_rrf_is_unique_and_rewards_agreement():
    r = fuse([{"product_id": "a"}, {"product_id": "b"}], [{"product_id": "b"}, {"product_id": "c"}])
    assert [x["product_id"] for x in r] == ["b", "a", "c"]
    assert r[0]["score_kind"] == "rrf"


def test_exact_export_contract():
    pids = {f"p{i}": {} for i in range(10)}
    data = {
        "consultas_evaluacion.csv": [{"evaluation_id": "q"}],
        "altas_evaluacion.csv": [{"incoming_id": f"d{i}"} for i in range(14)],
    }
    search = [
        {"evaluation_id": "q", "rank": i + 1, "product_id": f"p{i}", "score": 0.5}
        for i in range(10)
    ]
    duplicate = [
        {
            "incoming_id": f"d{i}",
            "predicted_duplicate": "false",
            "matched_product_id": "",
            "score": 0.3,
        }
        for i in range(14)
    ]
    metrics = dict(ndcg_at_10=0, recall_at_10=0, mrr_at_10=0, latency_p50_ms=1, latency_p95_ms=2)
    validate_outputs(search, duplicate, metrics, data, pids)
    duplicate[0]["matched_product_id"] = "p1"
    with pytest.raises(ValueError, match="vacío"):
        validate_outputs(search, duplicate, metrics, data, pids)
