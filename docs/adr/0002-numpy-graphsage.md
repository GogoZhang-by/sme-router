# ADR-0002 图网络用 numpy 手写，不用 PyTorch Geometric

- 状态：已采纳
- 日期：2026-12-01

## Context

图通道需要对 200 节点 / 573 边的企业关联图做表征学习。可选 PyG（PyTorch Geometric）现成的 `SAGEConv`，或手写两层 GraphSAGE。

## Decision

在 `sme_router/encode/graph_channel.py` 用稠密矩阵手写两层 GraphSAGE 前向与反向传播（含 L2 归一化与对应反向）。

## Consequences

- 正：本期图仅 200 节点，稠密乘法比稀疏框架更快（全流程 15 秒）；交件包不带 torch 依赖，复现门槛低；每一层聚合与梯度都写在代码里，可逐行解释。
- 负：无 GPU 加速，无法扩展到上万节点；需自行维护反向传播正确性。

> 更新（2026-12-15）：扩展性瓶颈已由 ADR-0006（scipy.sparse 稀疏化）解决——
> 200 节点结果保持不变，10 万节点单机可跑。
