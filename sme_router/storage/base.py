"""数据源抽象层。

L1 编码层只依赖 :class:`CustomerStore` 协议，不关心数据来自本地文件还是 HBase。
新增后端（如 Hive/JDBC、对象存储）只需实现该协议并在 :mod:`sme_router.storage.factory`
注册，即可在不改动 ``encode/`` 任何代码的前提下切换存储。

设计约束（见 docs/adr/0005-storage-adapter.md）
    * ``load_data()`` 的公开签名保持不变；
    * 适配层只做「读/写」，不做任何特征加工；
    * latent_* 仿真真值只随客户字典透传，编码层禁用。
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class CustomerStore(Protocol):
    """一个客户数据源必须实现的最小接口。"""

    def load_customers(self) -> list[dict]:
        """返回客户列表，元素结构与 data/processed/customers.json 保持一致。"""
        ...

    def load_edges(self) -> list[dict]:
        """返回边列表，元素含 source / target / relation 三个键。"""
        ...

    def save_profiles(self, z, customer_ids: list[str]) -> None:
        """可选：把 16 维画像向量回写到存储。默认实现可为空。"""
        ...
