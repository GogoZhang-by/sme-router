# infra · 大数据底座

P1 阶段引入的本地大数据环境与建表脚本。**默认不影响纯 Python 链路**——不启动任何容器也能跑通全流程。

## 目录

```
infra/
├── docker-compose.yml       # HDFS / Hive / HBase 三组服务（profile 隔离）
├── hadoop.env               # HDFS 容器环境变量
├── .env.example             # 复制为 .env 后可覆盖密码与端口
├── hive/
│   ├── ddl/01_ods.sql       # 贴源层
│   ├── ddl/02_dwd.sql       # 明细层（物理剔除 latent_*）
│   ├── ddl/03_dws.sql       # 汇总层（特征宽表）
│   └── apply_ddl.sh         # 一键执行三段 DDL + 行数校验
├── hbase/create_tables.sh   # 幂等建表（REST）
└── staging/                 # export_hive_staging.py 产出（默认 .gitignore）
```

## 快速开始

### 1. HBase（推荐先跑这条，验证适配层）

```bash
docker compose -f infra/docker-compose.yml --profile hbase up -d
# 等待健康检查通过（约 30~60 秒），然后：
python -m scripts.load_to_hbase
# 切换后端重跑，验证数字一致：
#   Windows PowerShell: $env:SME_STORAGE_BACKEND="hbase"
#   bash:               export SME_STORAGE_BACKEND=hbase
python -m sme_router.pipeline --stage all
```

预期：回读 200 客户 / 573 边，四条消融数字与本地后端**逐位一致**。

### 2. Hive 分层建模

```bash
docker compose -f infra/docker-compose.yml --profile hive up -d
python -m scripts.export_hive_staging        # 生成 infra/staging/*.csv
bash infra/hive/apply_ddl.sh                 # 执行 ODS→DWD→DWS + 行数校验
```

HiveServer2 JDBC：`jdbc:hive2://localhost:10000/default`，Web UI：<http://localhost:10002>。

### 3. 全量

```bash
docker compose -f infra/docker-compose.yml --profile hive --profile hbase up -d
```

## 端口

| 服务 | 端口 | 用途 |
| --- | --- | --- |
| NameNode | 9870 / 8020 | Web UI / HDFS RPC |
| Hive Metastore | 9083 | Thrift |
| HiveServer2 | 10000 / 10002 | JDBC / Web UI |
| HBase Master | 16010 | Web UI |
| HBase REST | 18080 | **适配层默认入口**（避开与 financetech-api 的 8080 冲突） |
| HBase Thrift | 9090 | 备选 |
| ZooKeeper | 2181 | HBase 内置 |

## 说明与边界

- HBase 使用 **Standalone 单容器**（内含 Master/RegionServer/ZK/REST/Thrift），适合本地开发与演示；生产应改分布式部署。
- 镜像体积较大（Hadoop/Hive/HBase 合计数 GB），首次拉取耗时较长；不启动容器时仓库仍可完整运行。
- `infra/staging/` 为中间产物，已加入 `.gitignore`。
- 数据真实性声明见 [docs/DATA_DICT.md](../docs/DATA_DICT.md)，`latent_*` 仅存在于 ODS，DWD 起物理剔除。
