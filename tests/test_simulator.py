"""L2 仿真奖励引擎：纯函数可复现。"""
from __future__ import annotations

import numpy as np

from sme_router.decide.simulator import Simulator


def test_simulator_deterministic(customers):
    cid = customers[0]["customer_id"]
    sim1 = Simulator(customers, seed=42)
    sim2 = Simulator(customers, seed=42)
    r1, _ = sim1.step(cid, "A01", np.random.default_rng(0))
    r2, _ = sim2.step(cid, "A01", np.random.default_rng(0))
    assert r1 == r2


def test_expected_reward_in_range(customers):
    sim = Simulator(customers, seed=42)
    cid = customers[0]["customer_id"]
    for arm in ("A01", "A06", "A12"):
        r = sim.expected_reward(cid, arm)
        assert 0.0 <= r <= 1.0
