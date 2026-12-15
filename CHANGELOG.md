# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 格式，版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [0.3.0] - 2026-12-15

### Added

- **数据放大**：`scripts/make_placeholder_data.py` 增加 `--scale` / `--out-dir`，可生成 10 万节点 / 30 万边压测数据（写到 `data/scaled/{n}/`，已 gitignore）；200 节点默认路径输出逐字节可复现。
- **压测脚本**：`scripts/benchmark_scale.py`，测量 10k / 100k 节点画像编码的耗时与内存。
- **ADR-0006**：图计算引擎选型（scipy.sparse 稀疏化，而非 GraphScope/Spark）。

### Changed

- **图通道稀疏化**：`sme_router/encode/graph_channel.py` 邻接矩阵 `A_norm` 由稠密 numpy 改为 scipy.sparse CSR。10 万节点 / 30 万边单机跑通（编码约 204s、689MB）；200 节点结果与稠密版一致（四位小数），四条消融数字不变。

## [0.2.0] - 2026-12-10

### Added

- **存储适配层 `sme_router/storage/`**：`CustomerStore` 协议 + `LocalFileStore`（默认）+ `HBaseStore`（REST）。
  `load_data()` 签名不变，后端由 `SME_STORAGE_BACKEND` 切换。
- **HBase 数据模型**：`sme_customer`（6 列族，含画像向量 `z:d00..d15`）、`sme_edge`（行键 `source_target_relcode`）。
- **Hive 三层建模**：ODS（贴源，保留 `latent_*`）→ DWD（PARQUET 分区，物理剔除 `latent_*`）→ DWS（特征宽表、区域×行业画像）。
- **脚本**：`scripts/export_hive_staging.py`（展平 JSON→CSV）、`scripts/load_to_hbase.py`（灌数 + 回读校验）。
- **infra**：`docker-compose.yml`（HDFS/Hive/HBase 三 profile）、建表与 DDL 执行脚本、`infra/README.md`。
- **ADR-0005**：存储适配层决策记录。
- 测试新增 `tests/test_storage.py`（8 个用例，含协议一致性与签名红线校验），总计 29 passed。

### Changed

- `sme_router/encode/pipeline.py::load_data` 内部改为委托 `get_store()`，公开签名与返回值结构不变。
- 四条消融数字保持逐位一致：full 0.6457 / no_graph 0.6297 / no_text 0.6300 / structured 0.6221。

### Fixed

- `HBaseStore` 建表请求体改为 HBase REST 要求的扁平 JSON（`{"name":..., "ColumnSchema":[...]}`）；原外层 `{"Table":{...}}` 包装会触发服务端 503（仅真实 HBase 暴露，单测未覆盖此路径）。
- `HBaseStore._request` 对 HTTP 503 增加退避重试，容忍 REST 先于 Master 就绪的启动竞态，首次灌数无需人工等待。
- `load_data()` 按节点 ID 数值序统一排序客户与边：local（文件序）与 hbase（rowkey 字符串序）返回顺序不同，会经 GNN 按位置索引的负采样放大为不同结果；排序后两后端 pipeline 输出逐行 bit-identical，并恢复原消融基线。
- `infra/docker-compose.yml` HBase healthcheck 由 `curl` 改为 `wget`：`harisekhon/hbase` 镜像无 curl，原 healthcheck 恒失败导致容器被误标 unhealthy。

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
