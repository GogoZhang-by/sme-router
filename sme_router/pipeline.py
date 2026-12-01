"""端到端入口。

用法
----
    python -m sme_router.pipeline --stage p0    # 数据自检
    python -m sme_router.pipeline --stage p1    # 只跑画像编码
    python -m sme_router.pipeline --stage p2    # 跑完整实验（含消融），产出图表
    python -m sme_router.pipeline --stage all   # 全流程（默认）

产出
----
    experiments/ablation.csv        四组对照汇总表
    experiments/linucb_trace.csv    主策略逐轮轨迹
    experiments/epsilon_trace.csv   基线逐轮轨迹
    experiments/curve_linucb.png    转化率与后悔值曲线
    experiments/curve_epsilon.png
    experiments/profile_meta.json   各通道维度与图训练损失
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from sme_router import config as C
from sme_router.decide.bandit import EpsilonGreedy, LinUCB
from sme_router.decide.evaluate import plot_curves, run_ablation, run_experiment, summarize
from sme_router.decide.simulator import Simulator
from sme_router.encode.pipeline import build_profile, load_data


def stage_p0():
    customers, edges = load_data()
    print(f"[P0] customers={len(customers)} edges={len(edges)}")
    rid = [c for c in customers if c.get("risk_hits")]
    print(f"[P0] 带风险命中客户 {len(rid)} 个，示例："
          f"{[(c['customer_id'], c['risk_hits'][0]['item']) for c in rid[:3]]}")
    deg = [c.get("graph_degree", 0) for c in customers]
    print(f"[P0] 图度 min={min(deg)} max={max(deg)} avg={np.mean(deg):.2f}")
    return customers, edges


def build_all_profiles(customers, edges):
    print("[P1] 构建四组画像 ...")
    z_full, meta_full = build_profile(customers, edges, True, True)
    z_nograph, meta_ng = build_profile(customers, edges, True, False)
    z_notext, meta_nt = build_profile(customers, edges, False, True)
    z_struct, meta_st = build_profile(customers, edges, False, False)

    print(f"[P1] full          raw_dim={meta_full['raw_dim']:3d} -> z_dim={z_full.shape[1]}")
    print(f"[P1] no_graph      raw_dim={meta_ng['raw_dim']:3d}")
    print(f"[P1] no_text       raw_dim={meta_nt['raw_dim']:3d}")
    print(f"[P1] structured    raw_dim={meta_st['raw_dim']:3d}")

    gmeta = meta_full["graph"]
    if gmeta.get("final_loss") is not None:
        print(f"[P1] GraphSAGE 200 epochs, final link-pred loss = {gmeta['final_loss']:.4f}")

    C.EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
    (C.EXPERIMENTS_DIR / "profile_meta.json").write_text(
        json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "loss_history"}
                    for k, v in {"full": meta_full, "no_graph": meta_ng,
                                 "no_text": meta_nt, "structured": meta_st}.items()},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    return {"full": z_full, "no_graph": z_nograph,
            "no_text": z_notext, "structured_only": z_struct}, meta_full


def stage_p2(profiles, customers):
    ids = [c["customer_id"] for c in customers]
    sim = Simulator(customers, seed=C.SEED)
    print(f"[P2] oracle 平均期望奖励 = {np.mean([sim.oracle_value(c) for c in ids]):.4f}")

    rows = []
    for name, z in [("epsilon", None), ("linucb", profiles["full"])]:
        if name == "epsilon":
            bandit = EpsilonGreedy(n_arms=len(C.ARM_IDS), seed=C.SEED)
            df = run_experiment(bandit, sim, np.zeros_like(profiles["full"]), ids,
                                policy_name="epsilon-greedy")
        else:
            bandit = LinUCB(dim=z.shape[1], seed=C.SEED)
            df = run_experiment(bandit, sim, z, ids, policy_name="linucb")
        s = summarize(df, sim, ids)
        rows.append(s)
        df.to_csv(C.EXPERIMENTS_DIR / f"{name}_trace.csv", index=False)
        plot_curves(df, prefix=f"curve_{name}")
        print(f"[P2] {s['policy']:16s} avg={s['avg_reward']:.4f} "
              f"tail={s['tail_reward']:.4f} efficiency={s['efficiency']:.3f} "
              f"regret/round={s['regret_per_round']:.5f}")

    pd.DataFrame(rows).to_csv(C.EXPERIMENTS_DIR / "policy_compare.csv", index=False)

    print("[P2] 跑消融 ...")
    abl = run_ablation(profiles, sim, ids)
    abl.to_csv(C.EXPERIMENTS_DIR / "ablation.csv", index=False)
    print(abl[["variant", "policy", "avg_reward", "tail_reward",
               "cum_regret", "efficiency"]].to_string(index=False))
    return abl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all", choices=["p0", "p1", "p2", "all"])
    args = ap.parse_args()

    customers, edges = stage_p0()
    if args.stage == "p0":
        return
    profiles, _ = build_all_profiles(customers, edges)
    if args.stage == "p1":
        return
    stage_p2(profiles, customers)
    print("[done] 产物在 experiments/")


if __name__ == "__main__":
    main()
