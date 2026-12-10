"""L2-评估：单策略实验、多策略对照、消融矩阵与绘图。

两个"后悔值"的区分（答辩要讲清楚）
- cum_reward：实际拿到的累积奖励，含采样噪声。
- cum_regret：策略性后悔 = oracle 期望值 - 所选臂的期望值。不含噪声，
  衡量的是"决策本身离最优有多远"。这才是评价 Bandit 的正确指标。
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from sme_router import config as C
from sme_router.decide.bandit import EpsilonGreedy, LinUCB


def _customer_sequence(n_customers: int, T: int, seed: int) -> np.ndarray:
    """固定客户到达序列。所有策略共用同一序列，保证比较公平。"""
    rng = np.random.default_rng(seed)
    return rng.integers(0, n_customers, T)


def run_experiment(bandit, sim, profiles: np.ndarray, customer_ids: list[str],
                   T: int = C.T_ROUNDS, seed: int = C.SEED,
                   policy_name: str | None = None) -> pd.DataFrame:
    seq = _customer_sequence(len(customer_ids), T, seed)
    rng = np.random.default_rng(seed + 7)      # 采样噪声单独一条流

    rows, cum_r, cum_reg, conv_win = [], 0.0, 0.0, []
    for t in range(T):
        ci = int(seq[t])
        cid = customer_ids[ci]
        ctx = profiles[ci]
        arm = bandit.select(ctx)
        reward, _ = sim.step(cid, arm, rng)
        bandit.update(ctx, arm, reward)

        exp = sim.expected_reward(cid, arm)
        reg = sim.oracle_value(cid) - exp

        cum_r += reward
        cum_reg += reg
        conv_win.append(1.0 if reward >= 0.5 else 0.0)
        rows.append({
            "t": t,
            "policy": policy_name or getattr(bandit, "name", "unknown"),
            "customer_id": cid,
            "arm_id": arm,
            "reward": reward,
            "cum_reward": cum_r,
            "cum_regret": cum_reg,
            "rolling_conversion": float(np.mean(conv_win[-50:])),
        })
    return pd.DataFrame(rows)


def summarize(df: pd.DataFrame, sim, customer_ids: list[str]) -> dict:
    T = len(df)
    avg = float(df["reward"].mean())
    tail = float(df["reward"].iloc[len(df) // 2:].mean())   # 后半段均值，看是否收敛
    orc = float(np.mean([sim.oracle_value(c) for c in customer_ids]))
    return {
        "policy": df["policy"].iloc[0],
        "T": T,
        "avg_reward": round(avg, 4),
        "tail_reward": round(tail, 4),
        "cum_reward": round(float(df["cum_reward"].iloc[-1]), 2),
        "cum_regret": round(float(df["cum_regret"].iloc[-1]), 2),
        "regret_per_round": round(float(df["cum_regret"].iloc[-1]) / T, 5),
        "oracle_mean": round(orc, 4),
        "efficiency": round(avg / orc, 4) if orc > 0 else 0.0,
    }


def run_ablation(profiles_dict: dict[str, np.ndarray], sim, customer_ids: list[str],
                 T: int = C.T_ROUNDS, seed: int = C.SEED) -> pd.DataFrame:
    """四组对照：full / no_graph / no_text / structured_only。

    structured_only 用 EpsilonGreedy 作极端下界：它完全不看画像，只靠试。
    """
    out = []
    for name, z in profiles_dict.items():
        if name == "structured_only":
            bandit = EpsilonGreedy(n_arms=len(C.ARM_IDS), seed=seed)
            policy = f"{name}(eps-greedy)"
        else:
            bandit = LinUCB(dim=z.shape[1], seed=seed)
            policy = f"{name}(linucb)"
        df = run_experiment(bandit, sim, z, customer_ids, T=T, seed=seed,
                            policy_name=policy)
        s = summarize(df, sim, customer_ids)
        s["variant"] = name
        out.append(s)
    return pd.DataFrame(out)


def plot_curves(df: pd.DataFrame, out_dir=None, prefix: str = "curve"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_dir = out_dir or C.EXPERIMENTS_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    ax = axes[0]
    ax.plot(df["t"], df["rolling_conversion"], lw=1.4)
    ax.set_title("Rolling conversion rate (window=50)")
    ax.set_xlabel("round")
    ax.set_ylabel("conversion")
    ax.grid(alpha=0.3)

    ax = axes[1]
    ax.plot(df["t"], df["cum_regret"], lw=1.4, color="crimson")
    ax.set_title("Cumulative strategy regret")
    ax.set_xlabel("round")
    ax.set_ylabel("regret")
    ax.grid(alpha=0.3)

    fig.tight_layout()
    fp = out_dir / f"{prefix}.png"
    fig.savefig(fp, dpi=150)
    plt.close(fig)
    return fp
