#!/usr/bin/env python3
"""合并两张图：字节码关系网（ours）+ Graphify（结构）。

合并规则（依据第 0 步实测）：

  · 键 = (from, to, type)，两端都是 FQCN#method 或 FQCN
  · **冲突以字节码为准**：Graphify 的 INFERRED 是名字匹配，会连错；
    若 Graphify 给 A→B 而字节码给 B→A，保留字节码，反向记录为冲突
  · 每条边保留全部来源与最强证据：
        BYTECODE > EXTRACTED(graphify 源码明写) > INFERRED(graphify 推断)
  · INFERRED 边标 `clue_only: true` —— 只能当线索，不得进判定

产物 merged_graph.json，并打印「各层各自多给了什么」。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

_RANK = {"BYTECODE": 3, "EXTRACTED": 2, "INFERRED": 1, "UNKNOWN": 0}


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _relnet_edges(d: dict) -> list[dict]:
    out = []
    for e in d.get("edges", []):
        f, t, ty = e.get("from"), e.get("to"), e.get("type")
        if not f or not t or not ty:
            continue
        out.append({"from": f, "to": t, "type": ty, "confidence": "BYTECODE",
                    "sources": ["bytecode"], "clue_only": False})
    return out


def _graphify_edges(d: dict) -> list[dict]:
    out = []
    for e in d.get("edges", []):
        conf = e.get("confidence", "UNKNOWN")
        out.append({"from": e["from"], "to": e["to"], "type": e["type"],
                    "confidence": conf, "sources": ["graphify"],
                    "clue_only": conf != "EXTRACTED",
                    "source_file": e.get("source_file", ""),
                    "source_location": e.get("source_location", "")})
    return out


def _xml_edges(d: dict) -> list[dict]:
    """XML 提取器的产物：源码明写的配置，按 EXTRACTED 对待，不是线索。"""
    out = []
    for e in d.get("edges", []):
        if not e.get("from") or not e.get("to") or not e.get("type"):
            continue
        out.append({"from": e["from"], "to": e["to"], "type": e["type"],
                    "confidence": "EXTRACTED", "sources": ["xml"],
                    "clue_only": False, "evidence": e.get("evidence", "xml"),
                    "source_file": e.get("source_file", "")})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="合并字节码关系网与 Graphify 图")
    ap.add_argument("--relation-net", required=True)
    ap.add_argument("--graphify", required=True, help="graphify_adapter 的 normalized_edges.json")
    ap.add_argument("--xml", help="xml_extract 的产物（老项目才有）")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    byte = _relnet_edges(_load(Path(args.relation_net)))
    xml = _xml_edges(_load(Path(args.xml))) if args.xml else []
    gram = _graphify_edges(_load(Path(args.graphify)))

    merged: dict[tuple[str, str, str], dict] = {}
    conflicts: list[dict] = []
    added: Counter[str] = Counter()

    def add(edges: list[dict], label: str) -> None:
        for e in edges:
            k = (e["from"], e["to"], e["type"])
            if k in merged:
                m = merged[k]
                if label not in m["sources"]:
                    m["sources"].append(label)
                if _RANK[e["confidence"]] > _RANK[m["confidence"]]:
                    m["confidence"] = e["confidence"]
                continue
            rev = (e["to"], e["from"], e["type"])
            if rev in merged and merged[rev]["confidence"] == "BYTECODE":
                conflicts.append({"bytecode": {"from": rev[0], "to": rev[1], "type": rev[2]},
                                  "other": {"from": e["from"], "to": e["to"],
                                            "type": e["type"], "source": label,
                                            "confidence": e["confidence"]}})
                continue
            merged[k] = e
            added[label] += 1

    add(byte, "bytecode")   # 字节码优先级最高，先入
    add(xml, "xml")
    add(gram, "graphify")

    byte_keys = {(e["from"], e["to"], e["type"]) for e in byte}
    gram_keys = {(e["from"], e["to"], e["type"]) for e in gram}
    xml_keys = {(e["from"], e["to"], e["type"]) for e in xml}
    shared = byte_keys & gram_keys

    stats = {
        "bytecode_edges": len(byte_keys),
        "xml_edges": len(xml_keys),
        "graphify_edges": len(gram_keys),
        "shared": len(shared),
        "added_by_xml": added["xml"],
        "added_by_graphify": added["graphify"],
        "only_bytecode": len(byte_keys - gram_keys - xml_keys),
        "reversed_conflicts": len(conflicts),
        "merged_total": len(merged),
        "agreement_rate": round(len(shared) / len(gram_keys), 3) if gram_keys else None,
    }

    by_type = Counter(v["type"] for v in merged.values())
    by_conf = Counter(v["confidence"] for v in merged.values())

    out = {
        "schema": "merged-graph/1",
        "inputs": {"relation_net": str(Path(args.relation_net).resolve()),
                   "graphify": str(Path(args.graphify).resolve()),
                   "xml": str(Path(args.xml).resolve()) if args.xml else None},
        "stats": stats,
        "merged_by_type": dict(by_type),
        "merged_by_confidence": dict(by_conf),
        "conflicts": conflicts,
        "edges": list(merged.values()),
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"合并后 {stats['merged_total']} 条")
    print(f"  字节码 {stats['bytecode_edges']} / XML {stats['xml_edges']}"
          f" / Graphify {stats['graphify_edges']} / 重合 {stats['shared']}")
    print(f"  新增: XML {stats['added_by_xml']} / Graphify {stats['added_by_graphify']}"
          f" / 仅字节码 {stats['only_bytecode']}")
    print(f"  反向冲突 {stats['reversed_conflicts']}（已按字节码为准丢弃 Graphify 侧）")
    print(f"  按类型 {dict(by_type)}")
    print(f"  按证据 {dict(by_conf)}")
    if conflicts[:3]:
        print("  冲突样例:", json.dumps(conflicts[:3], ensure_ascii=False)[:400])
    return 0


if __name__ == "__main__":
    sys.exit(main())
