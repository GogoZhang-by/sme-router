"""L2-仿真奖励引擎。

为什么需要仿真器
----------------
真实小微转化反馈无法获得（涉及客户隐私与商业机密），因此奖励只能仿真。
仿真器必须满足两条纪律：
  1) 纯函数式：同一 seed、同一输入序列，输出完全一致（可复现）；
  2) 奖励来自「客户隐性偏好 x 臂匹配度」，而不是随机数——否则学习曲线没有意义。

三层奖励（口径见 config.REWARD_WEIGHTS）
  weak   意向反馈：客户是否产生点击/咨询（二值）
  strong 申请转化：是否提交申请并通过初审（二值，条件于 weak）
  post   还款表现：后置的还款质量代理分（连续 0~1）
"""
from __future__ import annotations

import numpy as np

from sme_router import config as C

PRODUCT_KEY = {"经营周转贷": "turnover", "设备升级贷": "equip", "供应链订单贷": "supply"}
STYLE_KEY = {"政策红利型": "policy", "同业对标型": "peer",
             "场景痛点型": "pain", "数据背书型": "data"}

# 风险命中时的进攻型话术惩罚（对应前端「风险加成/降权」说明）
OFFENSIVE_STYLES = {"政策红利型"}
RISK_PENALTY = 0.15


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


class Simulator:
    def __init__(self, customers: list[dict], seed: int = C.SEED):
        self.customers = {c["customer_id"]: c for c in customers}
        self.seed = seed

    # ---------- 匹配度（确定性） ----------
    def match_score(self, customer_id: str, arm_id: str) -> float:
        c = self.customers[customer_id]
        arm = C.ARM_MAP[arm_id]
        lat = c["latent"]
        p = lat[PRODUCT_KEY[arm["product"]]]
        s = lat[STYLE_KEY[arm["style"]]]
        base = 0.5 * p + 0.5 * s
        if c.get("risk_hits") and arm["style"] in OFFENSIVE_STYLES:
            base -= RISK_PENALTY
        return float(np.clip(base, 0.0, 1.0))

    # ---------- 期望奖励（算 regret 用） ----------
    def expected_reward(self, customer_id: str, arm_id: str) -> float:
        b = self.match_score(customer_id, arm_id)
        weak = _sigmoid(3.0 * (b - 0.45))
        strong = weak * _sigmoid(3.0 * (b - 0.60))
        post = float(np.clip(0.50 + b * 0.40, 0.0, 1.0))
        w = C.REWARD_WEIGHTS
        return w["weak"] * weak + w["strong"] * strong + w["post"] * post

    def oracle_value(self, customer_id: str) -> float:
        return max(self.expected_reward(customer_id, a) for a in C.ARM_IDS)

    # ---------- 采样一步 ----------
    def step(self, customer_id: str, arm_id: str, rng: np.random.Generator) -> tuple[float, dict]:
        b = self.match_score(customer_id, arm_id)
        weak_p = _sigmoid(3.0 * (b - 0.45))
        strong_p = _sigmoid(3.0 * (b - 0.60))

        weak = 1.0 if rng.random() < weak_p else 0.0
        strong = 1.0 if (weak and rng.random() < strong_p) else 0.0
        post = float(np.clip(0.50 + b * 0.40 + rng.normal(0, 0.10), 0.0, 1.0))

        w = C.REWARD_WEIGHTS
        reward = w["weak"] * weak + w["strong"] * strong + w["post"] * post
        detail = {"match_score": round(b, 4), "weak": weak, "strong": strong,
                  "post": round(post, 4), "reward": round(float(reward), 4)}
        return float(reward), detail
