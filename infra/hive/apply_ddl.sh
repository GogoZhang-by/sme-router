#!/usr/bin/env bash
# 应用 Hive DDL：ODS -> DWD -> DWS
#
# 前置：
#   1) docker compose -f infra/docker-compose.yml --profile hive up -d
#   2) python -m scripts.export_hive_staging      （生成 infra/staging/*.csv）
#   3) 上传 CSV 到 HDFS：
#        docker exec -i sme-namenode hdfs dfs -mkdir -p /warehouse/sme/ods/ods_customer ...
#        docker cp infra/staging/. sme-namenode:/tmp/staging
#        docker exec sme-namenode hdfs dfs -put -f /tmp/staging/ods_customer.csv /warehouse/sme/ods/ods_customer/
#        （其余三张表同理）
set -euo pipefail

HIVE_URL="${HIVE_URL:-jdbc:hive2://localhost:10000/default}"
DDL_DIR="$(cd "$(dirname "$0")" && pwd)/ddl"

need_beeline() {
  if command -v beeline >/dev/null 2>&1; then
    echo "beeline"
  else
    # 退化到容器内执行
    echo "docker exec -i sme-hiveserver2 beeline -u ${HIVE_URL} --silent=true"
  fi
}

RUN="$(need_beeline)"

for f in 01_ods.sql 02_dwd.sql 03_dws.sql; do
  echo "[hive] 执行 ${f}"
  ${RUN} -f "${DDL_DIR}/${f}"
done

echo "[hive] 校验行数"
${RUN} -e "SELECT 'ods_customer' t, count(1) c FROM sme_ods.ods_customer
UNION ALL SELECT 'dwd_customer', count(1) FROM sme_dwd.dwd_customer
UNION ALL SELECT 'dws_customer_feature', count(1) FROM sme_dws.dws_customer_feature
UNION ALL SELECT 'ods_edge', count(1) FROM sme_ods.ods_edge;"

echo "[done] Hive 分层建模完成"
