"""本地文件后端：JSON 客户表 + CSV 边表。

这是项目的默认后端，保证「克隆即跑」，不依赖任何外部服务。
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from sme_router import config as C


@dataclass
class LocalFileStore:
    """从 ``data/`` 目录读取占位数据。"""

    processed_path: Path | None = None
    edges_path: Path | None = None

    def _customers_file(self) -> Path:
        return Path(self.processed_path) if self.processed_path else C.PROCESSED_DIR / "customers.json"

    def _edges_file(self) -> Path:
        return Path(self.edges_path) if self.edges_path else C.GRAPH_DIR / "edges.csv"

    def load_customers(self) -> list[dict]:
        with open(self._customers_file(), encoding="utf-8") as f:
            return json.load(f)

    def load_edges(self) -> list[dict]:
        rows: list[dict] = []
        with open(self._edges_file(), encoding="utf-8") as f:
            for row in csv.DictReader(f):
                rows.append(row)
        return rows

    def save_profiles(self, z, customer_ids: list[str]) -> None:
        """本地后端把画像向量落到 experiments/，便于人工核对。"""
        out = C.EXPERIMENTS_DIR / "profiles_local.json"
        C.EXPERIMENTS_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            cid: [round(float(v), 6) for v in z[i]]
            for i, cid in enumerate(customer_ids)
        }
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
