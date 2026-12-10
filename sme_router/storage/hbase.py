"""HBase 后端：通过 HBase REST（宿主机默认 18080，避开 financetech-api 的 8080）读写客户与关系数据。

为何选 REST 而非 Thrift
    * REST 是 HTTP + JSON，标准库 ``urllib`` 即可实现，**不引入 happybase/thrift 依赖**，
      与项目「零重依赖、克隆即跑」的基调一致；
    * REST 接口语义清晰（PUT/GET/SCAN），便于在教学与答辩中逐条解释。

表设计
    sme_customer   rowkey = customer_id
        p  画像标量：industry / employee_scale / revenue_band / age_years / region
                    completeness / graph_degree / n_upstream / n_region
        l  仿真真值：turnover / equip / supply / policy / peer / pain / data
        s  经营信号：json（完整数组，保持嵌套结构）
        r  风险命中：json
        n  图邻居：json
        z  画像向量：d00..d15（由 pipeline 回写）

    sme_edge       rowkey = <source>_<target>_<rel_code>
        e  source / target / relation

行键与列名一律做了 URL 转义；扫描结果按 rowkey 排序，保证跨后端结果**确定性一致**。
"""
from __future__ import annotations

import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from sme_router import config as C


def _b64d(s: str) -> bytes:
    return base64.b64decode(s)


class HBaseStore:
    """基于 HBase REST 的客户数据源。"""

    def __init__(self, host: str | None = None, port: int | None = None,
                 timeout: int | None = None) -> None:
        self.host = host or C.HBASE_HOST
        self.port = int(port or C.HBASE_REST_PORT)
        self.timeout = int(timeout or C.HBASE_TIMEOUT)

    # ------------------------------------------------------------------ HTTP
    def _url(self, path: str) -> str:
        return f"http://{self.host}:{self.port}{path}"

    def _request(self, method: str, path: str, body: bytes | None = None,
                 headers: dict[str, str] | None = None) -> tuple[int, bytes]:
        # 对 503 退避重试：HBase REST 先于 Master 就绪，启动窗口内建表/扫描会
        # 瞬时返回 503（Master 未就绪）。重试让首次灌数无需人工等待。
        last: tuple[int, bytes] = (0, b"")
        for attempt in range(6):  # 首次 + 5 次重试
            req = urllib.request.Request(self._url(path), data=body, method=method)
            for k, v in (headers or {}).items():
                req.add_header(k, v)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return resp.status, resp.read()
            except urllib.error.HTTPError as e:  # 404 等业务状态码不抛异常上抛
                last = (e.code, e.read())
                if e.code != 503 or attempt == 5:
                    return last
                time.sleep(2 * (attempt + 1))
        return last

    # ------------------------------------------------------------------ schema
    def ping(self) -> bool:
        try:
            status, _ = self._request("GET", "/version", headers={"Accept": "application/json"})
            return status == 200
        except (urllib.error.URLError, OSError):
            return False

    def ensure_tables(self) -> None:
        """幂等建表：不存在才创建。"""
        self._create_if_missing(C.HBASE_CUSTOMER_TABLE, ["p", "l", "s", "r", "n", "z"])
        self._create_if_missing(C.HBASE_EDGE_TABLE, ["e"])

    def _create_if_missing(self, table: str, families: list[str]) -> None:
        status, _ = self._request("GET", f"/{table}/schema",
                                  headers={"Accept": "application/json"})
        if status == 200:
            return
        # HBase REST 建表要求扁平 JSON：{"name": <table>, "ColumnSchema": [...]}；
        # 外层包 {"Table": {...}} 或字段名用 TableName 会被服务端判为 503。
        schema = {
            "name": table,
            "ColumnSchema": [{"name": f} for f in families],
        }
        body = json.dumps(schema).encode("utf-8")
        status, raw = self._request(
            "POST", f"/{table}/schema", body=body,
            headers={"Content-Type": "application/json", "Accept": "application/json"})
        if status not in (200, 201):
            raise RuntimeError(f"创建 HBase 表 {table} 失败：{status} {raw[:200]!r}")

    # ------------------------------------------------------------------ 读写
    def _put_cells(self, table: str, rowkey: str, cells: dict[str, str]) -> None:
        rk = urllib.parse.quote(rowkey, safe="")
        for col, val in cells.items():
            path = f"/{table}/{rk}/{urllib.parse.quote(col, safe=':')}"
            status, raw = self._request(
                "PUT", path, body=str(val).encode("utf-8"),
                headers={"Content-Type": "application/octet-stream"})
            if status not in (200, 201):
                raise RuntimeError(f"写入 {table}/{rowkey}/{col} 失败：{status} {raw[:200]!r}")

    def _scan(self, table: str) -> list[tuple[str, dict[str, str]]]:
        status, raw = self._request(
            "GET", f"/{table}/*", headers={"Accept": "application/json"})
        if status != 200:
            raise RuntimeError(f"扫描 {table} 失败：{status} {raw[:200]!r}")
        data = json.loads(raw.decode("utf-8") or "{}")
        out: list[tuple[str, dict[str, str]]] = []
        for row in data.get("Row", []) or []:
            rk = _b64d(row["key"]).decode("utf-8")
            cells: dict[str, str] = {}
            for cell in row.get("Cell", []) or []:
                col = _b64d(cell["column"]).decode("utf-8")   # "cf:qualifier"
                cells[col] = _b64d(cell["$"]).decode("utf-8")
            out.append((rk, cells))
        out.sort(key=lambda x: x[0])
        return out

    # ------------------------------------------------------------------ 协议实现
    def load_customers(self) -> list[dict]:
        customers: list[dict] = []
        for rk, cell in self._scan(C.HBASE_CUSTOMER_TABLE):
            rec: dict = {"customer_id": rk}
            rec["industry"] = cell.get("p:industry", "")
            rec["employee_scale"] = int(float(cell.get("p:employee_scale") or 0))
            rec["revenue_band"] = cell.get("p:revenue_band", "")
            rec["age_years"] = int(float(cell.get("p:age_years") or 0))
            rec["region"] = cell.get("p:region", "")
            rec["completeness"] = float(cell.get("p:completeness") or 0.0)
            rec["graph_degree"] = int(float(cell.get("p:graph_degree") or 0))
            rec["n_upstream"] = int(float(cell.get("p:n_upstream") or 0))
            rec["n_region"] = int(float(cell.get("p:n_region") or 0))
            rec["latent"] = {
                k: float(cell.get(f"l:{k}") or 0.0) for k in C.LATENT_KEYS
            }
            rec["signals"] = json.loads(cell["s:json"]) if cell.get("s:json") else []
            rec["risk_hits"] = json.loads(cell["r:json"]) if cell.get("r:json") else []
            rec["neighbors"] = json.loads(cell["n:json"]) if cell.get("n:json") else []
            customers.append(rec)
        return customers

    def load_edges(self) -> list[dict]:
        edges: list[dict] = []
        for _rk, cell in self._scan(C.HBASE_EDGE_TABLE):
            edges.append({
                "source": cell.get("e:source", ""),
                "target": cell.get("e:target", ""),
                "relation": cell.get("e:relation", ""),
            })
        return edges

    def save_profiles(self, z, customer_ids: list[str]) -> None:
        """把 16 维画像向量写回 sme_customer 的 z 列族。"""
        for i, cid in enumerate(customer_ids):
            cells = {f"z:d{j:02d}": f"{float(z[i][j]):.6f}" for j in range(z.shape[1])}
            self._put_cells(C.HBASE_CUSTOMER_TABLE, cid, cells)

    # ------------------------------------------------------------------ 写入入口
    _REL_CODE = {"同园区": "peer", "上下游": "supply"}

    def upsert_customer(self, rec: dict) -> None:
        """把一条客户记录写入 sme_customer（幂等覆盖）。"""
        cid = rec["customer_id"]
        cells = {
            "p:industry": rec.get("industry", ""),
            "p:employee_scale": rec.get("employee_scale", 0),
            "p:revenue_band": rec.get("revenue_band", ""),
            "p:age_years": rec.get("age_years", 0),
            "p:region": rec.get("region", ""),
            "p:completeness": rec.get("completeness", 0.0),
            "p:graph_degree": rec.get("graph_degree", 0),
            "p:n_upstream": rec.get("n_upstream", 0),
            "p:n_region": rec.get("n_region", 0),
            "s:json": json.dumps(rec.get("signals", []), ensure_ascii=False),
            "r:json": json.dumps(rec.get("risk_hits", []), ensure_ascii=False),
            "n:json": json.dumps(rec.get("neighbors", []), ensure_ascii=False),
        }
        for k, v in (rec.get("latent") or {}).items():
            cells[f"l:{k}"] = v
        self._put_cells(C.HBASE_CUSTOMER_TABLE, cid, cells)

    def upsert_edge(self, edge: dict) -> None:
        """把一条关系边写入 sme_edge。行键 source_target_relcode。"""
        src, dst = edge["source"], edge["target"]
        rel = edge.get("relation", "")
        code = self._REL_CODE.get(rel, "other")
        rowkey = f"{src}_{dst}_{code}"
        self._put_cells(C.HBASE_EDGE_TABLE, rowkey, {
            "e:source": src, "e:target": dst, "e:relation": rel,
        })
