"""Graphify 适配器的守卫 —— 专测三个会「编造」的地方。

1. INFERRED 边的 source/target 是反的（实测 94%）→ 必须按 _src/_tgt 纠正
2. 项目内类型没有 source_file（如抽象基类）→ 必须按名字回填，不能被标成 external
3. 同名类型多于一个 → 必须标 ambiguous，不许猜
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
TOOL = _PILOT / "graphify_adapter.py"


def _repo(tmp: Path) -> Path:
    files = {
        "src/main/java/a/Foo.java": "package a;\npublic class Foo { void bar(){} void copy(){} }\n",
        "src/main/java/a/Animal.java": "package a;\npublic abstract class Animal {}\n",
        "src/main/java/a/Dup.java": "package a;\npublic class Dup {}\n",
        "src/main/java/b/Dup.java": "package b;\npublic class Dup {}\n",
    }
    for rel, txt in files.items():
        p = tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
    return tmp


def _node(nid, label, sf="src/main/java/a/Foo.java"):
    return {"id": nid, "label": label, "source_file": sf, "source_location": "L2"}


def _run(tmp: Path, graph: dict) -> dict:
    (tmp / "graph.json").write_text(json.dumps(graph), encoding="utf-8")
    out = tmp / "norm.json"
    r = subprocess.run(
        [sys.executable, str(TOOL), "--graph", str(tmp / "graph.json"),
         "--source-root", str(tmp), "--out", str(out)],
        capture_output=True, text=True, timeout=60,
    )
    assert r.returncode == 0, r.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def test_inverted_source_target_is_corrected(tmp_path):
    _repo(tmp_path)
    graph = {
        "nodes": [_node("foo_foo", "Foo"), _node("foo_foo_bar", ".bar()"),
                  _node("foo_foo_copy", ".copy()")],
        # _src/_tgt 是正确方向；source/target 故意写反（Graphify 的真实行为）
        "links": [{"relation": "calls", "confidence": "INFERRED",
                   "source": "foo_foo_copy", "target": "foo_foo_bar",
                   "_src": "foo_foo_bar", "_tgt": "foo_foo_copy",
                   "source_file": "src/main/java/a/Foo.java", "source_location": "L2"}],
    }
    rep = _run(tmp_path, graph)
    e = rep["edges"][0]
    assert e["from"].endswith("Foo#bar"), e
    assert e["to"].endswith("Foo#copy"), e
    assert rep["counts"]["source_target_inversions"] == 1


def test_project_type_without_source_file_is_not_external(tmp_path):
    # Animal 是项目内的类，但 Graphify 没给 source_file —— 不许标 external
    _repo(tmp_path)
    graph = {
        "nodes": [_node("foo_foo", "Foo"), _node("animal", "Animal", sf="")],
        "links": [{"relation": "extends", "confidence": "EXTRACTED",
                   "source": "foo_foo", "target": "animal",
                   "_src": "foo_foo", "_tgt": "animal"}],
    }
    rep = _run(tmp_path, graph)
    e = rep["edges"][0]
    assert e["to"] == "a.Animal", e
    assert rep["counts"]["external_edges"] == 0


def test_duplicate_simple_name_is_ambiguous_not_guessed(tmp_path):
    _repo(tmp_path)
    graph = {
        "nodes": [_node("foo_foo", "Foo"), _node("dup", "Dup", sf="")],
        "links": [{"relation": "implements", "confidence": "EXTRACTED",
                   "source": "foo_foo", "target": "dup",
                   "_src": "foo_foo", "_tgt": "dup"}],
    }
    rep = _run(tmp_path, graph)
    assert rep["edges"][0]["to"].startswith("ambiguous:Dup"), rep["edges"][0]
    assert rep["counts"]["ambiguous_edges"] == 1


def test_true_external_type_is_labelled_external(tmp_path):
    _repo(tmp_path)
    graph = {
        "nodes": [_node("foo_foo", "Foo"),
                  _node("onceperrequestfilter", "OncePerRequestFilter", sf="")],
        "links": [{"relation": "extends", "confidence": "EXTRACTED",
                   "source": "foo_foo", "target": "onceperrequestfilter",
                   "_src": "foo_foo", "_tgt": "onceperrequestfilter"}],
    }
    rep = _run(tmp_path, graph)
    assert rep["edges"][0]["to"] == "external:OncePerRequestFilter", rep["edges"][0]
