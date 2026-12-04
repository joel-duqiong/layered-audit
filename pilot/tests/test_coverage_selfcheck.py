"""覆盖自检守卫 —— 静默归零是「换项目就废」的真正表现。

实测：换到 MyBatis 项目后各层归零，报告照常输出、退出码照常 2，
看不出「用不了」。自检把这种情况变成显式缺口。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

import audit_entry as ae  # noqa: E402

SRC = {"java_roots": [Path("/x/src/main/java")]}


def _check(d: dict, by_type: dict, edges: dict | None = None, bindings: int = 0,
           families: dict | None = None) -> list[str]:
    counts = {"by_type": by_type, "edges_by_type": edges or {}, "bindings": bindings}
    return ae.coverage_selfcheck(d, counts, families)


def test_source_but_no_entry_or_service():
    out = _check(SRC, {"HTTP_ENTRY": 0, "SVC_OP": 0})
    assert any("分层口径" in x for x in out)


def test_ddl_input_but_no_tables():
    out = _check({"java_roots": [], "migrations": [Path("/x/schema.sql")]}, {"TABLE": 0})
    assert any("建表语句格式" in x for x in out)


def test_source_but_no_data_layer():
    out = _check(SRC, {"HTTP_ENTRY": 3, "SVC_OP": 5, "REPO_OP": 0, "TABLE": 1},
                 {"WRITES": 0}, families={"spring_data": 1})
    assert any("数据访问约定" in x for x in out)


def test_pure_rpc_repo_without_db_is_not_warned():
    """Dubbo quickstart 实测：没有数据库的纯 RPC 工程，不该被警告「数据层未识别」。"""
    out = _check(SRC, {"HTTP_ENTRY": 0, "SVC_OP": 2, "REPO_OP": 0, "TABLE": 0},
                 {"WRITES": 0}, families={})
    assert not any("数据访问约定" in x for x in out), out


def test_tables_without_field_nodes():
    out = _check(SRC, {"HTTP_ENTRY": 1, "SVC_OP": 1, "REPO_OP": 1, "TABLE": 3,
                       "ENTITY_FIELD": 0}, {"WRITES": 1})
    assert any("字段级判据" in x for x in out)


def test_entries_without_bindings():
    out = _check(SRC, {"HTTP_ENTRY": 10, "SVC_OP": 5, "REPO_OP": 2, "TABLE": 1,
                       "ENTITY_FIELD": 4}, {"WRITES": 1}, bindings=0)
    assert any("零绑定" in x for x in out)


def test_healthy_run_has_no_warnings():
    out = _check(SRC, {"HTTP_ENTRY": 10, "SVC_OP": 5, "REPO_OP": 2, "TABLE": 3,
                       "ENTITY_FIELD": 12}, {"WRITES": 4}, bindings=8)
    assert out == []
