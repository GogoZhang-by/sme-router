#!/usr/bin/env bash
# 创建 sme-router 所需的 HBase 表（幂等）。
#
# 注意：scripts/load_to_hbase.py 会通过 REST 自动建表，本脚本用于
# 手动运维或 CI 中独立建表。
set -euo pipefail

HBASE_REST="${HBASE_REST:-http://127.0.0.1:18080}"

create_if_missing() {
  local table="$1"
  local schema="$2"
  local code
  code=$(curl -s -o /dev/null -w '%{http_code}' "${HBASE_REST}/${table}/schema" || true)
  if [ "$code" = "200" ]; then
    echo "[skip] ${table} 已存在"
    return
  fi
  curl -s -X POST -H 'Content-Type: application/json' -H 'Accept: application/json' \
    -d "${schema}" "${HBASE_REST}/${table}/schema" >/dev/null
  echo "[ok]   创建 ${table}"
}

create_if_missing "sme_customer" '{"Table":{"TableName":"sme_customer","ColumnSchema":[{"name":"p"},{"name":"l"},{"name":"s"},{"name":"r"},{"name":"n"},{"name":"z"}]}}'
create_if_missing "sme_edge" '{"Table":{"TableName":"sme_edge","ColumnSchema":[{"name":"e"}]}}'

echo "[done] HBase 表就绪：${HBASE_REST}"
