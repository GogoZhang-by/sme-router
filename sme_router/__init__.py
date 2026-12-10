"""普惠小微获客策略路由台（sme-router）。

三层架构（决策权只在 L2 的 Bandit，GNN / FinBERT 只准出现在 L1）：

    L1  encode/    三通道编码（结构化 / 文本 / 图谱）-> 16 维画像向量 z
    L2  decide/    上下文多臂老虎机（LinUCB 主策略 / ε-greedy 基线）
    L3  generate/  话术生成 + 合规闸门（强制过 check_script）

对外唯一端到端入口是 ``sme_router.pipeline``。
"""

__version__ = "0.2.0"
