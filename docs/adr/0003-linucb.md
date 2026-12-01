# ADR-0003 决策算法用 LinUCB，不用 Thompson Sampling / NeuralUCB

- 状态：已采纳
- 日期：2026-12-01

## Context

L2 需要在 12 个臂之间做上下文决策。候选：LinUCB、Thompson Sampling、NeuralUCB。

## Decision

主策略用 LinUCB（线性置信上界），基线用 ε-greedy。

## Consequences

- 正：LinUCB 的置信区间可直接可视化，选臂依据有明确公式 `θᵀx + α√(xᵀA⁻¹x)`；前端"探索强度"滑块正好对应 `α`，语义自洽。
- 负：线性模型学不到特征间非线性交互；TS 在同等样本量下探索通常更高效。
- 放弃 NeuralUCB 的理由：200 个上下文样本训神经网络必过拟合，且无 GPU。
