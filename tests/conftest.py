"""共享测试夹具：从已提交的占位数据加载客户与边表。"""
from __future__ import annotations

import pytest

from sme_router.encode.pipeline import load_data


@pytest.fixture(scope="session")
def customers() -> list[dict]:
    return load_data()[0]


@pytest.fixture(scope="session")
def edges() -> list[dict]:
    return load_data()[1]
