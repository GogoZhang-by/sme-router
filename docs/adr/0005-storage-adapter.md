# ADR-0005 引入存储适配层，数据源可切换（本地文件 / HBase）

- 状态：已采纳
- 日期：2026-12-10

## Context

P1 阶段要把「JSON/CSV 文件」升级为「Hive 数仓 + HBase 画像库」。但 HANDOFF 与架构纪律明确要求：
**不得改动 `encode/` 与 `decide/` 的接口签名**。同时项目必须保持"克隆即跑"——评委没有 Hadoop
环境时也要能复现四条消融数字。

这两个要求直接冲突：若让编码层直接调 HBase，则本地环境无法运行；若只保留文件，则大数据能力无从体现。

## Decision

新增 `sme_router/storage/` 适配层，用 `CustomerStore` 协议抽象数据源：

```
encode.pipeline.load_data()  ──►  storage.get_store()  ──┬─► LocalFileStore（默认，读 data/）
                                                         └─► HBaseStore（REST，读 HBase）
```

- `load_data(processed=None, edges_path=None)` **签名与返回值结构完全不变**；内部改为委托 store。
- 显式传入路径时强制本地文件，保证测试可隔离。
- 后端由 `config.STORAGE_BACKEND` / 环境变量 `SME_STORAGE_BACKEND` 选择，默认 `local`。
- HBase 走 REST（标准库 `urllib`），**不引入 happybase/thrift 依赖**。

## Consequences

- 正：同一套编码/决策代码，不改一行即可在「本地文件」与「HBase」之间切换；本地默认路径零依赖、15 秒可跑。
- 正：新增后端（Hive/JDBC、对象存储）只需实现协议并注册，扩展成本低。
- 负：多了一层间接调用；HBase 后端的网络/序列化开销需在 P3 用连接池与批写优化。
- 负：`latent_*` 经 HBase 往返后仍需保证不被编码层使用——由 `config.LATENT_KEYS` 与 DWD 物理剔除双重约束兜底。
