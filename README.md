# sme-router · 普惠小微获客策略路由台

> 单人多臂老虎机（Multi-Armed Bandit，MAB）Agent：读懂客户 → 决定推什么 → 决定怎么说 → 回写反馈。
> 赛事：浙商灵珠杯 · 高校 AI 应用创新挑战赛 · 赛道 05（AI 赋能金融服务与风险管理）

---

## 这个项目在解决什么

客户经理手上有几百个小微客户，但只知道"这家有 28 人、做过 8 年、在苏州工业园区"。
他不知道该推经营周转贷还是设备升级贷，不知道开口第一句该说什么，也不知道这个人值不值得碰。

本系统把三件事拆开做：

1. **读懂客户（L1）**：结构化字段 + 公开经营文本 + 企业关联图谱，三条通道合成一个 16 维画像向量 `z`。
2. **决定推什么（L2）**：以 `z` 为上下文的多臂老虎机，在 12 个臂（3 产品 × 4 话术）之间选择。
3. **决定怎么说（L3）**：按选定策略生成话术，并强制过合规闸门。

**架构纪律：GNN 与 FinBERT 只站在 L1 输出向量，决策权只在 L2 的 Bandit 手里。** 任何让图模型直接决定推什么的实现都违反架构。

## 快速开始

依赖：Python 3.10+、numpy、pandas、scikit-learn、matplotlib。**不需要 torch，无 GPU 依赖。**

```bash
# 1. 安装（可选，也可直接 python -m 运行）
pip install -e ".[dev]"

# 2. 生成占位数据（200 客户 + 573 条图边，固定种子可复现）
python -m scripts.make_placeholder_data

# 3. 端到端跑通（约 15 秒，产出四行消融表与曲线图）
python -m sme_router.pipeline --stage all

# 4. 单独看话术生成与合规拦截
python -m sme_router.generate.script_gen
```

`--stage` 可选 `p0`（数据自检）/ `p1`（只跑编码）/ `p2`（完整实验 + 消融）/ `all`（默认）。

## 测试

```bash
pytest            # 平铺 7 个用例，覆盖三通道、Bandit、仿真器、合规
make check        # ruff + mypy + pytest 一键体检（需 make）
```

## 目录结构

```
sme_router/                 # 可安装源码包
├── config.py               # 所有常量集中于此，禁止散落
├── encode/                 # L1：structured / text_channel / graph_channel / pipeline
├── decide/                 # L2：simulator / bandit / evaluate
├── generate/               # L3：script_gen / compliance
├── storage/                # 数据源适配层：local（默认）/ hbase
└── pipeline.py             # 端到端入口
scripts/make_placeholder_data.py
scripts/export_hive_staging.py   # 展平为 Hive ODS 装载 CSV
scripts/load_to_hbase.py         # 灌入 HBase 并回读校验
scripts/benchmark_scale.py       # P2 压测：10k/100k 节点编码耗时与内存
tests/                      # pytest 用例
data/{processed,graph}      # 脱敏后的占位数据（data/raw 不入库）
experiments/                # 消融表 + 曲线 + 逐轮轨迹（可复现产物）
infra/                      # 大数据底座：docker-compose + Hive DDL + HBase 建表
docs/                       # DECISIONS / DATA_DICT / EXPERIMENTS / HANDOFF / adr / figures
```

## 大数据底座（P1）

数据源默认读本地文件，**不启动任何容器也能跑通全流程**。需要演示 Hive / HBase 时：

```bash
# HBase：建表 + 灌数 + 回读校验，然后可切换后端重跑
docker compose -f infra/docker-compose.yml --profile hbase up -d
python -m scripts.load_to_hbase
# export SME_STORAGE_BACKEND=hbase   （Windows: $env:SME_STORAGE_BACKEND="hbase"）
python -m sme_router.pipeline --stage all

# Hive：ODS→DWD→DWS 分层建模
docker compose -f infra/docker-compose.yml --profile hive up -d
python -m scripts.export_hive_staging
bash infra/hive/apply_ddl.sh
```

| 层 | 表 | 职责 |
| --- | --- | --- |
| ODS | `ods_customer` / `ods_customer_signal` / `ods_customer_risk` / `ods_edge` | 贴源，保留 `latent_*` |
| DWD | `dwd_customer` / `dwd_customer_signal` / `dwd_customer_risk` / `dwd_edge` | 清洗去重，**物理剔除 `latent_*`** |
| DWS | `dws_customer_feature` / `dws_region_industry` | 聚合宽表，供模型与报表 |

细节见 [infra/README.md](infra/README.md) 与 [docs/DATA_DICT.md](docs/DATA_DICT.md) 第六、七节。

## 图计算规模化（P2）

图通道已从稠密 numpy 邻接矩阵改为 scipy.sparse CSR（ADR-0006），单机即可从 200 节点扩展到 10 万+ 节点：

```bash
# 数据放大：生成 10 万节点 / 30 万边（写到 data/scaled/100000/，已 gitignore）
python -m scripts.make_placeholder_data --scale 100000

# 压测：画像编码在 10k / 100k 节点下的耗时与内存
python -m scripts.benchmark_scale --n 10000
python -m scripts.benchmark_scale --n 100000
```

| 节点数 | 边数 | 编码耗时 | 内存 |
| --- | --- | --- | --- |
| 10,000 | 30,556 | ~18s | ~229MB |
| 100,000 | 304,773 | ~204s | ~689MB |

200 节点基线结果与稠密版一致（full 0.6457 / no_graph 0.6297 / no_text 0.6300 / structured 0.6221，四位小数完全一致），缩放不牺牲可复现性。

## 当前状态

| 层 | 状态 | 说明 |
| --- | --- | --- |
| L1 三通道编码 | ✅ 跑通 | 结构化 27 维 + 文本 8 维 + 图 10 维 |
| 图计算规模化 | ✅ 跑通 | scipy.sparse 稀疏化，10 万节点单机可跑（ADR-0006） |
| L2 Bandit 闭环 | ✅ 跑通 | LinUCB 效率 87.86%，优于 ε-greedy 基线 |
| L3 话术 + 合规 | ✅ 跑通 | 模板版，可拦"先批下来"类软承诺 |
| 消融实验 | ✅ 跑通 | 去图谱 −1.59pp，去文本 −1.57pp |
| 真实数据 | ⏳ 待替换 | 当前为占位数据，见 `docs/DATA_DICT.md` |

## 三条不能碰的红线

1. 不伪造数据。所有实验数字必须由代码跑出，种子可复现。
2. 不夸大技术。README 里不出现没跑通的模块。
3. 不出现真实企业名、法人姓名、统一社会信用代码。公开材料只用 `K-01` 这类代号。

## 引用

见 [CITATION.cff](CITATION.cff)。许可证为 Apache-2.0，详见 [LICENSE](LICENSE)。

> （注：部分内容由豆包 AI 生成）
