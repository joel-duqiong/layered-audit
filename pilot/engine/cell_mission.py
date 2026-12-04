"""细胞使命合成器：只用确定性证据，不猜、不用模型。

证据来源（全部已由 javap 抽取，可回原文）：
  类简名 / 方法名 / 参数类型简名 / 返回类型 / internal_calls 的 setter-getter 目标 /
  字面常量（尤其开发者写的中文业务词）/ side_effects / 注解 / PRD 词命中

每条使命带 evidence 与 tier。**推不出就报 unknown，绝不用方法名回声冒充使命。**
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_CJK = re.compile(r"[\u4e00-\u9fff]")
_CAMEL = re.compile(r"(?<!^)(?=[A-Z])")


def _simple(t: str) -> str:
    t = t.split("<")[0].rstrip("[]")
    return t.rsplit(".", 1)[-1]


def _words(name: str) -> list[str]:
    return [w.lower() for w in _CAMEL.split(name) if w]


def _accessor_target(call: str) -> tuple[str, str, str] | None:
    """com.x.Foo.setBar → (Foo, bar, write)；getBar/isBar → read。"""
    owner, _, meth = call.rpartition(".")
    if not owner or not meth:
        return None
    cls = _simple(owner)
    for pre, kind in (("set", "write"), ("get", "read"), ("is", "read")):
        if meth.startswith(pre) and len(meth) > len(pre) and meth[len(pre)].isupper():
            fld = meth[len(pre):]
            return cls, fld[0].lower() + fld[1:], kind
    return None


def synthesize(fn: dict[str, Any], prd_terms: set[str],
               ast: dict[str, Any] | None = None) -> dict[str, Any]:
    cls = _simple(str(fn.get("class") or ""))
    meth = str(fn.get("method") or "")
    types = [_simple(p) for p in (fn.get("params") or [])]
    a = (ast or {}).get(f"{fn.get('class')}#{meth}") or {}
    names = a.get("param_names") or []
    params = [f"{n}: {t}" for n, t in zip(names, types)] if names and len(names) == len(types) else types
    ret = _simple(str(fn.get("returns") or "void"))

    writes: list[str] = []
    reads: list[str] = []
    for c in fn.get("internal_calls") or []:
        acc = _accessor_target(c)
        if not acc:
            continue
        owner, fld, kind = acc
        (writes if kind == "write" else reads).append(f"{owner}.{fld}")

    biz_consts = [c.get("value") for c in (fn.get("constants") or [])
                  if isinstance(c, dict) and isinstance(c.get("value"), str)
                  and _CJK.search(c["value"])]
    repos = sorted({_simple(str(s).rpartition(".")[0]) for s in (fn.get("side_effects") or [])
                    if "Repository" in str(s)})
    anns = []
    for ann in (fn.get("annotations") or []):
        name = ann.get("type") or ann.get("name") if isinstance(ann, dict) else str(ann)
        if name:
            anns.append(str(name).lstrip("@").split("(")[0].rsplit(".", 1)[-1])

    hits = sorted({w for w in _words(meth) + _words(cls) + [p.lower() for p in types] + [n.lower() for n in names]
                   for t in prd_terms if w and w in t})

    parts: list[str] = []
    ev: list[str] = []
    if writes:
        parts.append("写 " + "、".join(list(dict.fromkeys(writes))[:6]))
        ev.append("internal_calls setter 目标")
    if reads:
        parts.append("读 " + "、".join(list(dict.fromkeys(reads))[:6]))
        ev.append("internal_calls getter 目标")
    if repos:
        parts.append("经 " + "/".join(repos) + " 访问数据")
        ev.append("side_effects")
    if biz_consts:
        parts.append("业务约束「" + biz_consts[0][:40] + "」")
        ev.append("字面常量(开发者原文)")
    if anns:
        parts.append("声明 " + "/".join(anns[:4]))
        ev.append("注解")

    sig = f"{meth}({', '.join(params)}) → {ret}"
    if parts:
        tier = "derived_structural"
        statement = f"{cls}.{meth}: " + "；".join(parts)
    elif hits:
        tier = "prd_term_hint"
        statement = f"{cls}.{meth}: 名字/参数命中 PRD 词 {', '.join(hits[:5])}（语义未证实）"
        ev.append("PRD 词命中")
    else:
        tier = "unknown"
        statement = ""

    return {
        "unit_key": f"{fn.get('class')}#{meth}",
        "signature": sig,
        "statement": statement,
        "tier": tier,
        "evidence": ev,
        "prd_hits": hits,
        "writes": sorted(set(writes)),
        "reads": sorted(set(reads)),
        "business_constants": biz_consts,
        "repositories": repos,
        "annotations": anns,
        "param_names": names,
        "source_line": a.get("line"),
        "source_file": a.get("file"),
    }


def duplicates(missions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """重复候选：签名形状 + 写集 + 读集 + 业务常量 全同 ⇒ 强候选。"""
    buckets: dict[tuple, list[str]] = {}
    for m in missions:
        # 证据全空 ⇒ 不得判重复：「都不知道」不是「相同」（项目纪律：缺失≠证据）
        if not (m["writes"] or m["reads"] or m["business_constants"]):
            continue
        key = (m["signature"].split("(", 1)[-1], tuple(m["writes"]), tuple(m["reads"]),
               tuple(m["business_constants"]))
        buckets.setdefault(key, []).append(m["unit_key"])
    return [{"shape": k[0], "writes": list(k[1]), "members": v}
            for k, v in buckets.items() if len(v) > 1]


def load_prd_terms(paths: list[Path]) -> set[str]:
    terms: set[str] = set()
    for p in paths:
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        terms.update(w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9_]{2,}", txt))
    return terms


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--declarations", type=Path, required=True)
    ap.add_argument("--docs", type=Path, nargs="*", default=[])
    ap.add_argument("--ast", type=Path, help="tree-sitter 抽的参数名/行号")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    raw = json.loads(args.declarations.read_text(encoding="utf-8"))
    fns = raw if isinstance(raw, list) else raw.get("functions", [])
    terms = load_prd_terms(args.docs)
    ast = json.loads(args.ast.read_text(encoding="utf-8")) if args.ast else {}
    ms = [synthesize(f, terms, ast) for f in fns]
    dups = duplicates(ms)
    tiers: dict[str, int] = {}
    for m in ms:
        tiers[m["tier"]] = tiers.get(m["tier"], 0) + 1
    report = {"schema_version": 1, "engine": "cell_mission",
              "counts": {"cells": len(ms), "by_tier": tiers, "duplicate_groups": len(dups)},
              "missions": ms, "duplicates": dups}
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"细胞 {len(ms)} | 使命档位 {tiers} | 重复组 {len(dups)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())