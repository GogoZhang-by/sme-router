"""L1-图谱通道：两层层间聚合（GraphSAGE 风格）+ 链接预测自监督训练。

为什么用 numpy/scipy 手写而不是 PyTorch Geometric
------------------------------------------------
1) 图规模从 200 到 10 万+ 节点：邻接矩阵改用 scipy.sparse CSR 存（内存 O(边数)），
   稠密 n×n 在 10 万节点下会耗尽内存，稀疏化后单机即可承载，无 GPU 依赖；
2) 每一层的聚合与梯度都写在代码里，答辩时可以逐行解释"消息怎么传、梯度怎么回传"，
   这比"我调了 PyG"更有说服力；
3) 环境无需安装 torch（当前环境确实没有），scipy 已随 sklearn 安装，零新增依赖。

算法说明
--------
邻接归一化：A_norm = D^{-1/2} (A + I) D^{-1/2}   （加自环，避免节点丢失自身信息）
前向：      Z1 = A_norm @ X @ W1 + b1 ; H1 = ReLU(Z1)
            Z2 = A_norm @ H1 @ W2 + b2 ; H2 = Z2
训练目标：  链接预测。正样本为真实边，负样本为随机节点对；
            损失为二元交叉熵，使"有边相连的节点表征更接近"。
            该目标**不使用任何标签**，因此不会把下游奖励信息泄漏进上下文。
"""
from __future__ import annotations

import numpy as np
import scipy.sparse as sp

from sme_router import config as C


def build_graph(edges: list[dict], node_ids: list[str], node_feats: np.ndarray,
                seed: int = C.SEED) -> dict:
    """构建归一化邻接与训练用样本。node_feats 的行顺序必须与 node_ids 一致。"""
    n = len(node_ids)
    id2idx = {cid: i for i, cid in enumerate(node_ids)}
    rows: list[int] = []
    cols: list[int] = []
    upstream_cnt = np.zeros(n, dtype=np.float64)     # 入边数 = 上游邻居数
    region_cnt = np.zeros(n, dtype=np.float64)       # 同园区邻居数
    pos_pairs = []
    for e in edges:
        u, v = id2idx.get(e["source"]), id2idx.get(e["target"])
        if u is None or v is None or u == v:
            continue
        rows += [u, v]
        cols += [v, u]
        if e.get("relation") == "上下游":
            upstream_cnt[v] += 1.0                   # target 的上游是 source
        if e.get("relation") == "同园区":
            region_cnt[u] += 1.0
            region_cnt[v] += 1.0
        if u < v:
            pos_pairs.append((u, v))
    A = sp.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    A = A + sp.identity(n, format="csr")             # 自环
    d = np.asarray(A.sum(axis=1)).ravel()
    D_inv_sqrt = sp.diags(1.0 / np.sqrt(np.clip(d, 1e-9, None)), format="csr")
    A_norm = (D_inv_sqrt @ A @ D_inv_sqrt).tocsr()

    rng = np.random.default_rng(seed)
    pos_set = set(pos_pairs)
    neg_pairs = []
    while len(neg_pairs) < len(pos_pairs):
        u, v = rng.integers(0, n, 2)
        if u != v and (min(u, v), max(u, v)) not in pos_set:
            neg_pairs.append((int(min(u, v)), int(max(u, v))))

    return {"A_norm": A_norm, "X": node_feats.astype(np.float64),
            "pos": np.array(pos_pairs, dtype=np.int64),
            "neg": np.array(neg_pairs, dtype=np.int64),
            "upstream_cnt": upstream_cnt,
            "region_cnt": region_cnt,
            "n": n, "id2idx": id2idx, "n_edges": len(pos_pairs)}


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def _l2norm(H: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """逐行 L2 归一化，返回 (归一化结果, 每行原范数)。

    为什么必须归一化：节点表征若不做尺度约束，点积可达数十上百，
    sigmoid 立刻饱和，正样本与负样本的梯度都趋近于 0，训练就会卡在
    比随机猜测（BCE=0.693）更差的位置。这是本模块第一版的真实故障。
    """
    n = np.linalg.norm(H, axis=1, keepdims=True)
    return H / (n + 1e-9), n + 1e-9


def _l2norm_backward(dHn: np.ndarray, Hn: np.ndarray, n: np.ndarray) -> np.ndarray:
    """L2 归一化的反向：dH = (dHn - (dHn·Hn) Hn) / n。"""
    dot = np.sum(dHn * Hn, axis=1, keepdims=True)
    return (dHn - dot * Hn) / n


def train_graphsage(g: dict, epochs: int = C.GNN_EPOCHS, hidden: int = C.GNN_HIDDEN,
                    out: int = C.GNN_OUT, lr: float = C.GNN_LR,
                    seed: int = C.SEED) -> tuple[np.ndarray, list[float]]:
    """全批量训练两层图网络，返回 (N x out 节点表征, 每轮损失)。"""
    A, X = g["A_norm"], g["X"]
    n, d_in = X.shape
    rng = np.random.default_rng(seed)
    P = {
        "W1": rng.normal(0, np.sqrt(2.0 / d_in), (d_in, hidden)),
        "b1": np.zeros(hidden),
        "W2": rng.normal(0, np.sqrt(2.0 / hidden), (hidden, out)),
        "b2": np.zeros(out),
    }
    m = {k: np.zeros_like(v) for k, v in P.items()}
    v = {k: np.zeros_like(vv) for k, vv in P.items()}
    b1_, b2_, eps, step = 0.9, 0.999, 1e-8, 0
    losses = []

    AX = np.asarray(A @ X)                 # 稀疏@稠密；X 不变，提到循环外
    for _ in range(epochs):
        # ---- 前向 ----
        Z1 = AX @ P["W1"] + P["b1"]
        H1 = np.maximum(Z1, 0.0)
        AH1 = np.asarray(A @ H1)
        Z2 = AH1 @ P["W2"] + P["b2"]
        H2n, nrm = _l2norm(Z2)                 # 归一化后再算点积

        # ---- 链接预测损失 ----
        ep, en = g["pos"], g["neg"]
        sp = np.sum(H2n[ep[:, 0]] * H2n[ep[:, 1]], axis=1)
        sn = np.sum(H2n[en[:, 0]] * H2n[en[:, 1]], axis=1)
        pp, pn = _sigmoid(sp), _sigmoid(sn)
        loss = float(-np.mean(np.log(pp + 1e-9)) - np.mean(np.log(1 - pn + 1e-9)))
        losses.append(loss)

        # ---- 反向 ----
        dH2n = np.zeros_like(H2n)
        gp = (pp - 1.0)[:, None]
        gn = pn[:, None]
        np.add.at(dH2n, ep[:, 0], gp * H2n[ep[:, 1]])
        np.add.at(dH2n, ep[:, 1], gp * H2n[ep[:, 0]])
        np.add.at(dH2n, en[:, 0], gn * H2n[en[:, 1]])
        np.add.at(dH2n, en[:, 1], gn * H2n[en[:, 0]])
        dH2n /= max(1, len(ep))

        dZ2 = _l2norm_backward(dH2n, H2n, nrm)

        dW2 = AH1.T @ dZ2
        db2 = dZ2.sum(axis=0)
        dH1 = np.asarray(A.T @ dZ2) @ P["W2"].T
        dZ1 = dH1 * (Z1 > 0)
        dW1 = AX.T @ dZ1
        db1 = dZ1.sum(axis=0)

        grads = {"W1": dW1, "b1": db1, "W2": dW2, "b2": db2}

        # ---- Adam ----
        step += 1
        for k in P:
            m[k] = b1_ * m[k] + (1 - b1_) * grads[k]
            v[k] = b2_ * v[k] + (1 - b2_) * (grads[k] ** 2)
            mhat = m[k] / (1 - b1_ ** step)
            vhat = v[k] / (1 - b2_ ** step)
            P[k] -= lr * mhat / (np.sqrt(vhat) + eps)

    # 用训练后的参数重新前向一次，得到最终表征
    Z1 = AX @ P["W1"] + P["b1"]
    H1 = np.maximum(Z1, 0.0)
    Z2 = np.asarray(A @ H1) @ P["W2"] + P["b2"]
    H2n, _ = _l2norm(Z2)

    # 归一化会丢掉模长（≈节点度数），因此把拓扑位置显式拼回：
    # 上游邻居数决定"适合供应链订单贷"的程度，是本次图通道最关键的信号。
    up = np.asarray(g.get("upstream_cnt", np.zeros(n)), dtype=np.float64)
    rn = np.asarray(g.get("region_cnt", np.zeros(n)), dtype=np.float64)
    emb = np.hstack([H2n, np.log1p(up).reshape(-1, 1), np.log1p(rn).reshape(-1, 1)])
    return emb, losses
