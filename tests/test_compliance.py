"""L3 合规闸门：硬词 + 软承诺拦截。"""
from __future__ import annotations

from sme_router.generate.compliance import check_script


def test_banned_phrase_rejected():
    passed, hits = check_script("这个额度百分百能批下来")
    assert not passed
    assert hits


def test_soft_promise_rejected():
    passed, hits = check_script("这类额度可以先批下来备用")
    assert not passed
    assert any("软承诺" in h for h in hits)


def test_clean_script_passes():
    passed, hits = check_script("具体额度与利率以正式审批为准。")
    assert passed
    assert not hits
