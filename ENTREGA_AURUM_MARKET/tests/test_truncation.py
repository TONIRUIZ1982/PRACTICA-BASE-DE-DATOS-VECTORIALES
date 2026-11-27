import gzip
import hashlib
import json

import numpy as np
import pytest

from aurum_market.embeddings import Encoder, encode_catalogue
from aurum_market.truncation import DEVELOPMENT_FILES, coverage, load_development, paired_comparison


def test_loader_opens_only_the_three_development_inputs(tmp_path, monkeypatch):
    manifest = {"snapshot_id": "unit-test", "files": {}, "counts": {}}
    for name, count_key in DEVELOPMENT_FILES.items():
        raw = b"id\nexample\n"
        if name.endswith(".gz"):
            raw = gzip.compress(raw)
        (tmp_path / name).write_bytes(raw)
        manifest["files"]["datos/alumnado/" + name] = hashlib.sha256(raw).hexdigest()
        manifest["counts"][count_key] = 1
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    from aurum_market import truncation

    original = truncation.rows
    opened = []

    def guarded(path):
        assert path.name in DEVELOPMENT_FILES
        opened.append(path.name)
        return original(path)

    monkeypatch.setattr(truncation, "rows", guarded)
    data, provenance = load_development(tmp_path)
    assert set(opened) == set(DEVELOPMENT_FILES) == set(data) == set(provenance["files"])
    (tmp_path / "consultas_desarrollo.csv").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        load_development(tmp_path)


def test_embedding_caches_are_separate_for_each_limit(tmp_path):
    class FakeEncoder:
        def __init__(self, limit):
            self.max_tokens = limit
            self.calls = 0

        def encode(self, texts, prefix):
            self.calls += 1
            result = np.zeros((len(texts), 384), dtype=np.float32)
            result[:, self.max_tokens % 384] = 1
            return result

    first, second = FakeEncoder(96), FakeEncoder(192)
    raw = [{"title": "explicit test fixture"}]
    a = encode_catalogue(first, raw, tmp_path, "test")
    b = encode_catalogue(second, raw, tmp_path, "test")
    again = encode_catalogue(first, raw, tmp_path, "test")
    assert not np.array_equal(a, b)
    np.testing.assert_array_equal(a, again)
    assert first.calls == second.calls == 1
    assert len(list(tmp_path.glob("*.npy"))) == 2


def test_invalid_limit_fails_before_model_loading(tmp_path):
    for value in [True, 0, 513, "96"]:
        with pytest.raises(ValueError, match="max_tokens"):
            Encoder(tmp_path, max_tokens=value)


def test_coverage_and_paired_deltas():
    result = coverage(np.array([10, 100, 200]), 96)
    assert result["truncated"] == 2
    assert result["tokens_removed_fraction"] == pytest.approx(108 / 310)
    assert coverage(np.array([10, 100, 200]), 384)["truncated"] == 0
    comparison = paired_comparison([0.4, 0.5, 0.1], [0.2, 0.5, 0.3])
    assert comparison["wins"] == comparison["ties"] == comparison["losses"] == 1
    assert comparison["mean_delta"] == pytest.approx(0)
    assert paired_comparison([0.5], [0.5])["bootstrap_95_percentile"] == [0, 0]
