"""存储适配层：屏蔽「本地文件 / HBase」差异，向编码层提供统一读接口。"""
from __future__ import annotations

from sme_router.storage.base import CustomerStore
from sme_router.storage.factory import get_store
from sme_router.storage.hbase import HBaseStore
from sme_router.storage.local import LocalFileStore

__all__ = ["CustomerStore", "HBaseStore", "LocalFileStore", "get_store"]
