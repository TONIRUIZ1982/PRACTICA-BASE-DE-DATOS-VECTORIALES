import json
from pathlib import Path

import pytest

from aurum_market.diagnostics import select_error_cases

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("ann_exact", [False, True])
def test_three_observed_cases_with_or_without_ann_loss(ann_exact):
    source = ROOT / (
        "tests/fixtures/ranking_ann_exact.json"
        if ann_exact
        else "evidencias/ranking_desarrollo.json"
    )
    rankings = load(source)
    diagnostics = load(ROOT / "evidencias/diagnostico_ranking.json")
    cases = select_error_cases(rankings, diagnostics)
    assert len(cases) == len({c["query_id"] for c in cases}) == 3
    assert all(c["product_id"] and c["detail"] for c in cases)
    if ann_exact:
        assert all(c["kind"] != "índice" for c in cases)
        assert any(c["kind"] == "ranking exacto" for c in cases)
    else:
        assert any(c["kind"] == "índice" for c in cases)


def test_insufficient_evidence_is_not_invented():
    with pytest.raises(ValueError, match="tres fallos observados"):
        select_error_cases([], [])
