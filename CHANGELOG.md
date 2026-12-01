# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式，版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [0.1.0] - 2026-12-01

### Added

- 三层架构内核：L1 三通道编码（结构化 27 维 / 文本 8 维 / 图谱 10 维）→ PCA 合成 16 维画像向量。
- L2 决策：LinUCB（主策略）与 ε-greedy（基线），Sherman-Morrison 增量更新。
- L3 生成：四套话术模板 + 强制合规闸门（拦硬词与软承诺）。
- 仿真器：纯函数式奖励引擎，固定种子可复现。
- 消融实验：full / no_graph / no_text / structured_only 四组对照。
- 工程化基线：`pyproject.toml`、`tests/`、`.github/workflows/ci.yml`、`Makefile`、`Dockerfile`、`docs/adr/`。

### Known Limitations

- 数据为占位合成数据（固定种子），非真实业务分布。
- 图规模 200 节点，结论外推到上万节点不成立。
- 转化反馈为仿真，真实转化数据不可得。
- GraphSAGE 链接预测损失 0.97 仍偏高，尚有调优空间。
- 文本通道为手工语义编码，真实版待替换为 FinBERT 句向量。
