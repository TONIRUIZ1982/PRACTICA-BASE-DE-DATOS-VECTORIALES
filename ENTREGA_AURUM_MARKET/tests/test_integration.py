"""Native SDK checks; use --run-integration and a local Qdrant."""

import uuid

import numpy as np
import pytest

from aurum_market.official import NS, product
from aurum_market.operations import apply_events
from aurum_market.store import Store

pytestmark = pytest.mark.integration


@pytest.fixture
def store(qdrant_url):
    instance = Store(qdrant_url, "aurum_practica_test_" + uuid.uuid4().hex, dimension=3)
    try:
        instance.ensure()
        yield instance
    finally:
        # No implicit collection cleanup: keep the namespace for inspection.
        instance.close()


def item(pid="test1", brand="A"):
    return product(
        dict(
            product_id=pid,
            record_id=str(uuid.uuid5(NS, pid)),
            title="test product",
            brand=brand,
            color="",
            text="",
            locale="es",
            catalog_version="1",
            active="True",
        )
    )


def test_empty_filters_and_idempotency(store):
    assert store.search([1, 0, 0]) == []
    products = [item(), item("test2", "B")]
    vectors = [[1, 0, 0], [0, 1, 0]]
    assert store.ingest(products, vectors, batch_size=1) == 2
    before = store.snapshot()["sha256"]
    assert store.ingest(products, vectors, batch_size=1) == 2
    assert before == store.snapshot()["sha256"]
    assert store.search([1, 0, 0], brand="b")[0]["product_id"] == "test2"
    assert store.search([1, 0, 0], brand="missing") == []
    for vector in [[0, 0, 0], [1, 0], [float("nan"), 0, 0]]:
        with pytest.raises(ValueError):
            store.search(vector)


def test_changed_vector_order_and_delete_replay(store):
    first = item()
    changed = first | {"title": "updated", "brand": "b", "catalog_version": 2}
    base = {"record_id": first["record_id"], "product_id": first["product_id"]}
    events = [
        base | {"sequence": 2, "operation": "update", "product": changed, "vector": [0, 1, 0]},
        base | {"sequence": 1, "operation": "upsert", "product": first, "vector": [1, 0, 0]},
    ]
    trace = apply_events(store, events)
    assert [e["sequence"] for e in trace] == [1, 2]
    assert store.get(first["record_id"]).payload == changed
    np.testing.assert_allclose(store.get(first["record_id"]).vector, [0, 1, 0])
    before = store.snapshot()["sha256"]
    apply_events(store, events)
    assert before == store.snapshot()["sha256"]
    deletion = [base | {"sequence": 3, "operation": "delete", "product": None, "vector": [0, 1, 0]}]
    apply_events(store, deletion)
    apply_events(store, deletion)
    assert store.count() == 0 and store.get(first["record_id"]) is None


def test_schema_and_invalid_sequence(store, qdrant_url):
    other = Store(qdrant_url, store.name, dimension=4)
    try:
        with pytest.raises(ValueError):
            other.ensure()
    finally:
        other.close()
    with pytest.raises(ValueError):
        apply_events(store, [{"sequence": 1}, {"sequence": 1}])


def test_unavailable_is_error_not_empty():
    from qdrant_client.http.exceptions import ResponseHandlingException

    bad = Store("http://127.0.0.1:1", "aurum_practica_test_unavailable", dimension=3)
    try:
        with pytest.raises(ResponseHandlingException):
            bad.search([1, 0, 0])
    finally:
        bad.close()
