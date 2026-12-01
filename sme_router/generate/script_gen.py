"""L3-话术生成。

当前实现：**模板版**（确定性、可复现、无外部依赖）。
真实版替换方向：把 templates 换成大模型调用，但必须保留下面三重约束：
  1) 输入只含脱敏后的画像字段，不得把风险明细写进话术正文；
  2) 生成后强制过 compliance.check_script，不通过则重写（最多 3 次）；
  3) 只允许输出"方向性表述"，禁止出现具体额度与利率数字。

敏感字段规避规则（与前端「风险字段卡」对应）
- 行业负面信号：不直接说行业不好，改为"行业处于调整期，头部更集中"
- 团队规模小于 10 人：不点人数，改为"团队精简、决策链条短"
- 成立年限小于 3 年：不强调"刚起步"，改为"经营延续性好"
- 纳税历史等级：只提"信用持续改善"，不提历史等级
"""
from __future__ import annotations

from sme_router import config as C
from sme_router.generate.compliance import check_script

TEMPLATES = {
    "政策红利型": (
        "您好，{region}近期对{industry}小微有专项支持。"
        "贵司经营{age}年，{scale_phrase}，这类支持可以对照看看是否适配。"
        "具体额度与利率以正式审批为准，我先把政策要点整理给您。"
    ),
    "同业对标型": (
        "您好，{region}这一片做{industry}的有几家体量相近，"
        "最近都在关注资金周转的安排。"
        "贵司的情况我做了个横向比对，可以先看看参照位置。"
        "具体以正式审批为准。"
    ),
    "场景痛点型": (
        "您好，{industry}这行普遍存在账期和备货占款的压力，"
        "资金按经营节奏安排会更稳一些。"
        "贵司{scale_phrase}，可以先把缺口算清楚，再决定用多少。"
        "具体额度与利率以正式审批为准。"
    ),
    "数据背书型": (
        "您好，从公开经营信息看，贵司{age}年的经营轨迹比较连续，"
        "{signal_phrase}，这些都是可以佐证的材料。"
        "我把可用的材料清单整理给您，具体以正式审批为准。"
    ),
}


def _scale_phrase(emp: int) -> str:
    if emp < 10:
        return "团队精简、决策链条短"
    if emp < 30:
        return "团队稳定"
    return "团队规模与产能匹配"


def _signal_phrase(customer: dict) -> str:
    pos = [s["type"] for s in customer.get("signals", []) if s["sentiment"] == "正面"]
    if not pos:
        return "经营情况我这边还在补充了解"
    return f"包括{'、'.join(pos[:2])}等"


def generate_script(customer: dict, arm_id: str, max_chars: int = 140,
                    max_retry: int = 3) -> dict:
    """按选定臂生成话术，并强制过合规。返回 {text, passed, hits, retries}。"""
    arm = C.ARM_MAP[arm_id]
    tpl = TEMPLATES[arm["style"]]
    text = tpl.format(
        region=customer.get("region", "本区域"),
        industry=customer.get("industry", "本行业"),
        age=customer.get("age_years", 3),
        scale_phrase=_scale_phrase(customer.get("employee_scale", 10)),
        signal_phrase=_signal_phrase(customer),
    )

    passed, hits = check_script(text)
    retries = 0
    while not passed and retries < max_retry:
        # 保守降级：去掉所有数字与绝对化表述后重试
        text = ("您好，贵司的经营情况我们做了一些了解，"
                "相关支持方向可以对照看看是否适配。"
                "具体额度与利率以正式审批为准，我先把要点整理给您。")
        passed, hits = check_script(text)
        retries += 1

    if len(text) > max_chars:
        text = text[:max_chars - 1] + "。"

    return {"arm_id": arm_id, "arm_label": C.ARM_LABEL[arm_id],
            "text": text, "passed": passed, "hits": hits, "retries": retries}


if __name__ == "__main__":
    import json
    customers = json.loads((C.PROCESSED_DIR / "customers.json").read_text(encoding="utf-8"))
    demo = customers[0]
    for arm_id in C.ARM_IDS[:4]:
        r = generate_script(demo, arm_id)
        print(f"[{r['arm_label']}] passed={r['passed']} len={len(r['text'])}")
        print(f"  {r['text']}")
