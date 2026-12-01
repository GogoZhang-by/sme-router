"""L1 文本通道。"""
from __future__ import annotations

from sme_router.encode.text_channel import build_text_features


def test_text_dim(customers):
    X, cols, meta = build_text_features(customers)
    assert X.shape == (len(customers), 8)
    assert meta["dim"] == 8
    assert len(cols) == 8


def test_text_values_in_range(customers):
    X, _, _ = build_text_features(customers)
    assert (X >= 0.0).all()
    assert (X <= 1.0).all()
