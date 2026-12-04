"""数据视图守卫 —— 表结构说错了比不说更糟。

三条实测教训：
  1. DTO 常是 record，不是 class
  2. 单字段 DTO 会和任何带该字段的表「重合 1.0」→ 必须设最小重合字段数
  3. 「不碰数据」要看传递闭包，否则所有 Controller 都会被列进来
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
TOOL = _PILOT / "data_view.py"


def _run(tmp: Path, rn: dict, cd: dict, sources: dict[str, str]) -> dict:
    (tmp / "relation_net.json").write_text(json.dumps(rn), encoding="utf-8")
    (tmp / "class_declaration.json").write_text(json.dumps(cd), encoding="utf-8")
    for rel, txt in sources.items():
        p = tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
    out = tmp / "dv.json"
    r = subprocess.run(
        [sys.executable, str(TOOL), "--pilot", str(tmp), "--source-root", str(tmp),
         "--out-json", str(out), "--out-md", str(tmp / "dv.md")],
        capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def _base() -> tuple[dict, dict]:
    rn = {
        "nodes": {"A#go": {"type": "HTTP_ENTRY"}, "S#do": {"type": "SVC_OP"},
                  "R#save": {"type": "REPO_OP"}, "table:t": {"type": "TABLE"}},
        "edges": [{"from": "A#go", "to": "S#do", "type": "CALLS"},
                  {"from": "S#do", "to": "R#save", "type": "CALLS"},
                  {"from": "R#save", "to": "table:t", "type": "WRITES"}],
        "bindings": {"POST /api/t": "A#go"},
    }
    cd = {
        "ddl": {"tables": {"t": {"columns": {
            "id": {"primary_key": True, "not_null": True},
            "name": {"not_null": True}, "price": {"not_null": True}}}}},
        "jpa": {"T": {"table": "t", "columns": [
            {"field": "id"}, {"field": "name"}, {"field": "price"}]}},
    }
    return rn, cd


def test_record_dto_is_parsed_and_mapped(tmp_path):
    rn, cd = _base()
    rep = _run(tmp_path, rn, cd, {
        "dto/CreateTRequest.java": "package d;\npublic record CreateTRequest(\n"
                                   "  @NotBlank String name,\n  @Min(1) Integer price,\n"
                                   "  Long id\n) {}\n",
    })
    assert rep["counts"]["dtos_scanned"] == 1
    mapped = [d["dto"] for t in rep["tables"] for d in t["dtos"]]
    assert mapped == ["CreateTRequest"], rep["dtos_unmapped"]


def test_single_field_dto_is_not_mapped(tmp_path):
    # 单字段 DTO 与任何含该字段的表都「重合 1.0」——必须拒绝
    rn, cd = _base()
    rep = _run(tmp_path, rn, cd, {
        "dto/TinyRequest.java": "package d;\npublic record TinyRequest(String name) {}\n",
    })
    assert rep["counts"]["dtos_mapped"] == 0
    assert rep["dtos_unmapped"] == ["TinyRequest"]


def test_no_data_uses_transitive_closure(tmp_path):
    # Controller 自己不读写，但调用链最终写表 —— 不能算「不碰数据」
    rn, cd = _base()
    rep = _run(tmp_path, rn, cd, {})
    assert rep["exec_units_without_data"] == [], rep["exec_units_without_data"]


def test_unit_that_neither_writes_nor_calls_data_is_listed(tmp_path):
    rn, cd = _base()
    rn["nodes"]["X#orphan"] = {"type": "SVC_OP"}
    rep = _run(tmp_path, rn, cd, {})
    assert rep["exec_units_without_data"] == ["X#orphan"]
