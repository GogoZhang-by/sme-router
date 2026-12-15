-- =============================================================================
-- 01_ods.sql · ODS 原始层（贴源，不做业务加工）
--
-- 设计原则
--   1) EXTERNAL TABLE 指向 HDFS 目录，数据由 scripts/export_hive_staging.py 导出
--      为 CSV 后 hdfs dfs -put 上传，删除表不会删数据。
--   2) 保持与源 JSON/CSV 一一对应，字段名用 snake_case，不做重命名。
--   3) ods_customer 内含 latent_* 七列 —— 这是仿真器的"隐性偏好真值"，
--      仅供离线评估与奖励模拟使用，**严禁作为模型特征进入 L1 编码**。
--      这条约束与 ADR-0004（图嵌入不得用转化标签训练）同源，防止标签泄漏。
-- =============================================================================

CREATE DATABASE IF NOT EXISTS sme_ods   COMMENT 'ODS 原始层：贴源表';
CREATE DATABASE IF NOT EXISTS sme_dwd   COMMENT 'DWD 明细层：清洗后事实';
CREATE DATABASE IF NOT EXISTS sme_dws   COMMENT 'DWS 汇总层：主题宽表';

-- ---------------------------------------------------------------- 客户主表
DROP TABLE IF EXISTS sme_ods.ods_customer;
CREATE EXTERNAL TABLE sme_ods.ods_customer (
    customer_id      STRING  COMMENT '客户代号 K-01..K-200',
    industry         STRING  COMMENT '行业',
    employee_scale   INT     COMMENT '员工人数',
    revenue_band     STRING  COMMENT '营收区间',
    age_years        INT     COMMENT '经营年限',
    region           STRING  COMMENT '所在区域',
    completeness     DOUBLE  COMMENT '画像完整度 0~1',
    graph_degree     INT     COMMENT '图度数',
    n_upstream       INT     COMMENT '上下游邻居数',
    n_region         INT     COMMENT '同园区邻居数',
    latent_turnover  DOUBLE  COMMENT '仿真真值·经营周转偏好（禁止入模）',
    latent_equip     DOUBLE  COMMENT '仿真真值·设备升级偏好（禁止入模）',
    latent_supply    DOUBLE  COMMENT '仿真真值·供应链偏好（禁止入模）',
    latent_policy    DOUBLE  COMMENT '仿真真值·政策红利偏好（禁止入模）',
    latent_peer      DOUBLE  COMMENT '仿真真值·同业对标偏好（禁止入模）',
    latent_pain      DOUBLE  COMMENT '仿真真值·场景痛点偏好（禁止入模）',
    latent_data      DOUBLE  COMMENT '仿真真值·数据背书偏好（禁止入模）'
) COMMENT '客户主表（贴源）'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/sme/ods/ods_customer'
TBLPROPERTIES ('skip.header.line.count' = '1');

-- ---------------------------------------------------------------- 经营信号（1:N）
DROP TABLE IF EXISTS sme_ods.ods_customer_signal;
CREATE EXTERNAL TABLE sme_ods.ods_customer_signal (
    customer_id   STRING,
    signal_seq    INT     COMMENT '信号在客户内的序号',
    signal_type   STRING  COMMENT '信号描述文本',
    sentiment     STRING  COMMENT '正/中/负面',
    source        STRING  COMMENT '信息来源'
) COMMENT '客户公开经营信号（贴源）'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/sme/ods/ods_customer_signal'
TBLPROPERTIES ('skip.header.line.count' = '1');

-- ---------------------------------------------------------------- 风险命中（1:N）
DROP TABLE IF EXISTS sme_ods.ods_customer_risk;
CREATE EXTERNAL TABLE sme_ods.ods_customer_risk (
    customer_id   STRING,
    risk_item     STRING  COMMENT '负面清单项',
    severity      INT     COMMENT '风险严重度'
) COMMENT '客户风险命中（贴源）'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/sme/ods/ods_customer_risk'
TBLPROPERTIES ('skip.header.line.count' = '1');

-- ---------------------------------------------------------------- 企业关系边
DROP TABLE IF EXISTS sme_ods.ods_edge;
CREATE EXTERNAL TABLE sme_ods.ods_edge (
    source    STRING  COMMENT '起点客户代号',
    target    STRING  COMMENT '终点客户代号',
    relation  STRING  COMMENT '关系类型：同园区 / 上下游'
) COMMENT '企业关系边（贴源）'
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
STORED AS TEXTFILE
LOCATION '/warehouse/sme/ods/ods_edge'
TBLPROPERTIES ('skip.header.line.count' = '1');
