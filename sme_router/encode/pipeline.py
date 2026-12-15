"""L1-统一画像管线：三通道拼接 -> 标准化 -> 降维到统一维度 z。

对外只暴露 build_profile()，L2 只认这个函数产出的 (n, PROFILE_DIM) 矩阵。
use_text / use_graph 两个开关供消融实验使用，默认全开。
"""
from __future__ import annotations

import re

import numpy as np
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler

from sme_router import config as C
from sme_router.encode import graph_channel as G
from sme_router.encode import structured as S
from sme_router.encode import text_channel as T
from sme_router.storage import LocalFileStore, get_store


def _id_key(cid: str) -> tuple[int, object]:
    """节点 ID 数值排序键：K-01..K-200 按数字升序，避免字符串序把 K-100 排到 K-18 前。

    原始数据文件即按此顺序生成；统一数值序后，local（文件序）与 hbase（rowkey 字符串序）
    读出的节点顺序被对齐到同一 canonical 序，下游 GNN 按位置索引的负采样结果才跨后端一致。
    """
    m = re.search(r"\d+", cid)
    return (0, int(m.group())) if m else (1, cid)


def load_data(processed: str | None = None, edges_path: str | None = None):
    """读取客户表与边表。

    数据来源由 ``config.STORAGE_BACKEND`` 决定（``local`` 读 data/ 目录，
    ``hbase`` 走 HBase REST）。显式传入 ``processed`` / ``edges_path`` 时
    强制走本地文件，便于测试与离线消融。**函数签名与返回值结构保持不变。**

    返回前按 canonical key 排序（客户按 customer_id，边按 source/target/
    relation）：不同后端返回顺序不同（local 为文件序、hbase 按 rowkey），
    而下游 GNN 用固定 seed 按位置索引采样正负边，顺序差异会被放大为不同的
    训练信号。统一排序后 local 与 hbase 后端结果可复现且完全一致。
    """
    if processed is not None or edges_path is not None:
        store = LocalFileStore(processed_path=processed, edges_path=edges_path)
    else:
        store = get_store()
    customers = sorted(store.load_customers(), key=lambda c: _id_key(c["customer_id"]))
    edges = sorted(store.load_edges(),
                   key=lambda e: (_id_key(e.get("source", "")),
                                  _id_key(e.get("target", "")),
                                  e.get("relation", "")))
    return customers, edges


def build_profile(customers: list[dict], edges: list[dict],
                  use_text: bool = True, use_graph: bool = True,
                  dim: int = C.PROFILE_DIM, seed: int = C.SEED,
                  return_parts: bool = False):
    """构建统一画像向量。

    返回 (z, meta)。当 return_parts=True 时额外返回各通道原始矩阵，
    用于消融归因与可视化。
    """
    node_ids = [c["customer_id"] for c in customers]

    struct, s_cols, s_meta = S.build_structured_features(customers)
    parts = {"structured": struct}

    if use_text:
        text, t_cols, t_meta = T.build_text_features(customers)
        parts["text"] = text
    else:
        t_meta = {"dim": 0, "encoder": "disabled"}

    if use_graph:
        g = G.build_graph(edges, node_ids, struct, seed=seed)
        emb, losses = G.train_graphsage(g, seed=seed)
        parts["graph"] = emb
        g_meta = {"dim": emb.shape[1], "n_edges": g["n_edges"],
                  "final_loss": float(losses[-1]), "loss_history": losses}
    else:
        g_meta = {"dim": 0, "encoder": "disabled"}

    blocks = [struct] + ([parts["text"]] if use_text else []) + \
             ([parts["graph"]] if use_graph else [])
    raw = np.hstack(blocks)

    raw = StandardScaler().fit_transform(raw)

    if raw.shape[1] > dim:
        z = PCA(n_components=dim, random_state=seed).fit_transform(raw)
        reduced = True
    else:
        z, reduced = raw, False

    if z.shape[1] < dim:
        z = np.pad(z, ((0, 0), (0, dim - z.shape[1])))

    meta = {
        "dim": int(z.shape[1]),
        "raw_dim": int(raw.shape[1]),
        "pca_applied": reduced,
        "use_text": use_text,
        "use_graph": use_graph,
        "structured": s_meta,
        "text": t_meta,
        "graph": g_meta,
    }
    return (z, meta, parts) if return_parts else (z, meta)
