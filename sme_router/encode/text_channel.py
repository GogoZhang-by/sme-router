"""L1-文本通道：把公开经营信号编码为向量。

占位版 vs 真实版的边界（必须写清楚，答辩会问）
--------------------------------------------
本文件当前实现的是**手工语义编码**（8 维），只依赖信号的关键词命中，
不调用任何模型。它的作用是让整条链路先跑通、并让消融实验有对照组。

真实版替换方案（同一接口）：
  1) 用 FinBERT（Financial BERT，金融领域预训练语言模型）把每条信号文本
     编成句向量：valuesimplex/FinBERT 隐层输出做均值池化，或 FinBERT2 检索器。
  2) 对同一客户的 N 条信号做加权池化（按信号新鲜度加权），得到 TEXT_DIM 维。
  3) 情绪倾向仍保留 YiyangHKUST/finbert-tone-chinese 的三分类概率作为辅助特征。

严格禁止：把本通道描述成"理解企业财务状况"。它只读公开发布的经营信号文本。
"""
from __future__ import annotations

import numpy as np

from sme_router import config as C

EXPAND_KW = ("招聘", "中标", "产能", "著作权", "扩招")
PAIN_KW = ("账期", "客流", "应收账款")
POLICY_KW = ("纳税", "信用等级")
NEG_KW = ("舆情", "下降", "偏负")


def build_text_features(customers: list[dict]) -> tuple[np.ndarray, list[str], dict]:
    n = len(customers)
    feats = np.zeros((n, C.TEXT_DIM), dtype=np.float64)

    for i, c in enumerate(customers):
        sigs = c.get("signals", [])
        k = max(1, len(sigs))
        types = [s.get("type", "") for s in sigs]
        sent = [s.get("sentiment", "") for s in sigs]
        joined = "".join(types)

        feats[i, 0] = min(1.0, len(sigs) / 5.0)
        feats[i, 1] = sum(1 for s in sent if s == "正面") / k
        feats[i, 2] = sum(1 for s in sent if s == "负面") / k
        feats[i, 3] = sum(1 for s in sent if s == "中性") / k
        feats[i, 4] = sum(1 for t in types if any(w in t for w in EXPAND_KW)) / k
        feats[i, 5] = sum(1 for t in types if any(w in t for w in PAIN_KW)) / k
        feats[i, 6] = sum(1 for t in types if any(w in t for w in POLICY_KW)) / k
        feats[i, 7] = sum(1 for t in types if any(w in t for w in NEG_KW)) / k

    cols = ["sig_count", "pos_ratio", "neg_ratio", "neu_ratio",
            "expand_sig", "pain_sig", "policy_sig", "neg_sentiment"]
    meta = {"dim": C.TEXT_DIM, "encoder": "handcrafted_v1",
            "note": "占位实现；真实版替换为 FinBERT 句向量池化，接口不变"}
    return feats, cols, meta
