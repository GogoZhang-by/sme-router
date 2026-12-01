"""L1 结构化通道。"""
from __future__ import annotations

from sme_router.encode.structured import build_structured_features


def test_structured_dim(customers):
    X, cols, meta = build_structured_features(customers)
    assert X.shape == (len(customers), 27)
    assert meta["dim"] == 27
    assert len(cols) == 27


def test_fill_ratio_recorded(customers):
    _, _, meta = build_structured_features(customers)
    assert "fill_ratio" in meta
    for v in meta["fill_ratio"].values():
        assert 0.0 <= v <= 1.0
