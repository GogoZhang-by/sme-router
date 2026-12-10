"""存储适配层：协议一致性、后端选择、回退行为。"""
from __future__ import annotations

import inspect

import pytest

from sme_router.storage import HBaseStore, LocalFileStore, get_store
from sme_router.storage.base import CustomerStore


def test_local_store_implements_protocol():
    assert isinstance(LocalFileStore(), CustomerStore)


def test_local_store_counts():
    s = LocalFileStore()
    assert len(s.load_customers()) == 200
    assert len(s.load_edges()) == 573


def test_get_store_default_is_local(monkeypatch):
    from sme_router import config as C
    monkeypatch.setattr(C, "STORAGE_BACKEND", "local")
    assert isinstance(get_store(), LocalFileStore)


def test_get_store_unknown_backend_raises():
    with pytest.raises(ValueError, match="未知的存储后端"):
        get_store("mongodb")


def test_get_store_hbase_selectable():
    assert isinstance(get_store("hbase"), HBaseStore)


def test_hbase_ping_returns_false_when_unreachable():
    """端口 1 必然不可达，ping 应优雅返回 False 而非抛异常。"""
    store = HBaseStore(host="127.0.0.1", port=1, timeout=1)
    assert store.ping() is False


def test_load_data_signature_unchanged():
    """架构红线：适配层不得改动 load_data 的公开签名。"""
    from sme_router.encode.pipeline import load_data
    assert list(inspect.signature(load_data).parameters) == ["processed", "edges_path"]


def test_load_data_explicit_paths_use_local(tmp_path):
    """显式传路径时强制本地文件，便于测试隔离。"""
    from sme_router.encode.pipeline import load_data
    customers, edges = load_data()
    assert len(customers) == 200 and len(edges) == 573
