#!/usr/bin/env python3
"""Bean 装配视图：谁创建了这个对象、谁在用它。

Spring 里有一批对象不是 new 出来的，而是 @Bean 方法造的。调用图看不到这条边，
于是「谁创建、谁使用」是断的 —— 这个工具把它补上。

产物四类：
  1. 生产：@Bean 方法 → 返回类型
  2. 消费：构造/方法参数里出现该类型，或调用了该类型的方法
  3. 无人消费的 Bean：定义了但没有代码使用（可能由框架消费或用 ApplicationContext 查找）—— 待确认，不是死代码
  4. 配置类清点

只读产物，不改被测仓库；全部结论带证据来源。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

SKIP_DIRS = {"target", "build", ".git", "node_modules", "out", ".idea", "dist"}
RE_PKG = re.compile(r"(?m)^\s*package\s+([\w.]+)\s*;")
RE_CLASS = re.compile(r"(?:public\s+)?(?:final\s+)?(?:class|record|interface)\s+(\w+)")
RE_INJ = re.compile(r"private\s+(?:static\s+)?(?:final\s+)?([A-Z][\w.]*)(?:<[^>]*>)?\s+(\w+)\s*(?:=[^;]*)?;")
RE_CTOR = re.compile(r"(?:public|protected|private)\s+(\w+)\s*\(([^)]*)\)\s*\{")
RE_ANN = re.compile(r"@\w+(?:\([^)]*\))?")
JDK_TYPES = {"String", "Integer", "Long", "Boolean", "Double", "Float", "Short", "Byte",
             "Character", "BigDecimal", "BigInteger", "List", "Map", "Set", "Object",
             "Optional", "LocalDate", "LocalDateTime", "OffsetDateTime", "Instant", "UUID"}


def _read(p: Path, limit: int = 400_000) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""


def _ctor_params(txt: str, simple: str) -> list[str]:
    """构造器参数类型。构造器是「装配」不是「执行」，所以不进调用图，只在视图层解析。"""
    for m in RE_CTOR.finditer(txt):
        if m.group(1) != simple:
            continue
        types = []
        for part in RE_ANN.sub(" ", m.group(2)).split(","):
            toks = part.strip().split()
            if not toks:
                continue
            t = toks[0].replace("final", "").strip()
            if t and t[0].isupper() and t not in JDK_TYPES:
                types.append(t)
        return types
    return []


def scan_wiring(source_root: Path) -> list[dict]:
    """类 → 它依赖哪些类型（字段持有 + 构造器注入）。只看声明，不猜语义。"""
    out = []
    for p in source_root.rglob("*.java"):
        if not p.is_file() or any(part in SKIP_DIRS for part in p.parts):
            continue
        txt = _read(p)
        m = RE_CLASS.search(txt)
        if not m:
            continue
        simple = m.group(1)
        pkg = RE_PKG.search(txt)
        fq = f"{pkg.group(1)}.{simple}" if pkg else simple
        fields = [
            {"type": t, "field": n, "basis": "字段持有"}
            for t, n in RE_INJ.findall(txt)
            if t not in JDK_TYPES
        ]
        seen = {f["type"] for f in fields}
        for t in _ctor_params(txt, simple):
            if t not in seen:
                fields.append({"type": t, "field": "(ctor)", "basis": "构造器注入"})
                seen.add(t)
        if fields:
            out.append({"class": fq, "file": str(p.relative_to(source_root)), "fields": fields})
    return sorted(out, key=lambda x: x["class"])


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Bean 装配视图")
    ap.add_argument("--pilot", default=".")
    ap.add_argument("--source-root", help="给了就扫字段注入（谁持有谁）")
    ap.add_argument("--out-json", default="bean_view.json")
    ap.add_argument("--out-md", default="bean_view.md")
    args = ap.parse_args()

    P = Path(args.pilot).expanduser().resolve()
    fns = _load(P / "fn_declaration.json")["functions"]

    wiring: list[dict] = []
    if args.source_root:
        SRC = Path(args.source_root).expanduser().resolve()
        known: dict[str, str] = {}
        rn_path = P / "relation_net.json"
        if rn_path.exists():
            for _nid, v in _load(rn_path).get("nodes", {}).items():
                if v.get("simple") and v.get("type") in (
                        "HTTP_ENTRY", "SVC_OP", "REPO_OP", "COMPONENT"):
                    known[v["simple"].lower()] = v["type"]
        wiring = scan_wiring(SRC)
        for w in wiring:
            for f in w["fields"]:
                f["kind"] = known.get(f["type"].lower())

    producers = []
    config_classes = set()
    for f in fns:
        anns = [str(a.get("type") or "") for a in (f.get("annotations") or [])]
        if any(a.endswith(".Configuration") for a in anns):
            config_classes.add(f.get("class", ""))
        if any(a.endswith(".Bean") for a in anns) and f.get("returns"):
            producers.append({
                "producer": f"{f['class']}#{f['method']}",
                "bean_type": f["returns"],
                "config_class": f["class"],
                "file": f.get("file", ""),
            })

    consumers: dict[str, list[dict]] = defaultdict(list)
    for bean in producers:
        btype = bean["bean_type"]
        for f in fns:
            unit = f"{f.get('class')}#{f.get('method')}"
            if unit == bean["producer"]:
                continue
            basis = []
            if btype in (f.get("params") or []):
                basis.append("参数注入")
            for call in f.get("internal_calls") or []:
                if str(call).startswith(btype + "."):
                    basis.append("调用其方法")
                    break
            if basis:
                consumers[btype].append({"unit": unit, "basis": "、".join(basis)})

    beans = []
    for bean in producers:
        cs = consumers.get(bean["bean_type"], [])
        beans.append({**bean, "consumers": cs,
                      "consumer_basis": "参数类型 / 对该类型的方法调用",
                      "note": "" if cs else "仓库内无消费者：可能由框架消费，或用 ApplicationContext 运行期查找"})

    no_consumer = [b for b in beans if not b["consumers"]]

    out = {
        "schema": "bean-view/1",
        "counts": {
            "beans": len(beans),
            "config_classes": len(config_classes),
            "beans_with_consumer": len(beans) - len(no_consumer),
            "beans_without_consumer": len(no_consumer),
        },
        "scope": "只认 @Bean 生产；XML <bean> 由 xml_extract 覆盖；@Component 扫描不产生「谁创建」的信息",
        "limitations": [
            "无消费者 ≠ 死代码：可能是框架消费（如 OpenAPI 由 springdoc 使用）或运行期按名查找",
            "消费判定只看参数类型与对该类型的调用，反射/泛型注入可能漏",
            "构造器注入从源码解析、**不进调用图**：构造器是装配不是执行，进图会污染可达性",
            "fn_declaration 刻意排除 <init>/<clinit>/$values（后两个是编译器合成、无源码证据）",
        ],
        "config_classes": sorted(config_classes),
        "beans": beans,
        "wiring": wiring,
    }
    Path(args.out_json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    c = out["counts"]
    lines = [f"# Bean 装配（{P.name}）", "",
             f"{c['beans']} 个 @Bean（有消费者 {c['beans_with_consumer']}，无消费者 {c['beans_without_consumer']}）"
             f" / 配置类 {c['config_classes']} 个", "",
             "> 无消费者 ≠ 死代码：可能由框架消费或运行期按名查找。", ""]
    for b in beans:
        lines.append(f"## {b['bean_type']}")
        lines.append(f"- 创建：`{b['producer']}`（配置类 `{b['config_class']}`）")
        if b["consumers"]:
            lines.append("- 使用：" + "，".join(f"`{x['unit'].split('.')[-1]}`（{x['basis']}）"
                                            for x in b["consumers"][:8]))
        else:
            lines.append(f"- 使用：{b['note']}")
        lines.append("")
    if out["config_classes"]:
        lines.append("## 配置类")
        for cc in out["config_classes"]:
            lines.append(f"- `{cc}`")
        lines.append("")
    if wiring:
        total = sum(len(w["fields"]) for w in wiring)
        lines.append(f"## 依赖注入（字段持有，{len(wiring)} 个类 / {total} 条）")
        lines.append("")
        for w in wiring:
            parts = "，".join(
                f"`{f['type']}`"
                + (f"（{f['kind']}）" if f.get("kind") else "")
                + ("" if f.get("basis") == "字段持有" else f"[{f['basis']}]")
                for f in w["fields"])
            lines.append(f"- `{w['class'].rsplit('.', 1)[-1]}` → {parts}")
        lines.append("")
    Path(args.out_md).write_text("\n".join(lines), encoding="utf-8")

    print(f"@Bean {c['beans']}（有消费者 {c['beans_with_consumer']}）| 配置类 {c['config_classes']}"
          f" | 字段注入 {len(wiring)} 个类 / {sum(len(w['fields']) for w in wiring)} 条")
    print(f"已写 {args.out_json} 和 {args.out_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
