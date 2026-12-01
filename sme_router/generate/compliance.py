"""L3-合规过滤：话术生成后的强制闸门。

规则分两层
----------
1) 硬词表（config.BANNED_PHRASES）：直接命中即拒。
2) 软承诺模式（正则）：如"先批下来""额度能做""利率大概 X%""包您过"。
   软承诺在真实营销场景中风险最高——听着像承诺，又不算硬承诺，
   监管口径上仍属误导性表述。第一版实现只拦了硬词，漏了软承诺，
   导致话术正文出现"这类额度可以先批下来备用"却挂着"不构成授信承诺"的免责条。

本模块不依赖任何模型，纯规则，可离线跑，便于审计。
"""
from __future__ import annotations

import re

from sme_router import config as C

SOFT_PATTERNS = [
    (r"先批(下来|好|出来)", "软承诺：暗示审批结果已确定"),
    (r"额度(能|可以)?做(到)?", "软承诺：暗示额度可保证"),
    (r"包(您|你)?(过|通过)", "软承诺：通过率承诺"),
    (r"利率(大概|大约|基本)(是)?\s*\d", "具体利率披露：易被理解为报价"),
    (r"(百分百|100%)\s*(能|可)?(批|过)", "绝对化表述"),
    (r"不用(审核|审批|看征信)", "误导：暗示免审核"),
]
ABSOLUTE_WORDS = ("稳过", "必然通过", "保证", "绝对")


def check_script(text: str) -> tuple[bool, list[str]]:
    """返回 (是否通过, 命中的违规说明列表)。"""
    hits: list[str] = []
    for p in C.BANNED_PHRASES:
        if p in text:
            hits.append(f"硬词：{p}")
    for pat, why in SOFT_PATTERNS:
        for m in re.finditer(pat, text):
            hits.append(f"{why}（命中「{m.group(0)}」）")
    for w in ABSOLUTE_WORDS:
        if w in text:
            hits.append(f"绝对化用语：{w}")
    return len(hits) == 0, hits


def suggest_fix(hits: list[str]) -> str:
    """给出替换建议（演示版：固定话术；真实版可接合规模板库）。"""
    if not hits:
        return "无需修改"
    return ("删除或改写命中片段：把确定性表述改为'以正式审批为准'，"
            "把具体数字改为'具体额度与利率以审批结果为准'。")
