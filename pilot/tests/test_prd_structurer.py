"""PRD 结构izer 守卫：只做确定性拆解，默认不确认。"""
from __future__ import annotations

import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(_TOOLS))

import prd_structurer as ps  # noqa: E402


def test_param_bullet_yields_range_default_and_not_confirmed():
    cands = ps.extract_candidates("- `expiresSeconds`（可选，默认 3600，最小 60）", "prd.md")
    kinds = {c["rule"]["kind"] for c in cands if c["rule"]}
    assert {"default", "min"} <= kinds
    assert all(c["status"] == "待确认" for c in cands)

    md = ps.render_md(cands)
    assert "待确认" in md
    assert "| 一致 |" not in md, "结构izer 不得自动确认任何规则"


def test_enum_and_ears_sentence():
    cands = ps.extract_candidates(
        "- `order_status` 只能是 PENDING、PAID、CANCELLED\n"
        "- 当用户连续 5 分钟未操作时，系统应显示离开提醒。\n", "prd.md")
    enums = [c for c in cands if c["rule"] and c["rule"]["kind"] == "enum"]
    assert enums and enums[0]["rule"]["assert"]["value"] == ["PENDING", "PAID", "CANCELLED"]
    manual = [c for c in cands if not c["rule"]]
    assert manual and manual[0]["ears_hint"].startswith("WHEN")
