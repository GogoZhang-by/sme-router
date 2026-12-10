"""把本地占位数据灌入 HBase。

前置：HBase REST 已就绪（``docker compose --profile hbase up -d``）。

用法
----
    python -m scripts.load_to_hbase
    python -m scripts.load_to_hbase --reset     # 先清空再灌（需 HBase REST 支持）
"""
from __future__ import annotations

import argparse
import sys

from sme_router import config as C
from sme_router.storage import HBaseStore, LocalFileStore


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=C.HBASE_HOST)
    ap.add_argument("--port", type=int, default=C.HBASE_REST_PORT)
    ap.add_argument("--timeout", type=int, default=C.HBASE_TIMEOUT)
    args = ap.parse_args()

    store = HBaseStore(host=args.host, port=args.port, timeout=args.timeout)
    if not store.ping():
        print(f"[error] 无法连接 HBase REST http://{args.host}:{args.port}/version")
        print("        请先执行：docker compose -f infra/docker-compose.yml --profile hbase up -d")
        return 1

    print(f"[hbase] 连接成功 http://{args.host}:{args.port}")
    store.ensure_tables()
    print(f"[hbase] 表就绪：{C.HBASE_CUSTOMER_TABLE} / {C.HBASE_EDGE_TABLE}")

    local = LocalFileStore()
    customers = local.load_customers()
    edges = local.load_edges()

    for c in customers:
        store.upsert_customer(c)
    print(f"[hbase] 写入客户 {len(customers)} 条")

    for e in edges:
        store.upsert_edge(e)
    print(f"[hbase] 写入关系边 {len(edges)} 条")

    # 回读校验
    back_c = store.load_customers()
    back_e = store.load_edges()
    print(f"[verify] 回读客户 {len(back_c)} 条 / 关系边 {len(back_e)} 条")
    if len(back_c) != len(customers) or len(back_e) != len(edges):
        print("[error] 回读数量与写入不一致")
        return 2

    print("[done] 灌入完成。切换后端：set SME_STORAGE_BACKEND=hbase")
    return 0


if __name__ == "__main__":
    sys.exit(main())
