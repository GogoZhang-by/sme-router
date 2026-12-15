"""数据源工厂：按配置或环境变量选择后端。"""
from __future__ import annotations

from sme_router import config as C
from sme_router.storage.base import CustomerStore
from sme_router.storage.hbase import HBaseStore
from sme_router.storage.local import LocalFileStore

_SUPPORTED = ("local", "hbase")


def get_store(backend: str | None = None) -> CustomerStore:
    """返回当前生效的数据源。

    优先级：显式参数 > 环境变量 SME_STORAGE_BACKEND > config.STORAGE_BACKEND。
    """
    name = (backend or C.STORAGE_BACKEND).lower()
    if name == "local":
        return LocalFileStore()
    if name == "hbase":
        return HBaseStore()
    raise ValueError(f"未知的存储后端 {name!r}，可选：{', '.join(_SUPPORTED)}")
