-- =============================================================================
-- 03_dws.sql · DWS 汇总层（面向模型与报表的主题宽表）
--
-- 产出两张宽表
--   dws_customer_feature : L1 结构化通道的候选特征来源（一行一客户）
--   dws_region_industry  : 区域×行业画像，供前端透视与同园区对标
-- =============================================================================

-- ---------------------------------------------------------------- 客户特征宽表
DROP TABLE IF EXISTS sme_dws.dws_customer_feature;
CREATE TABLE sme_dws.dws_customer_feature
STORED AS PARQUET
AS
SELECT
    c.customer_id,
    c.industry,
    c.employee_scale,
    c.revenue_band,
    c.age_years,
    c.region,
    c.completeness,
    c.graph_degree,
    c.n_upstream,
    c.n_region,
    coalesce(s.signal_cnt, 0)            AS signal_cnt,
    coalesce(s.positive_signal_cnt, 0)   AS positive_signal_cnt,
    coalesce(r.risk_cnt, 0)              AS risk_cnt,
    coalesce(r.max_severity, 0)          AS max_severity,
    coalesce(e.out_degree, 0)            AS out_degree
FROM sme_dwd.dwd_customer c
LEFT JOIN (
    SELECT customer_id,
           count(1)                                             AS signal_cnt,
           sum(CASE WHEN sentiment = '正面' THEN 1 ELSE 0 END)  AS positive_signal_cnt
    FROM sme_dwd.dwd_customer_signal
    WHERE dt = '2026-12-10'
    GROUP BY customer_id
) s ON c.customer_id = s.customer_id
LEFT JOIN (
    SELECT customer_id,
           count(1)      AS risk_cnt,
           max(severity) AS max_severity
    FROM sme_dwd.dwd_customer_risk
    WHERE dt = '2026-12-10'
    GROUP BY customer_id
) r ON c.customer_id = r.customer_id
LEFT JOIN (
    SELECT source AS customer_id, count(1) AS out_degree
    FROM sme_dwd.dwd_edge
    WHERE dt = '2026-12-10'
    GROUP BY source
) e ON c.customer_id = e.customer_id
WHERE c.dt = '2026-12-10';

-- ---------------------------------------------------------------- 区域×行业画像
DROP TABLE IF EXISTS sme_dws.dws_region_industry;
CREATE TABLE sme_dws.dws_region_industry
STORED AS PARQUET
AS
SELECT
    region,
    industry,
    count(1)                        AS customer_cnt,
    round(avg(employee_scale), 2)   AS avg_employee,
    round(avg(age_years), 2)        AS avg_age,
    round(avg(completeness), 4)     AS avg_completeness,
    round(avg(graph_degree), 2)     AS avg_degree,
    sum(risk_cnt)                   AS total_risk
FROM sme_dws.dws_customer_feature
GROUP BY region, industry;
