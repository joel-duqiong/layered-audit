"""落实报告守卫：枚举无参常量、switch 花括号隔离、泛词不串场。"""
from __future__ import annotations

import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(_TOOLS))

import enforcement_report as er  # noqa: E402


def test_enum_noarg_last_constant_is_parsed(tmp_path):
    (tmp_path / "AccountType.java").write_text(
        "public enum AccountType {\n  USER,\n  MERCHANT,\n  ADMIN\n}\n", encoding="utf-8")
    enums = er.parse_enums(tmp_path)
    assert enums["AccountType"]["values"] == {"user", "merchant", "admin"}


def test_switch_cases_are_scoped_to_their_own_block(tmp_path):
    src = tmp_path / "S.java"
    src.write_text(
        "class S {\n"
        "  String a(String v) { return switch (v) {\n"
        "    case \"normal\", \"disabled\" -> v;\n"
        "    default -> v;\n  }; }\n"
        "  String b(String v) { return switch (v) {\n"
        "    case \"open\", \"closed\" -> v;\n"
        "    default -> v;\n  }; }\n"
        "}\n", encoding="utf-8")
    sw = er.parse_switches(tmp_path)
    assert len(sw) == 2
    assert sw[0]["values"] == {"normal", "disabled"}
    assert sw[1]["values"] == {"open", "closed"}, "窗口法会把下一个 switch 的 case 串进来"


def test_specific_token_prevents_generic_status_match():
    switches = [{"file": "x", "line": 1, "values": {"requested", "succeeded"},
                 "context": "private string jobexecutionstatus(orderid)".lower()}]
    assert er.switch_evidence({"pending", "finished"}, "fulfillment_status", switches) is None
