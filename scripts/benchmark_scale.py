"""P2 压测：验证图通道稀疏化后，画像编码在 10k/100k 节点下的耗时与内存。

用法：
    python -m scripts.benchmark_scale --n 10000
    python -m scripts.benchmark_scale --n 100000

数据缺失时自动用 make_placeholder_data.build_scaled 生成到 data/scaled/{n}/。
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from sme_router import config as C
from sme_router.encode.pipeline import build_profile, load_data
from scripts.make_placeholder_data import build_scaled

try:
    import psutil
    _PROC = psutil.Process()

    def _rss_mb() -> float:
        return _PROC.memory_info().rss / 1e6
except ImportError:
    def _rss_mb() -> float:
        return float("nan")


def _scaled_paths(n: int) -> tuple[Path, Path]:
    root = C.DATA_DIR / "scaled" / str(n)
    return root / "processed" / "customers.json", root / "graph" / "edges.csv"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=100000, help="节点数（如 10000 / 100000）")
    args = ap.parse_args()

    processed, edges_path = _scaled_paths(args.n)
    if not processed.exists():
        print(f"数据缺失，生成 data/scaled/{args.n}/ ...")
        build_scaled(args.n)

    t0 = time.time()
    customers, edges = load_data(processed=str(processed), edges_path=str(edges_path))
    t_load = time.time() - t0

    t0 = time.time()
    _z, meta = build_profile(customers, edges)
    t_encode = time.time() - t0

    print(f"n={len(customers)} edges={len(edges)}")
    print(f"  load           {t_load:6.1f}s")
    print(f"  build_profile  {t_encode:6.1f}s  "
          f"(raw_dim={meta['raw_dim']} -> z_dim={meta['dim']})")
    print(f"  graph loss     {meta['graph'].get('final_loss', 0):.4f}")
    print(f"  rss            {_rss_mb():.0f} MB")


if __name__ == "__main__":
    main()
