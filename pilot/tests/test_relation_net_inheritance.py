"""继承边守卫：类型层级节点 + 继承方法解析（Spoon types 才生效）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

import relation_net as rn  # noqa: E402


def _fn(cls, method, calls=()):
    return {"class": cls, "method": method, "modifiers": "public",
            "internal_calls": list(calls), "side_effects": [], "external_calls": [],
            "params": [], "branch_count": 0, "is_pure": True}


def _build():
    funcs = [
        _fn("com.x.BaseService", "foo"),
        _fn("com.x.SubService", "bar", ["com.x.SubService.foo"]),
    ]
    class_decl = {
        "types": [
            {"fqcn": "com.x.BaseService", "kind": "class", "superclass": None, "interfaces": []},
            {"fqcn": "com.x.SubService", "kind": "class", "superclass": "com.x.BaseService", "interfaces": []},
        ],
        "jpa": {},
        "ddl": {"tables": {}},
    }
    return rn.build({"functions": funcs}, class_decl, {}, [])


def test_type_nodes_and_hierarchy_edges():
    net = _build()
    assert net["nodes"]["type:com.x.SubService"]["type"] == "TYPE"
    assert any(e["type"] == "EXTENDS" and e["from"] == "type:com.x.SubService"
               and e["to"] == "type:com.x.BaseService" for e in net["edges"])
    assert any(e["type"] == "DECLARES" and e["from"] == "type:com.x.BaseService"
               and e["to"] == "com.x.BaseService#foo" for e in net["edges"])


def test_inherited_method_call_is_resolved_to_parent():
    net = _build()
    calls = [e for e in net["edges"]
             if e["type"] == "CALLS" and e["from"] == "com.x.SubService#bar"]
    assert calls and calls[0]["to"] == "com.x.BaseService#foo"
    assert calls[0].get("via") == "inherited"


def test_no_types_is_noop():
    net = rn.build({"functions": [_fn("com.x.A", "a")]}, {}, {}, [])
    assert not any(n["type"] == "TYPE" for n in net["nodes"].values())
    assert not any(e["type"] in ("EXTENDS", "IMPLEMENTS", "DECLARES")
                   for e in net["edges"])
