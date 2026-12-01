"""L2 决策算法：LinUCB 与 ε-greedy。"""
from __future__ import annotations

import numpy as np

from sme_router import config as C
from sme_router.decide.bandit import EpsilonGreedy, LinUCB


def test_linucb_select_returns_valid_arm():
    bandit = LinUCB(dim=16, seed=42)
    arm = bandit.select(np.zeros(16))
    assert arm in C.ARM_IDS


def test_linucb_update_increments_count():
    bandit = LinUCB(dim=16, seed=42)
    ctx = np.ones(16)
    arm = bandit.select(ctx)
    bandit.update(ctx, arm, 1.0)
    assert bandit.counts[C.ARM_IDS.index(arm)] == 1


def test_epsilon_greedy_select():
    bandit = EpsilonGreedy(n_arms=12, seed=42)
    arm = bandit.select(np.zeros(1))
    assert arm in C.ARM_IDS


def test_sherman_morrison_matches_direct_inverse():
    """Sherman-Morrison 增量更新必须等价于直接求逆。"""
    rng = np.random.default_rng(0)
    dim = 4
    x = rng.normal(size=dim)
    A_inv = np.eye(dim)
    Ai_x = A_inv @ x
    denom = 1.0 + float(x @ Ai_x)
    updated = A_inv - np.outer(Ai_x, Ai_x) / denom
    direct = np.linalg.inv(np.eye(dim) + np.outer(x, x))
    assert np.allclose(updated, direct)
