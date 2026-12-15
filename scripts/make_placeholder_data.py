"""P0：生成占位版客户画像与图谱。

诚实声明
--------
本脚本产出的是**占位数据**，用于在真实数据到手前跑通全流程。
- 前 8 个客户（K-01~K-08）的手工字段与灵珠前端演示切片对齐，便于前后端互证。
- K-09~K-200 按统计规则合成，分布接近小微集群原型。
- 真实版将替换为：Kaggle Synthetic SME Credit Pre-Scoring Dataset（CC BY-SA 4.0）
  作为画像骨架，企查查采样 30 家企业构图（脱敏后使用）。
替换入口见 docs/DATA_DICT.md。所有随机性由 config.SEED 控制，可复现。

用法：
    python -m scripts.make_placeholder_data                  # 200 节点，写 data/ 下标准路径
    python -m scripts.make_placeholder_data --scale 100000   # 10 万节点，写 data/scaled/（压测用）
    python -m scripts.make_placeholder_data --scale 5000 --out-dir data/scaled
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from sme_router import config as C

rng = random.Random(C.SEED)

# ------------------------------------------------------------------
# 前 8 个展示样本：字段与灵珠前端截图逐项对齐
# ------------------------------------------------------------------
SHOWCASE = [
    {"cid": "K-01", "industry": "制造业", "emp": 28, "age": 8, "region": "苏州工业园区",
     "signals": [("连续两月发布生产岗招聘，扩招6人", "正面"),
                 ("中标区级产业园配套设备采购项目", "正面"),
                 ("纳税信用等级由B级提升至A级", "正面")],
     "risk": [], "completeness": 0.86},
    {"cid": "K-02", "industry": "软件服务", "emp": 15, "age": 5, "region": "南京江北新区",
     "signals": [("新增两项软件著作权登记", "正面"),
                 ("团队规模环比持平", "中性")],
     "risk": [], "completeness": 0.71},
    {"cid": "K-03", "industry": "餐饮", "emp": 6, "age": 3, "region": "杭州西湖区",
     "signals": [("所在商圈客流环比下降的讨论增多", "负面"),
                 ("纳税信用等级由M级纳入正式评价为B级", "正面"),
                 ("门店经营地址完成变更备案", "中性")],
     "risk": [("行政处罚", "1 条 · 罚款 1.2 万元")], "completeness": 0.52},
    {"cid": "K-04", "industry": "物流", "emp": 34, "age": 11, "region": "宁波北仑港区",
     "signals": [("中标公告", "正面"), ("招聘扩张", "正面"), ("纳税等级提升", "正面")],
     "risk": [], "completeness": 0.89},
    {"cid": "K-05", "industry": "软件服务", "emp": 17, "age": 4, "region": "南京江北新区",
     "signals": [("招聘扩张", "正面"), ("纳税等级提升", "正面"), ("中标公告", "正面")],
     "risk": [("劳动仲裁", "1 条 · 已结案")], "completeness": 0.77},
    {"cid": "K-06", "industry": "制造业", "emp": 40, "age": 12, "region": "无锡新吴区",
     "signals": [("纳税等级提升", "正面"), ("工商变更", "中性"), ("行业舆情偏负", "负面")],
     "risk": [("股权出质与质押", "1 条 · 出质股权 200 万元")], "completeness": 0.92},
    {"cid": "K-07", "industry": "批零业", "emp": 9, "age": 6, "region": "温州瓯海区",
     "signals": [("工商变更", "中性"), ("招聘扩张", "正面"), ("中标公告", "正面")],
     "risk": [("行政处罚", "1 条 · 罚款 0.3 万元")], "completeness": 0.59},
    {"cid": "K-08", "industry": "餐饮", "emp": 3, "age": 1, "region": "合肥蜀山区",
     "signals": [("行业舆情偏负", "负面"), ("工商变更", "中性"), ("纳税等级提升", "正面")],
     "risk": [], "completeness": 0.45},
]

POS_SIGNALS = ["招聘扩张", "中标公告", "新增产能", "纳税等级提升", "新增软件著作权登记"]
NEU_SIGNALS = ["工商变更", "门店经营地址变更备案", "经营范围调整"]
NEG_SIGNALS = ["行业舆情偏负", "所在商圈客流环比下降", "应收账款账期拉长"]

SIGNAL_POOL = [(s, "正面") for s in POS_SIGNALS] + \
              [(s, "中性") for s in NEU_SIGNALS] + \
              [(s, "负面") for s in NEG_SIGNALS]

CHAIN = [("制造业", "批零业"), ("物流", "制造业"), ("农产品加工", "批零业"), ("纺织服装", "批零业")]


def revenue_band(emp: int) -> str:
    if emp <= 5:
        return "50w 以下"
    if emp <= 15:
        return "50-200w"
    if emp <= 30:
        return "200-500w"
    if emp <= 60:
        return "500-1000w"
    return "1000w 以上"


def latent_preferences(rec: dict, degree_map: dict) -> dict:
    """计算隐性偏好分。这是仿真器与被消融实验共同依赖的"真实世界结构"。

    设计原则：三类产品各由一个可观测通道主导，四种话术各由一个可观测通道主导。
    这样"去掉文本通道"或"去掉图谱通道"才会真实造成性能损失，消融才有因果。
    """
    sig_types = [s["type"] for s in rec["signals"]]
    has_expand = any(k in t for t in sig_types for k in ("招聘", "中标", "产能", "著作权"))
    has_tax_up = any("纳税" in t for t in sig_types)
    n_neighbors = degree_map.get(rec["customer_id"], 0)
    n_upstream = rec.get("n_upstream", 0)

    # 产品倾向（0~1）
    p_turnover = 1.0 if (rec["employee_scale"] <= 15 or "应收账款账期拉长" in sig_types) else 0.35
    p_equip = 1.0 if has_expand else 0.3
    p_supply = 1.0 if n_upstream >= 2 else (0.6 if n_neighbors >= 4 else 0.25)
    n_region = rec.get("n_region", 0)

    # 话术倾向（0~1）
    s_policy = 1.0 if has_tax_up else 0.3
    # 同业对标的前提是"身边有足够多同行可比"，只能由图结构算出 -> 图通道的真增量
    s_peer = 1.0 if n_region >= 3 else (0.55 if n_region >= 2 else 0.3)
    s_pain = 1.0 if "应收账款账期拉长" in sig_types or "客流" in "".join(sig_types) else 0.4
    s_data = 1.0 if rec["completeness"] >= 0.75 else 0.3

    return {"turnover": p_turnover, "equip": p_equip, "supply": p_supply,
            "policy": s_policy, "peer": s_peer, "pain": s_pain, "data": s_data}


def _showcase_records() -> list[dict]:
    return [{
        "customer_id": s["cid"], "industry": s["industry"],
        "employee_scale": s["emp"], "revenue_band": revenue_band(s["emp"]),
        "age_years": s["age"], "region": s["region"],
        "signals": [{"type": t, "sentiment": se, "source": "公开经营信息"}
                    for t, se in s["signals"]],
        "risk_hits": [{"item": it, "detail": dt} for it, dt in s["risk"]],
        "completeness": s["completeness"],
    } for s in SHOWCASE]


def _synthetic_record(i: int) -> dict:
    """生成第 i 个合成客户。rng 调用顺序与历史实现严格一致，保证 200 节点结果可复现。"""
    emp = rng.choice([3, 5, 8, 12, 18, 25, 35, 50])
    age = rng.randint(1, 15)
    ind = rng.choice(C.INDUSTRIES)
    reg = rng.choice(C.REGIONS)
    n_sig = rng.randint(1, 3)
    sigs = rng.sample(SIGNAL_POOL, n_sig)
    # 约 12% 客户带 1 条风险命中
    risk = []
    if rng.random() < 0.12:
        item = rng.choice(C.RISK_ITEMS)
        risk = [{"item": item, "detail": rng.choice(["1 条 · 已结案", "1 条 · 处罚 0.5 万元",
                                                     "1 条 · 逾期未处理"])}]
    return {
        "customer_id": f"K-{i:02d}", "industry": ind,
        "employee_scale": emp, "revenue_band": revenue_band(emp),
        "age_years": age, "region": reg,
        "signals": [{"type": t, "sentiment": se, "source": "公开经营信息"}
                    for t, se in sigs],
        "risk_hits": risk,
        "completeness": round(rng.uniform(0.35, 0.95), 2),
    }


def _pick_distinct(n: int, k: int, exclude: int = -1) -> set[int]:
    """从 [0, n) 高效采样 k 个互异下标（可排除 exclude），O(k) 期望，避免 O(n) 全量采样。"""
    out: set[int] = set()
    while len(out) < k:
        j = rng.randrange(n)
        if j != exclude:
            out.add(j)
    return out


def _gen_edges_legacy(records: list[dict]) -> list[tuple]:
    """200 节点路径的历史构图实现，rng 调用顺序保持原样（供可复现基线）。"""
    edges = []
    by_region = {}
    by_ind = {}
    for r in records:
        by_region.setdefault(r["region"], []).append(r["customer_id"])
        by_ind.setdefault(r["industry"], []).append(r["customer_id"])

    # 同园区：团内每个节点连 2 条
    for reg, nodes in by_region.items():
        for a in nodes:
            for b in rng.sample(nodes, min(2, len(nodes) - 1)):
                if a != b:
                    edges.append((a, b, "同园区"))

    # 产业链：制造 → 批零、物流 → 制造、农产品加工 → 批零
    for up, down in CHAIN:
        ups = by_ind.get(up, [])
        downs = by_ind.get(down, [])
        if not ups or not downs:
            continue
        for u in ups:
            for d in rng.sample(downs, min(2, len(downs))):
                edges.append((u, d, "上下游"))

    # 同法人：少量
    for _ in range(int(C.N_CUSTOMERS * 0.05)):
        a, b = rng.sample(records, 2)
        edges.append((a["customer_id"], b["customer_id"], "同法人"))

    return edges


def _gen_edges_fast(records: list[dict]) -> list[tuple]:
    """大规模构图：同园区/产业链/同法人三类的度目标与历史一致，但用 O(1) 采样替代 O(n)。"""
    edges = []
    by_region = {}
    by_ind = {}
    for r in records:
        by_region.setdefault(r["region"], []).append(r["customer_id"])
        by_ind.setdefault(r["industry"], []).append(r["customer_id"])

    # 同园区：每个节点连 2 个同园区其他节点
    for nodes in by_region.values():
        n = len(nodes)
        for i, a in enumerate(nodes):
            k = min(2, n - 1)
            if k <= 0:
                continue
            for j in _pick_distinct(n, k, exclude=i):
                edges.append((a, nodes[j], "同园区"))

    # 产业链
    for up, down in CHAIN:
        ups = by_ind.get(up, [])
        downs = by_ind.get(down, [])
        if not ups or not downs:
            continue
        m = len(downs)
        for u in ups:
            k = min(2, m)
            for j in _pick_distinct(m, k):
                edges.append((u, downs[j], "上下游"))

    # 同法人：少量
    n = len(records)
    for _ in range(int(n * 0.05)):
        a, b = _pick_distinct(n, 2)
        edges.append((records[a]["customer_id"], records[b]["customer_id"], "同法人"))

    return edges


def _dedup_edges(edges: list[tuple]) -> list[dict]:
    """无向去重。"""
    seen, uniq = set(), []
    for u, v, t in edges:
        key = tuple(sorted((u, v)))
        if key in seen:
            continue
        seen.add(key)
        uniq.append({"source": u, "target": v, "relation": t})
    return uniq


def _backfill(records: list[dict], uniq: list[dict]) -> dict:
    """回填 degree / neighbors / n_upstream / n_region。返回 degree_map。"""
    adj = {}
    for e in uniq:
        adj.setdefault(e["source"], []).append((e["target"], e["relation"]))
        adj.setdefault(e["target"], []).append((e["source"], e["relation"]))

    degree_map = {k: len(v) for k, v in adj.items()}
    for r in records:
        nb = adj.get(r["customer_id"], [])
        r["graph_degree"] = len(nb)
        r["n_upstream"] = sum(1 for _, rel in nb if rel == "上下游")
        r["n_region"] = sum(1 for _, rel in nb if rel == "同园区")
        r["neighbors"] = [{"id": n, "relation": rel} for n, rel in nb[:5]]
    return degree_map


def _write(records: list[dict], uniq: list[dict], processed_dir: Path, graph_dir: Path,
           degree_map: dict) -> None:
    processed_dir.mkdir(parents=True, exist_ok=True)
    graph_dir.mkdir(parents=True, exist_ok=True)

    out = processed_dir / "customers.json"
    out.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    import csv
    ep = graph_dir / "edges.csv"
    with ep.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["source", "target", "relation"])
        w.writeheader()
        w.writerows(uniq)

    print(f"customers : {len(records)} -> {out}")
    print(f"edges     : {len(uniq)} -> {ep}")
    print(f"degree    : min={min(degree_map.values())} max={max(degree_map.values())} "
          f"avg={sum(degree_map.values())/len(degree_map):.2f}")
    rel_cnt = {}
    for e in uniq:
        rel_cnt[e["relation"]] = rel_cnt.get(e["relation"], 0) + 1
    print(f"relations : {rel_cnt}")


def build():
    """200 节点基线：写 data/processed 与 data/graph（被测试与 CI 依赖）。"""
    records = _showcase_records()
    for i in range(9, C.N_CUSTOMERS + 1):
        records.append(_synthetic_record(i))

    uniq = _dedup_edges(_gen_edges_legacy(records))
    degree_map = _backfill(records, uniq)

    for r in records:
        r["latent"] = latent_preferences(r, degree_map)

    _write(records, uniq, C.PROCESSED_DIR, C.GRAPH_DIR, degree_map)


def build_scaled(n_customers: int, out_dir: str | None = None):
    """大规模压测数据：O(N) 构图，写独立目录（默认 data/scaled/{n}，已被 .gitignore 忽略）。"""
    root = Path(out_dir) if out_dir else C.DATA_DIR / "scaled" / str(n_customers)

    records = _showcase_records()
    for i in range(9, n_customers + 1):
        records.append(_synthetic_record(i))

    uniq = _dedup_edges(_gen_edges_fast(records))
    degree_map = _backfill(records, uniq)

    for r in records:
        r["latent"] = latent_preferences(r, degree_map)

    _write(records, uniq, root / "processed", root / "graph", degree_map)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="生成占位客户画像与图谱")
    p.add_argument("--scale", type=int, default=None,
                   help="客户总数；默认 200（写 data/processed 与 data/graph）")
    p.add_argument("--out-dir", type=str, default=None,
                   help="输出根目录；大规模时默认 data/scaled")
    args = p.parse_args()

    if args.scale is None or args.scale == C.N_CUSTOMERS:
        build()
    else:
        build_scaled(args.scale, args.out_dir)
