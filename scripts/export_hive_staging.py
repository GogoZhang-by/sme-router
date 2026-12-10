"""把 data/ 下的嵌套 JSON/CSV 展平为 Hive ODS 可直接装载的 CSV。

产出（默认写到 infra/staging/）
    ods_customer.csv         1 行 1 客户（含 latent_* 仿真真值列）
    ods_customer_signal.csv  1 行 1 条经营信号
    ods_customer_risk.csv    1 行 1 条风险命中
    ods_edge.csv             1 行 1 条关系边

用法
----
    python -m scripts.export_hive_staging
    # 随后上传到 HDFS：
    #   hdfs dfs -put infra/staging/ods_customer* /warehouse/sme/ods/ ...
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from sme_router import config as C
from sme_router.storage import LocalFileStore

STAGING = C.ROOT / "infra" / "staging"

CUSTOMER_COLS = [
    "customer_id", "industry", "employee_scale", "revenue_band", "age_years",
    "region", "completeness", "graph_degree", "n_upstream", "n_region",
    "latent_turnover", "latent_equip", "latent_supply", "latent_policy",
    "latent_peer", "latent_pain", "latent_data",
]


def _write(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"[staging] {path.name:28s} rows={len(rows)}")


def main() -> None:
    store = LocalFileStore()
    customers = store.load_customers()
    edges = store.load_edges()

    cust_rows = []
    sig_rows = []
    risk_rows = []
    for c in customers:
        latent = c.get("latent", {})
        cust_rows.append([
            c["customer_id"], c.get("industry", ""), c.get("employee_scale", 0),
            c.get("revenue_band", ""), c.get("age_years", 0), c.get("region", ""),
            c.get("completeness", 0.0), c.get("graph_degree", 0),
            c.get("n_upstream", 0), c.get("n_region", 0),
            *[latent.get(k, 0.0) for k in C.LATENT_KEYS],
        ])
        for i, s in enumerate(c.get("signals", []), start=1):
            sig_rows.append([c["customer_id"], i, s.get("type", ""),
                             s.get("sentiment", ""), s.get("source", "")])
        for r in c.get("risk_hits", []):
            risk_rows.append([c["customer_id"], r.get("item", ""), r.get("severity", 1)])

    edge_rows = [[e["source"], e["target"], e.get("relation", "")] for e in edges]

    _write(STAGING / "ods_customer.csv", CUSTOMER_COLS, cust_rows)
    _write(STAGING / "ods_customer_signal.csv",
           ["customer_id", "signal_seq", "signal_type", "sentiment", "source"], sig_rows)
    _write(STAGING / "ods_customer_risk.csv",
           ["customer_id", "risk_item", "severity"], risk_rows)
    _write(STAGING / "ods_edge.csv", ["source", "target", "relation"], edge_rows)

    manifest = STAGING / "manifest.json"
    manifest.write_text(json.dumps({
        "customers": len(cust_rows), "signals": len(sig_rows),
        "risks": len(risk_rows), "edges": len(edge_rows),
        "note": "latent_* 为仿真真值，仅 ODS 保留；DWD 起即剔除",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[staging] {manifest.name:28s} 写入完成")


if __name__ == "__main__":
    main()
