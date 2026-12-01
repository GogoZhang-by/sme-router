"""L1 图谱通道：构图 + 训练 + 维度。"""
from __future__ import annotations

from sme_router.encode.graph_channel import build_graph, train_graphsage
from sme_router.encode.structured import build_structured_features


def test_graph_embedding_dim(customers, edges):
    node_ids = [c["customer_id"] for c in customers]
    struct, _, _ = build_structured_features(customers)
    g = build_graph(edges, node_ids, struct)
    emb, losses = train_graphsage(g, epochs=5)
    # GNN_OUT(8) + 2 个拓扑特征（上游邻居数、同园区邻居数）
    assert emb.shape == (len(node_ids), 10)
    assert len(losses) == 5


def test_loss_decreases(customers, edges):
    node_ids = [c["customer_id"] for c in customers]
    struct, _, _ = build_structured_features(customers)
    g = build_graph(edges, node_ids, struct)
    _, losses = train_graphsage(g, epochs=30)
    assert losses[-1] < losses[0]
