"""配置与臂定义的完整性校验。"""
from __future__ import annotations

from sme_router import config as C


def test_arm_table_has_12_arms():
    assert len(C.ARM_IDS) == 12
    assert len(C.ARM_TABLE) == 12
    assert len(C.PRODUCTS) * len(C.STYLES) == 12


def test_arm_mapping_consistent():
    assert C.ARM_MAP["A01"]["product"] == "经营周转贷"
    assert C.ARM_MAP["A01"]["style"] == "政策红利型"
    assert C.ARM_MAP["A12"]["style"] == "数据背书型"


def test_profile_dim_is_16():
    assert C.PROFILE_DIM == 16
