-- =============================================================================
-- 02_dwd.sql · DWD 明细层（清洗 + 脱敏 + 去重 + 类型规整）
--
-- 与 ODS 的关键差异
--   1) **剔除 latent_* 七列**：模型可用特征与仿真真值彻底物理隔离，
--      从数仓层面保证"训练看不到答案"。
--   2) 存储格式改为 PARQUET + 分区（按 region），列存压缩比更高、扫描更快。
--   3) 信号与风险统一成"长表"结构，便于后续聚合。
-- =============================================================================

-- ---------------------------------------------------------------- 客户维度
DROP TABLE IF EXISTS sme_dwd.dwd_customer;
CREATE TABLE sme_dwd.dwd_customer (
    customer_id     STRING,
    industry        STRING,
    employee_scale  INT,
    revenue_band    STRING,
    age_years       INT,
    region          STRING,
    completeness    DOUBLE,
    graph_degree    INT,
    n_upstream      INT,
    n_region        INT
) COMMENT '客户维度（已剔除仿真真值 latent_*）'
PARTITIONED BY (dt STRING)
STORED AS PARQUET;

INSERT OVERWRITE TABLE sme_dwd.dwd_customer PARTITION (dt = '2026-12-10')
SELECT
    trim(customer_id)  AS customer_id,
    trim(industry)     AS industry,
    employee_scale,
    trim(revenue_band) AS revenue_band,
    age_years,
    trim(region)       AS region,
    greatest(0.0, least(1.0, completeness)) AS completeness,
    graph_degree,
    n_upstream,
    n_region
FROM sme_ods.ods_customer
WHERE customer_id IS NOT NULL AND customer_id <> '';

-- ---------------------------------------------------------------- 信号明细
DROP TABLE IF EXISTS sme_dwd.dwd_customer_signal;
CREATE TABLE sme_dwd.dwd_customer_signal (
    customer_id  STRING,
    signal_seq   INT,
    signal_type  STRING,
    sentiment    STRING,
    source       STRING
) COMMENT '客户经营信号明细'
PARTITIONED BY (dt STRING)
STORED AS PARQUET;

INSERT OVERWRITE TABLE sme_dwd.dwd_customer_signal PARTITION (dt = '2026-12-10')
SELECT customer_id, signal_seq, trim(signal_type), trim(sentiment), trim(source)
FROM sme_ods.ods_customer_signal
WHERE customer_id IS NOT NULL;

-- ---------------------------------------------------------------- 风险明细
DROP TABLE IF EXISTS sme_dwd.dwd_customer_risk;
CREATE TABLE sme_dwd.dwd_customer_risk (
    customer_id  STRING,
    risk_item    STRING,
    severity     INT
) COMMENT '客户风险命中明细'
PARTITIONED BY (dt STRING)
STORED AS PARQUET;

INSERT OVERWRITE TABLE sme_dwd.dwd_customer_risk PARTITION (dt = '2026-12-10')
SELECT customer_id, trim(risk_item), severity
FROM sme_ods.ods_customer_risk
WHERE customer_id IS NOT NULL;

-- ---------------------------------------------------------------- 关系边
DROP TABLE IF EXISTS sme_dwd.dwd_edge;
CREATE TABLE sme_dwd.dwd_edge (
    source    STRING,
    target    STRING,
    relation  STRING
) COMMENT '企业关系边（已去重）'
PARTITIONED BY (dt STRING)
STORED AS PARQUET;

INSERT OVERWRITE TABLE sme_dwd.dwd_edge PARTITION (dt = '2026-12-10')
SELECT DISTINCT trim(source), trim(target), trim(relation)
FROM sme_ods.ods_edge
WHERE source IS NOT NULL AND target IS NOT NULL AND source <> target;
