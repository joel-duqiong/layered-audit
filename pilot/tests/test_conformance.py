"""跨栈回归的判定逻辑守卫 —— 门槛只抓「整层归零」，不追求精确值。"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "tools"))

import conformance as cf  # noqa: E402


def _counts(**by_type) -> dict:
    bt = {k: v for k, v in by_type.items() if k.isupper() and k in
          ("HTTP_ENTRY", "REPO_OP", "TABLE", "STORE", "PEER", "ENTITY_FIELD")}
    be = {k: v for k, v in by_type.items() if k in ("WRITES", "READS", "CALLS")}
    return {"by_type": bt, "edges_by_type": be, "bindings": by_type.get("bindings", 0)}


MINS = {"HTTP_ENTRY": 10, "REPO_OP": 5, "TABLE": 2, "WRITES": 3, "READS": 3, "bindings": 5}


def test_healthy_counts_pass():
    c = _counts(HTTP_ENTRY=20, REPO_OP=10, TABLE=5, WRITES=8, READS=9, bindings=12)
    assert cf.evaluate("x", c, MINS, []) == []


def test_zero_layer_fails_loudly():
    c = _counts(HTTP_ENTRY=20, REPO_OP=0, TABLE=5, WRITES=0, READS=0, bindings=12)
    fails = cf.evaluate("x", c, MINS, [])
    assert any("REPO_OP" in f for f in fails) and any("WRITES" in f for f in fails)


def test_selfcheck_nonempty_fails_even_if_counts_ok():
    c = _counts(HTTP_ENTRY=20, REPO_OP=10, TABLE=5, WRITES=8, READS=9, bindings=12)
    fails = cf.evaluate("x", c, MINS, ["覆盖自检：有表但无字段节点"])
    assert fails and "覆盖自检" in fails[0]


def test_targets_carry_required_fields():
    for t in cf.TARGETS:
        assert {"name", "path", "extra", "min", "source"} <= set(t), t
        assert t["min"], t
