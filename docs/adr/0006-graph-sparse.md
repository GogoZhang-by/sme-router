# ADR-0006 图计算用 scipy.sparse 稀疏化，不上 GraphScope / Spark

- 状态：已采纳
- 日期：2026-12-15

## Context

P2 目标是把图通道从 200 节点扩展到 10 万+ 节点。原稠密邻接矩阵为 n×n，
10 万节点下需约 80GB 内存，必然 OOM。备选方案：

1. GraphScope（阿里，自带 GLE/GraphSAGE）——但仅提供 Linux/macOS 轮子，
   本机为 Windows + Python 3.13，`pip install graphscope` 无匹配版本；唯一出路是
   Docker 跑 Linux 容器，但宿主机仅 4.69GB 内存、已运行 HBase 与 financetech
   （Flink/Kafka 等）容器，GraphScope 镜像 ~3GB、运行时需 8GB+，会 OOM。
2. Spark + GraphFrames——GraphFrames 已停更（v0.8.0, 2019），依赖旧 Spark，
   同样 JVM 重、内存吃紧。
3. scipy.sparse CSR——scipy 已随 scikit-learn 安装，零新增依赖；稀疏邻接内存 O(边数)。

## Decision

在 `sme_router/encode/graph_channel.py` 将稠密邻接 `A_norm` 改为
`scipy.sparse.csr_matrix`，前向/反向的 `A @ X`、`A @ H1`、`A.T @ dZ2` 改为
稀疏×稠密矩阵乘；其余（L2 归一化、链接预测损失、Adam）保持不变。

## Consequences

- 正：10 万节点 / 30 万边单机跑通（端到端编码约 204s、689MB；稠密版需 ~80GB 必然 OOM）；
  200 节点结果与稠密版一致（四位小数完全一致，scipy CSR 确定性求和），四条消融数字不变；零新增依赖。
- 负：仍是单机方案，百万级节点需切分或上分布式；负采样逐条 while 循环在 10 万节点下约 6.5s
  （保留原实现以维持种子可复现——换成批量采样会改变 200 节点结果）。
- 后续 scale-out 路径：逼近单机上限时再评估 GraphScope（需 Linux + 8GB+ 内存）或 Spark，
  `build_graph` / `train_graphsage` 签名保持不变。
