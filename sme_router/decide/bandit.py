"""L2-决策算法：两种上下文多臂老虎机。

1) EpsilonGreedy —— 基线。只维护每个臂的平均奖励，按 1-eps 概率选当前最优。
   它的存在是为了证明"用上下文确实有用"：它看不见 z，只能靠运气试探。
2) LinUCB —— 主算法。对每个臂维护一个岭回归（A = I, b = 0），
   用 theta^T x + alpha * sqrt(x^T A^{-1} x) 打分。
   第一项是"这个臂看起来有多好"，第二项是"我们有多不确定"，
   alpha 控制探索强度——这就是前端滑块真正在调的东西。

A^{-1} 的更新使用 Sherman-Morrison 公式，避免每轮对 64x64 矩阵求逆：
    A' = A + x x^T
    A'^{-1} = A^{-1} - (A^{-1} x x^T A^{-1}) / (1 + x^T A^{-1} x)
"""
from __future__ import annotations

import numpy as np

from sme_router import config as C


class EpsilonGreedy:
    name = "epsilon-greedy"

    def __init__(self, n_arms: int, eps_start: float = C.EPSILON_START,
                 eps_min: float = C.EPSILON_MIN, seed: int = C.SEED):
        self.n_arms = n_arms
        self.eps_start, self.eps_min = eps_start, eps_min
        self.counts = np.zeros(n_arms)
        self.values = np.zeros(n_arms)
        self.t = 0
        self.rng = np.random.default_rng(seed)
        self.arm_ids = C.ARM_IDS

    def select(self, context: np.ndarray) -> str:
        self.t += 1
        eps = max(self.eps_min, self.eps_start * (0.99 ** self.t))
        if self.rng.random() < eps or (self.counts == 0).any():
            idx = int(self.rng.integers(0, self.n_arms))
        else:
            idx = int(np.argmax(self.values))
        return self.arm_ids[idx]

    def update(self, context: np.ndarray, arm_id: str, reward: float) -> None:
        idx = self.arm_ids.index(arm_id)
        self.counts[idx] += 1
        n = self.counts[idx]
        self.values[idx] += (reward - self.values[idx]) / n

    def state(self) -> dict:
        return {"policy": self.name,
                "arm_means": {a: float(v) for a, v in zip(self.arm_ids, self.values)},
                "arm_counts": {a: int(c) for a, c in zip(self.arm_ids, self.counts)}}


class LinUCB:
    name = "linucb"

    def __init__(self, dim: int, n_arms: int = 12, alpha: float = C.LINUCB_ALPHA,
                 seed: int = C.SEED):
        self.dim, self.n_arms, self.alpha = dim, n_arms, alpha
        self.A_inv = np.repeat(np.eye(dim)[None, :, :], n_arms, axis=0)
        self.b = np.zeros((n_arms, dim))
        self.counts = np.zeros(n_arms)
        self.arm_ids = C.ARM_IDS
        self.last_scores = np.zeros(n_arms)
        self.rng = np.random.default_rng(seed)

    def scores(self, context: np.ndarray) -> np.ndarray:
        theta = np.einsum("aij,aj->ai", self.A_inv, self.b)          # (n_arms, d)
        mean = theta @ context                                        # (n_arms,)
        var = np.einsum("i,aij,j->a", context, self.A_inv, context)
        return mean + self.alpha * np.sqrt(np.clip(var, 0, None))

    def select(self, context: np.ndarray) -> str:
        self.last_scores = self.scores(context)
        return self.arm_ids[int(np.argmax(self.last_scores))]

    def update(self, context: np.ndarray, arm_id: str, reward: float) -> None:
        idx = self.arm_ids.index(arm_id)
        x = context
        Ai = self.A_inv[idx]
        Ai_x = Ai @ x
        denom = 1.0 + float(x @ Ai_x)
        self.A_inv[idx] = Ai - np.outer(Ai_x, Ai_x) / denom
        self.b[idx] += reward * x
        self.counts[idx] += 1

    def state(self) -> dict:
        return {"policy": self.name,
                "arm_counts": {a: int(c) for a, c in zip(self.arm_ids, self.counts)},
                "last_scores": {a: float(s) for a, s in zip(self.arm_ids, self.last_scores)}}
