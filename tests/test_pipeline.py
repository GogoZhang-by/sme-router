"""端到端画像管线与数据完整性。"""
from __future__ import annotations

from sme_router.encode.pipeline import build_profile


def test_load_data_counts(customers, edges):
    assert len(customers) == 200
    assert len(edges) == 573


def test_build_profile_dim(customers, edges):
    z, meta = build_profile(customers, edges)
    assert z.shape == (len(customers), 16)
    assert meta["dim"] == 16
    assert meta["raw_dim"] == 45


def test_ablation_variants_same_shape(customers, edges):
    z_full, _ = build_profile(customers, edges, use_text=True, use_graph=True)
    z_ng, _ = build_profile(customers, edges, use_text=True, use_graph=False)
    z_nt, _ = build_profile(customers, edges, use_text=False, use_graph=True)
    assert z_full.shape == z_ng.shape == z_nt.shape
