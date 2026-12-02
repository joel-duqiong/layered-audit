#!/usr/bin/env python3
"""Graphify 图 → 我们的 FQCN 关系格式。

三个必须处理的坑（均为第 0 步实测）：

  1. **INFERRED 边的 `source`/`target` 系统性反向**（212 条里 199 条），
     一律只读 `_src`/`_tgt`。不读 `source`/`target`。
  2. 节点 id 是 `{class}_{class}_{method}` 的小写形式，没有包名。
     必须靠节点的 `source_file` 回源码，取 `package` 与类型声明，还原成 FQCN#method。
  3. INFERRED 是名字匹配（confidence 0.8），**只能当线索**：
     输出里带 confidence，合并时不得覆盖字节码证据。

产物 normalized_edges.json：
  {"edges":[{from,to,type,confidence,evidence,source_file,source_location}], ...}
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

_RE_PACKAGE = re.compile(r"(?m)^\s*package\s+([\w.]+)\s*;")
_RE_TYPE = re.compile(r"(?:^|\s)(?:class|interface|enum|record|@interface)\s+(\w+)")
_REL_MAP = {"calls": "CALLS", "extends": "EXTENDS", "implements": "IMPLEMENTS"}
_SKIP_DIRS = {"target", "build", ".git", "node_modules", "out", ".idea", "generated", "dist"}


def _java_files_under(root: Path) -> set[str]:
    """整棵源码树，不只是图里出现过的文件。

    只索引「节点引用到的文件」会漏掉图里没给 source_file 的类（抽象基类就是），
    于是它们会被误标成 external —— 实测踩过。
    """
    return {
        str(p.relative_to(root))
        for p in root.rglob("*.java")
        if p.is_file() and not any(part in _SKIP_DIRS for part in p.parts)
    }


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def index_sources(source_root: Path, files: set[str]) -> tuple[dict[str, tuple[str, list[str]]], dict[str, list[str]]]:
    """返回 (按文件的索引, 全局简单类名索引)。

    全局索引是必需的：Graphify 对部分项目内类型（如抽象基类）不给 source_file，
    只按名字出现。没有它就只能标成 external —— 那是**假 external**，属于编造。
    """
    out: dict[str, tuple[str, list[str]]] = {}
    simple: dict[str, list[str]] = {}
    for rel in files:
        p = source_root / rel
        if not p.is_file():
            continue
        txt = _read(p)
        pkg = m.group(1) if (m := _RE_PACKAGE.search(txt)) else ""
        types = _RE_TYPE.findall(txt)
        out[rel] = (pkg, types)
        for t in types:
            fqcn = f"{pkg}.{t}" if pkg else t
            simple.setdefault(t.lower(), []).append(fqcn)
    return out, simple


def resolve(node: dict, src_index: dict[str, tuple[str, list[str]]],
            simple: dict[str, list[str]] | None = None) -> str | None:
    """节点 → FQCN#method / FQCN / external:X / ambiguous:X / None（文件节点）。

    三态：能确定就给 FQCN；同名的项目类型多于一个就标 ambiguous，**不猜**；
    项目里没有才标 external。
    """
    label = str(node.get("label", ""))
    if label.endswith(".java"):
        return None
    sf = node.get("source_file", "")
    if not sf:
        name = label.split("(", 1)[0] if label.endswith(")") else label
        cands = (simple or {}).get(name.lower(), [])
        if len(cands) == 1:
            return cands[0]
        if len(cands) > 1:
            return f"ambiguous:{name}"
        return f"external:{name}" if name else None
    pkg, types = src_index.get(sf, ("", []))
    nid = node["id"]

    # 最长前缀匹配：避免类名里带下划线时按 '_' 切错
    cls = ""
    for t in sorted(types, key=len, reverse=True):
        if nid.startswith(t.lower() + "_"):
            cls = t
            break
    if not cls:
        cls = nid.split("_")[0]

    if label.startswith("."):
        method = label[1:].split("(", 1)[0]
        return f"{pkg}.{cls}#{method}" if pkg else f"{cls}#{method}"
    if label.endswith(")"):  # 静态方法，label 形如 ok()
        method = label.split("(", 1)[0]
        return f"{pkg}.{cls}#{method}" if pkg else f"{cls}#{method}"
    return f"{pkg}.{cls}" if pkg else cls


def main() -> int:
    ap = argparse.ArgumentParser(description="Graphify 图 → FQCN 关系")
    ap.add_argument("--graph", required=True, help="graphify-out/graph.json")
    ap.add_argument("--source-root", required=True, help="源码根目录（解 source_file 用）")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    graph = json.loads(_read(Path(args.graph)))
    root = Path(args.source_root).expanduser().resolve()
    nodes = {n["id"]: n for n in graph.get("nodes", [])}
    links = graph.get("links", [])

    src_index, simple = index_sources(root, _java_files_under(root))

    edges, skipped, unresolved = [], Counter(), Counter()
    inverted = 0
    for e in links:
        rel = e.get("relation")
        typ = _REL_MAP.get(rel)
        if not typ:
            skipped[rel or "?"] += 1
            continue
        us, ut = e.get("_src"), e.get("_tgt")
        if us is None or ut is None:
            skipped["no_src_tgt"] += 1
            continue
        if e.get("source") != us:
            inverted += 1
        a, b = resolve(nodes.get(us, {}), src_index, simple), resolve(nodes.get(ut, {}), src_index, simple)
        if not a or not b:
            unresolved[f"{rel}:{('src' if not a else 'tgt')}"] += 1
            continue
        edges.append({
            "from": a, "to": b, "type": typ,
            "confidence": e.get("confidence", "UNKNOWN"),
            "evidence": "graphify",
            "source_file": e.get("source_file", ""),
            "source_location": e.get("source_location", ""),
        })

    out = {
        "schema": "graphify-normalized/1",
        "input_graph": str(Path(args.graph).resolve()),
        "source_root": str(root),
        "counts": {
            "edges": len(edges),
            "by_type": dict(Counter(x["type"] for x in edges)),
            "by_confidence": dict(Counter(x["confidence"] for x in edges)),
            "skipped": dict(skipped),
            "unresolved": dict(unresolved),
            "external_edges": sum(1 for x in edges if "external:" in x["from"] or "external:" in x["to"]),
            "ambiguous_edges": sum(1 for x in edges if "ambiguous:" in x["from"] or "ambiguous:" in x["to"]),
            "source_target_inversions": inverted,
        },
        "edges": edges,
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    c = out["counts"]
    print(f"边 {c['edges']}  按类型 {c['by_type']}  按来源 {c['by_confidence']}")
    print(f"跳过 {c['skipped']}  未解析 {c['unresolved']}")
    print(f"source/target 反向命中 {c['source_target_inversions']} 条（已按 _src/_tgt 纠正）")
    return 0 if edges else 1


if __name__ == "__main__":
    sys.exit(main())
