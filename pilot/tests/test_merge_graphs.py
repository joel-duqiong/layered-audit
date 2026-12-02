"""合并规则的守卫 —— 冲突必须以字节码为准，推断只能当线索。

这三条错了，影响面分析和「谁改了哪张表」会直接给出反向或虚假结论。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
TOOL = _PILOT / "merge_graphs.py"


def _merge(tmp: Path, bytecode: list[dict], graphify: list[dict]) -> dict:
    (tmp / "net.json").write_text(json.dumps({"edges": bytecode}), encoding="utf-8")
    (tmp / "gf.json").write_text(json.dumps({"edges": graphify}), encoding="utf-8")
    out = tmp / "merged.json"
    r = subprocess.run(
        [sys.executable, str(TOOL), "--relation-net", str(tmp / "net.json"),
         "--graphify", str(tmp / "gf.json"), "--out", str(out)],
        capture_output=True, text=True, timeout=60,
    )
    assert r.returncode == 0, r.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def _gf(f, t, conf):
    return {"from": f, "to": t, "type": "CALLS", "confidence": conf,
            "source_file": "", "source_location": ""}


def test_bytecode_wins_on_reversed_conflict(tmp_path):
    # 字节码说 A→B；Graphify 说 B→A。必须保留 A→B，且记为冲突
    rep = _merge(tmp_path,
                 [{"from": "X#a", "to": "Y#b", "type": "CALLS"}],
                 [_gf("Y#b", "X#a", "INFERRED")])
    assert rep["stats"]["reversed_conflicts"] == 1
    keys = [(e["from"], e["to"]) for e in rep["edges"]]
    assert ("X#a", "Y#b") in keys
    assert ("Y#b", "X#a") not in keys


def test_agreement_keeps_strongest_evidence(tmp_path):
    rep = _merge(tmp_path,
                 [{"from": "X#a", "to": "Y#b", "type": "CALLS"}],
                 [_gf("X#a", "Y#b", "INFERRED")])
    e = [x for x in rep["edges"] if x["from"] == "X#a"][0]
    assert e["confidence"] == "BYTECODE"
    assert set(e["sources"]) == {"bytecode", "graphify"}
    assert rep["stats"]["shared"] == 1


def test_inferred_new_edge_is_clue_only(tmp_path):
    rep = _merge(tmp_path, [], [_gf("X#a", "Y#b", "INFERRED")])
    assert rep["edges"][0]["clue_only"] is True


def test_extracted_new_edge_is_not_clue(tmp_path):
    rep = _merge(tmp_path, [], [_gf("X#a", "Y#b", "EXTRACTED")])
    assert rep["edges"][0]["clue_only"] is False


def test_duplicate_writes_collapse_but_save_calls_survive(tmp_path):
    # 同一 (save → table) 重复出现只应留一条；不同调用方到 save 必须都留
    bytecode = [
        {"from": "R#save", "to": "table:t", "type": "WRITES"},
        {"from": "R#save", "to": "table:t", "type": "WRITES"},
        {"from": "S#create", "to": "R#save", "type": "CALLS"},
        {"from": "S#delete", "to": "R#save", "type": "CALLS"},
    ]
    rep = _merge(tmp_path, bytecode, [])
    assert rep["stats"]["bytecode_edges"] == 3
    writes = [e for e in rep["edges"] if e["type"] == "WRITES"]
    assert len(writes) == 1
    saves = [e for e in rep["edges"] if e["type"] == "CALLS"]
    assert len(saves) == 2
