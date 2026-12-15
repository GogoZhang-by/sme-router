# 数据字典

## 一、真实性声明（必须原样保留在作品说明里）

当前 `data/` 下所有文件均为**占位数据**，由 `scripts/make_placeholder_data.py` 按固定种子生成，用于在真实数据到手前跑通全流程。

- 前 8 个客户（K-01~K-08）的字段与灵珠前端演示切片逐项对齐，用于前后端互证。
- K-09~K-200 按统计规则合成。
- **这些数字不是真实企业数据，也不代表真实市场分布。** 演示界面与实验报告都必须标注这一点。

## 二、真实版替换方案

| 用途 | 数据源 | 许可 / 约束 | 替换方式 |
| --- | --- | --- | --- |
| 客户画像骨架 | Kaggle `Synthetic SME Credit Pre-Scoring Dataset`（CredXAI-RM 项目） | CC BY-SA 4.0，需署名，可作为合成数据再分发 | 放到 `data/raw/`，在 `scripts/` 下写转换脚本映射到下方字段表 |
| 企业关联图谱 | 企查查开放接口，采样同一园区/同一产业链 30 家企业 | 公开工商信息 | 采样后**立即脱敏**，写入 `data/graph/`，原始名称不落盘 |
| 转化反馈 | 本地仿真器生成 | 自建 | 不替换。真实转化不可得，这一点必须在报告中主动说明 |

**替换时不许做的事**：把真实企业名称、法人姓名、统一社会信用代码写进任何提交文件；把 `data/raw/` 打进 ZIP。

## 三、客户记录字段

| 字段 | 类型 | 含义 | 来源 | 缺失处理 |
| --- | --- | --- | --- | --- |
| `customer_id` | str | 客户代号 `K-01`~`K-200` | 生成 | 不可缺 |
| `industry` | str | 行业（8 类） | 工商登记 | 填"未分类" |
| `employee_scale` | int | 员工数 | 工商年报/招聘信息 | 行业中位数 |
| `revenue_band` | str | 收入档位（5 档） | 年报/估算 | 填中档 |
| `age_years` | int | 成立年限 | 成立日期 | 中位数 |
| `region` | str | 所属区域（8 个园区/城区） | 注册地址 | 填"未知区域" |
| `signals[]` | list | 公开经营信号，每条含 `type` / `sentiment`(正面/中性/负面) / `source` | 公开资讯、公告、招聘 | 允许为空 |
| `risk_hits[]` | list | 风险命中项，含 `item`（负面清单 10 项之一）与 `detail` | 工商/司法/税务公开信息 | **空数组表示"未核查"，不等于"无风险"** |
| `completeness` | float | 画像数据完整度 0~1 | 由缺失率计算 | 缺失按 0.5 处理 |
| `graph_degree` | int | 图中邻居数 | 构图结果 | 0 |
| `n_upstream` | int | 上游邻居数（产业链） | 构图结果 | 0 |
| `n_region` | int | 同园区邻居数 | 构图结果 | 0 |
| `neighbors[]` | list | 邻近企业 `id` + `relation` | 构图结果 | 空 |
| `latent` | dict | 隐性偏好分（仿真器与消融依赖，**决策器不可见**） | 构造 | 不可缺 |

> `latent` 是**仿真标签**，不是业务字段。放进数据文件是为了让仿真器可复现，但它绝不能作为 Bandit 的输入特征——那等于作弊。

## 四、图的边

`data/graph/edges.csv`，三个字段：`source` / `target` / `relation`。

| relation | 含义 | 数量（占位版） |
| --- | --- | --- |
| 同园区 | 同区域注册 | 371 |
| 上下游 | 产业链上下游（source 为上游供应商） | 192 |
| 同法人 | 疑似同一控制人 | 10 |

节点即客户（`customer_id`），无独立节点表。

## 五、负面清单 10 项（与前端「准入筛查」一一对应）

司法涉诉、失信被执行、行政处罚、经营异常、欠税公告、税收违法、股权出质与质押、动产抵押、劳动仲裁、政府约谈。

**准入三档命名**（徽章与结论必须统一）：`可触达` / `需留意` / `需谨慎`。

**铁律：字段查无记录时显示"未核查"（灰），绝不显示"安全"（绿）。**"查不到"和"没有问题"是两件事。

## 六、数仓分层（Hive）

`infra/hive/ddl/` 提供三层建模，对应 `scripts/export_hive_staging.py` 展平出的 CSV。

| 层 | 表 | 说明 | 关键约束 |
| --- | --- | --- | --- |
| ODS | `ods_customer` / `ods_customer_signal` / `ods_customer_risk` / `ods_edge` | 贴源，EXTERNAL TABLE 直读 HDFS CSV | 保留 `latent_*` 七列 |
| DWD | `dwd_customer` / `dwd_customer_signal` / `dwd_customer_risk` / `dwd_edge` | 清洗、去重、类型规整，PARQUET + 按 `dt` 分区 | **物理剔除 `latent_*`** |
| DWS | `dws_customer_feature` / `dws_region_industry` | 面向模型与报表的宽表 | 聚合出 `risk_cnt` / `signal_cnt` / `out_degree` |

**分层即防泄漏机制**：`latent_*`（仿真真值）只存在于 ODS，DWD 起被物理删除。任何从 DWD 下游取数的模型都不可能在结构上"看到答案"。这与 ADR-0004（图嵌入不得用转化标签训练）是同一条纪律的两处落地。

字段映射（ODS CSV ↔ 客户字典）：

| CSV 列 | 来源字段 |
| --- | --- |
| `latent_turnover` … `latent_data` | `latent.{turnover…data}`（7 列） |
| `ods_customer_signal.signal_seq` | `signals[]` 数组下标（从 1 起） |
| `ods_customer_risk.severity` | `risk_hits[].severity` |

## 七、HBase 表结构

`infra/hbase/create_tables.sh` 建表，`scripts/load_to_hbase.py` 灌数。

### `sme_customer`（rowkey = `customer_id`）

| 列族 | 列 | 说明 |
| --- | --- | --- |
| `p` | `industry` `employee_scale` `revenue_band` `age_years` `region` `completeness` `graph_degree` `n_upstream` `n_region` | 画像标量 |
| `l` | `turnover` `equip` `supply` `policy` `peer` `pain` `data` | 仿真真值（仅仿真器读） |
| `s` | `json` | `signals[]` 完整 JSON |
| `r` | `json` | `risk_hits[]` 完整 JSON |
| `n` | `json` | `neighbors[]` 完整 JSON |
| `z` | `d00`…`d15` | 16 维画像向量（pipeline 回写） |

### `sme_edge`（rowkey = `<source>_<target>_<relcode>`）

| 列族 | 列 | 说明 |
| --- | --- | --- |
| `e` | `source` `target` `relation` | 关系边；`relcode`：同园区→`peer`、上下游→`supply`、其余→`other` |

> 行键只用 ASCII 分隔符 `_`，规避 URL 中 `#` 被当作 fragment 的坑；扫描结果在适配层统一按 rowkey 排序，保证与本地文件后端**顺序一致、结果确定**。
