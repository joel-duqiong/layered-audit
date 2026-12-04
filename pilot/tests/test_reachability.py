"""可达性守卫 —— 这一层最危险的错误是「把能跑的代码判成可删」。

四个必须守住的点：
  1. 入口的调用方要顺着传播（方向反了会得到「只有入口可达」）
  2. 零调用点才算候选
  3. lambda / 方法引用看不见 → 不能算死代码，而且要向上传染
  4. 框架钩子（Runner）本身就是入口
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
TOOL = _PILOT / "reachability.py"


def _node(nid, typ):
    return {"id": nid, "type": typ}


def _run(tmp: Path, nodes: list[dict], edges: list[dict], fns: list[dict],
         sources: dict[str, str] | None = None) -> dict:
    (tmp / "relation_net.json").write_text(
        json.dumps({"nodes": {n["id"]: n for n in nodes}, "edges": edges}), encoding="utf-8")
    (tmp / "fn_declaration.json").write_text(
        json.dumps({"functions": fns}), encoding="utf-8")
    for rel, txt in (sources or {}).items():
        p = tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
    out = tmp / "reach.json"
    r = subprocess.run(
        [sys.executable, str(TOOL), "--pilot", str(tmp), "--source-root", str(tmp),
         "--out-json", str(out), "--out-md", str(tmp / "reach.md")],
        capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def test_reachability_propagates_downstream_from_entry(tmp_path):
    rep = _run(
        tmp_path,
        [_node("A#go", "HTTP_ENTRY"), _node("B#do", "SVC_OP"), _node("C#save", "REPO_OP")],
        [{"from": "A#go", "to": "B#do", "type": "CALLS"},
         {"from": "B#do", "to": "C#save", "type": "CALLS"},
         {"from": "C#save", "to": "table:t", "type": "WRITES"}],
        [{"class": "A", "method": "go", "annotations": []}],
    )
    assert rep["counts"]["reachable"] == 3, "顺着调用传不下去 = 方向写反了"
    assert rep["counts"]["candidates"] == 0


def test_zero_caller_is_candidate(tmp_path):
    rep = _run(
        tmp_path,
        [_node("A#go", "HTTP_ENTRY"), _node("X#orphan", "SVC_OP")],
        [],
        [{"class": "A", "method": "go", "annotations": []}],
    )
    assert rep["counts"]["candidates"] == 1
    assert rep["candidates"][0]["status"] == "no_caller"


def test_lambda_caller_makes_it_blind_not_dead(tmp_path):
    # 现实里 lambda 节点没有入边（invokedynamic 不入图），
    # 只被它调用的方法会「看起来不可达」—— 必须归因为盲区，不能算删除候选
    rep = _run(
        tmp_path,
        [_node("A#go", "HTTP_ENTRY"),
         _node("S#lambda$go$0", "SVC_OP"),
         _node("R#findMax", "REPO_OP")],
        [{"from": "S#lambda$go$0", "to": "R#findMax", "type": "CALLS"}],
        [{"class": "A", "method": "go", "annotations": []}],
    )
    assert rep["counts"]["candidates"] == 0, rep["candidates"]
    assert {x["unit"] for x in rep["graph_blind_spot"]} >= {"R#findMax", "S#lambda$go$0"}


def test_method_reference_is_blind_not_dead(tmp_path):
    rep = _run(
        tmp_path,
        [_node("A#go", "HTTP_ENTRY"), _node("S#snapshot", "SVC_OP")],
        [{"from": "A#go", "to": "B#other", "type": "CALLS"}],
        [{"class": "A", "method": "go", "annotations": []}],
        {"src/S.java": "class S { void x(){ list.stream().map(this::snapshot); } }\n"},
    )
    assert rep["counts"]["candidates"] == 0, rep["candidates"]
    assert any("方法引用" in x["reason"] for x in rep["graph_blind_spot"])


def test_application_runner_counts_as_entry(tmp_path):
    rep = _run(
        tmp_path,
        [_node("com.o.Seed#run", "SVC_OP")],
        [],
        [],
        {"src/Seed.java": "package com.o;\npublic class Seed implements ApplicationRunner {\n"
                          "  public void run(String[] a) {}\n}\n"},
    )
    assert rep["counts"]["reachable"] == 1, rep["counts"]
    assert rep["rows"][0]["entry_kinds"] == ["runner"]


def test_filter_implementation_counts_as_entry(tmp_path):
    rep = _run(
        tmp_path,
        [_node("com.o.F#doFilterInternal", "COMPONENT")],
        [],
        [{"class": "com.o.F", "method": "doFilterInternal", "annotations": []}],
        {"src/F.java": "package com.o;\npublic class F extends OncePerRequestFilter {\n"
                       "  protected void doFilterInternal() {}\n}\n"},
    )
    assert rep["counts"]["reachable"] == 1, rep["counts"]
    assert rep["rows"][0]["entry_kinds"] == ["filter"]


def test_unreachable_component_is_unknown_not_candidate(tmp_path):
    # 配置/切面/异常处理由框架调用，调用图看不到 —— 不能判死
    rep = _run(
        tmp_path,
        [_node("A#go", "HTTP_ENTRY"), _node("C#advise", "COMPONENT")],
        [],
        [{"class": "A", "method": "go", "annotations": []}],
    )
    assert rep["counts"]["candidates"] == 0, rep["candidates"]
    assert rep["counts"]["component_unresolved"] == 1
    assert rep["rows"][1]["status"] == "component_unresolved"
