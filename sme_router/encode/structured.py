"""L1-结构化通道：把工商与规模字段编成数值向量。

设计约定
--------
- 缺失值一律用行业中位数填充，并记录填充比例（写入返回的 meta），供论文/答辩说明数据质量。
- 归一化一律用 log1p + 稳定缩放，避免个别大企业把整列压平。
"""
from __future__ import annotations

import numpy as np

from sme_router import config as C


def _onehot(values: list[str], vocab: list[str]) -> np.ndarray:
    idx = {v: i for i, v in enumerate(vocab)}
    m = np.zeros((len(values), len(vocab)), dtype=np.float64)
    for r, v in enumerate(values):
        if v in idx:
            m[r, idx[v]] = 1.0
    return m


def build_structured_features(customers: list[dict]) -> tuple[np.ndarray, list[str], dict]:
    """返回 (N x k 数组, 列名, 元信息)。"""
    n = len(customers)

    emp = np.array([c.get("employee_scale", np.nan) for c in customers], dtype=float)
    age = np.array([c.get("age_years", np.nan) for c in customers], dtype=float)
    comp = np.array([c.get("completeness", np.nan) for c in customers], dtype=float)

    fill_ratio = {}
    for name, arr in (("employee_scale", emp), ("age_years", age), ("completeness", comp)):
        miss = np.isnan(arr)
        fill_ratio[name] = float(miss.mean())
        if miss.any():
            med = np.nanmedian(arr)
            arr[miss] = med if not np.isnan(med) else 0.0

    cols, feats = [], []

    def add(name, v):
        cols.append(name)
        feats.append(v.reshape(-1, 1))

    add("emp_log", np.log1p(emp))
    add("age_log", np.log1p(age))
    add("completeness", comp)

    rb = [c.get("revenue_band", "") for c in customers]
    rb_vocab = ["50w 以下", "50-200w", "200-500w", "500-1000w", "1000w 以上"]
    m = _onehot(rb, rb_vocab)
    for i, v in enumerate(rb_vocab):
        add(f"rev_{i}", m[:, i])

    ind = [c.get("industry", "") for c in customers]
    m = _onehot(ind, C.INDUSTRIES)
    for i, v in enumerate(C.INDUSTRIES):
        add(f"ind_{v}", m[:, i])

    reg = [c.get("region", "") for c in customers]
    m = _onehot(reg, C.REGIONS)
    for i, v in enumerate(C.REGIONS):
        add(f"reg_{v}", m[:, i])

    risk_cnt = np.array([len(c.get("risk_hits", [])) for c in customers], float)
    risk_sev = np.array([
        sum(C.RISK_SEVERITY.get(h["item"], 1) for h in c.get("risk_hits", []))
        for c in customers
    ], float)
    add("risk_count", risk_cnt)
    add("risk_severity", risk_sev)

    n_sig = np.array([len(c.get("signals", [])) for c in customers], float)
    add("n_signals", n_sig)

    X = np.hstack(feats)
    meta = {"fill_ratio": fill_ratio, "dim": X.shape[1], "columns": cols}
    return X, cols, meta
