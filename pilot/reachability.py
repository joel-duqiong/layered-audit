#!/usr/bin/env python3
"""可达性：每段代码倒着追到哪个入口，它改了什么数据，以及哪些可能永远不跑。

回答三个问题（全部确定性，不调模型）：

  1. 正向：某个入口要哪些参数（由 business_view 展示）
  2. 逆向：这个方法从哪个入口可达 —— HTTP / 定时 / 消息 / 启动钩子 / 生命周期
  3. 删除候选：既无入口可达、又不是任何框架钩子、且不改数据 → **可能**可以直接删

三态纪律：
  · 只覆盖「可执行层」（HTTP_ENTRY / SVC_OP / REPO_OP + 框架入口），
    DTO / getter / setter 不在图里 —— **不得**据此判它们是死代码
  · 无入口 ≠ 死代码：反射、事件总线、XML 装配、跨进程调用都可能看不见。
    所以输出是 dead_candidate（待人工确认），不是 dead
  · 改了数据却没入口的，优先级更高（一旦被调就会写库）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict, deque
from pathlib import Path

SKIP_DIRS = {"target", "build", ".git", "node_modules", "out", ".idea", "dist"}

HOOK_SUFFIXES = {
    "Scheduled": "cron",
    "KafkaListener": "mq",
    "RabbitListener": "mq",
    "JmsListener": "mq",
    "EventListener": "event",
    "TransactionalEventListener": "event",
    "PostConstruct": "lifecycle",
    "PreDestroy": "lifecycle",
    "PrePersist": "jpa_callback",
    "PreUpdate": "jpa_callback",
    "PreRemove": "jpa_callback",
    "PostLoad": "jpa_callback",
    "PostPersist": "jpa_callback",
    "PostUpdate": "jpa_callback",
}
RUNNER_RE = re.compile(r"class\s+(\w+)[^{]*implements[^{]*\b(ApplicationRunner|CommandLineRunner)\b")
FILTER_RE = re.compile(
    r"class\s+(\w+)[^{]*(?:implements|extends)[^{]*\b(Filter|OncePerRequestFilter|HandlerInterceptor)\b")
PKG_RE = re.compile(r"(?m)^\s*package\s+([\w.]+)\s*;")
REF_RE = re.compile(r"::\s*(\w+)")
FILTER_METHODS = ("doFilter", "doFilterInternal", "preHandle", "postHandle", "afterCompletion")


def collect_method_refs(source_root: Path) -> set[str]:
    """源码里被 `::method` 引用过的方法名。

    方法引用不产生 invokevirtual，调用图看不见 —— 不先收集就会把
    `this::packageItemSnapshot` 这类方法误判成死代码（实测踩过）。
    """
    names: set[str] = set()
    for p in source_root.rglob("*.java"):
        if p.is_file() and not any(part in SKIP_DIRS for part in p.parts):
            names |= set(REF_RE.findall(_read(p)))
    return names


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _read(p: Path, limit: int = 800_000) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""


def framework_entries(source_root: Path, fns: list[dict]) -> dict[str, list[str]]:
    """FQCN#method -> [入口种类]。来自注解与「implements Runner」。"""
    entries: dict[str, list[str]] = defaultdict(list)

    def add(unit: str, kind: str) -> None:
        if unit and kind not in entries[unit]:
            entries[unit].append(kind)

    for f in fns:
        cls, meth = f.get("class", ""), f.get("method", "")
        if not cls or not meth:
            continue
        unit = f"{cls}#{meth}"
        if meth == "main":
            add(unit, "main")
        for a in f.get("annotations") or []:
            typ = str(a.get("type") or "")
            kind = HOOK_SUFFIXES.get(typ.rsplit(".", 1)[-1])
            if kind:
                add(unit, kind)

    by_class_methods: dict[str, set[str]] = defaultdict(set)
    for f in fns:
        if f.get("class") and f.get("method"):
            by_class_methods[f["class"]].add(f["method"])

    for p in source_root.rglob("*.java"):
        if not p.is_file() or any(part in SKIP_DIRS for part in p.parts):
            continue
        txt = _read(p)
        pkg = PKG_RE.search(txt)
        prefix = pkg.group(1) + "." if pkg else ""
        m = RUNNER_RE.search(txt)
        if m:
            add(f"{prefix}{m.group(1)}#run", "runner")
        fm = FILTER_RE.search(txt)
        if fm:
            cls = f"{prefix}{fm.group(1)}"
            for meth in FILTER_METHODS:
                if meth in by_class_methods.get(cls, set()):
                    add(f"{cls}#{meth}", "filter")
    return dict(entries)


def main() -> int:
    ap = argparse.ArgumentParser(description="逆向可达性：入口追溯 + 删除候选")
    ap.add_argument("--pilot", default=".", help="pilot 目录")
    ap.add_argument("--source-root", required=True)
    ap.add_argument("--out-json", default="reachability.json")
    ap.add_argument("--out-md", default="reachability.md")
    args = ap.parse_args()

    P = Path(args.pilot).expanduser().resolve()
    SRC = Path(args.source_root).expanduser().resolve()

    rn = _load(P / "relation_net.json")
    fns = _load(P / "fn_declaration.json")["functions"]
    nodes = rn["nodes"]

    rev: dict[str, list[str]] = defaultdict(list)
    fwd: dict[str, list[str]] = defaultdict(list)
    for e in rn["edges"]:
        if e.get("type") == "CALLS":
            rev[e["to"]].append(e["from"])
            fwd[e["from"]].append(e["to"])
    writes: dict[str, list[str]] = defaultdict(list)
    derives: dict[str, list[str]] = defaultdict(list)
    for e in rn["edges"]:
        if e.get("type") == "WRITES":
            writes[e["from"]].append(e["to"])
        elif e.get("type") == "DERIVES":
            derives[e["from"]].append(e["to"])

    fw = framework_entries(SRC, fns)
    seeds: dict[str, list[str]] = defaultdict(list)
    for nid, n in nodes.items():
        if n.get("type") == "HTTP_ENTRY":
            seeds[nid].append("http")
    for unit, kinds in fw.items():
        if unit in nodes:  # 只认图里存在的节点
            for k in kinds:
                if k not in seeds[unit]:
                    seeds[unit].append(k)

    # 从每个入口**顺着调用**向下传播「谁可达」。
    # 注意方向：入口是源，被调方是汇；沿 rev（谁调我）往上走会得到「只有入口自己可达」的错误结论。
    reached: dict[str, set[str]] = defaultdict(set)
    q = deque()
    for unit, kinds in seeds.items():
        for k in kinds:
            reached[unit].add(k)
        q.append(unit)
    while q:
        cur = q.popleft()
        for callee in fwd.get(cur, []):
            before = len(reached[callee])
            reached[callee] |= reached[cur]
            if len(reached[callee]) > before:
                q.append(callee)

    # 归因：无入口有三种完全不同的原因，先分开再下结论。
    #   1) 图表盲区：lambda、invokedynamic、方法引用（::）—— 不是死代码
    #   2) 真的没有调用点：接口声明 / 私有方法
    #   3) 传递不可达：有调用方，但调用方自己不可达
    method_refs = collect_method_refs(SRC)

    def classify(unit: str, layer: str, callers: int) -> tuple[str, str]:
        meth = unit.split("#")[-1]
        if meth.startswith("lambda$") or meth.startswith("$deserialize") or "$$" in meth:
            return "graph_blind_spot", "lambda / 合成方法，调用图未建模 invokedynamic"
        if meth in method_refs:
            return "graph_blind_spot", "被方法引用（::）使用，调用图不建模"
        if callers == 0:
            if layer == "REPO_OP":
                return "unused_declaration", "仓库接口声明，全仓库无调用点"
            return "no_caller", "无调用方"
        return "transitively_unreachable", "调用方自身不可达"

    rows = []
    for nid, n in nodes.items():
        ntype = n.get("type")
        if ntype not in ("HTTP_ENTRY", "SVC_OP", "REPO_OP", "COMPONENT"):
            continue
        kinds = sorted(reached.get(nid, set()))
        callers = len(rev.get(nid, []))
        if kinds:
            status, reason = "reachable", "由入口可达"
        elif nid in fw:
            status, reason = "reachable", "框架钩子即入口"
        elif ntype == "COMPONENT":
            # 配置/切面/装配类由框架在启动期调用，调用图看不到 —— 不可判定，不做死代码结论
            status, reason = "component_unresolved", "组件类：框架可能调用（装配/切面/回调），不可判定"
        else:
            status, reason = classify(nid, ntype, callers)
        w = sorted(set(writes.get(nid, [])))
        d = sorted(set(derives.get(nid, [])))
        rows.append({
            "unit": nid,
            "layer": n.get("type"),
            "status": status,
            "reason": reason,
            "entry_kinds": kinds or sorted(fw.get(nid, [])),
            "writes": w,
            "derives": [x.split(":")[-1] for x in d],
            "callers": callers,
        })

    # 不可达要向上传染：如果一个节点只被「图表盲区」调用，那它的不可达同样无法判定，
    # 不能算删除候选（实测：findMaxSortOrder 只被 lambda 调用）。
    tainted = {r["unit"] for r in rows if r["status"] == "graph_blind_spot"}
    changed = True
    while changed:
        changed = False
        for r in rows:
            if r["status"] in ("reachable", "component_unresolved") or r["unit"] in tainted:
                continue
            callers = rev.get(r["unit"], [])
            if callers and all(c in tainted for c in callers):
                tainted.add(r["unit"])
                changed = True
    for r in rows:
        if (r["unit"] in tainted and r["status"] not in
                ("reachable", "graph_blind_spot", "component_unresolved")):
            r["status"] = "graph_blind_spot"
            r["reason"] = "调用方是图表盲区（lambda/方法引用），无法判定"

    candidates = [r for r in rows if r["status"] in ("unused_declaration", "no_caller", "transitively_unreachable")]
    blind = [r for r in rows if r["status"] == "graph_blind_spot"]
    cand_writes = [r for r in candidates if r["writes"] or r["derives"]]

    out = {
        "schema": "reachability/1",
        "counts": {
            "code_nodes": len(rows),
            "entries": {k: sum(1 for v in seeds.values() if k in v) for k in sorted({x for v in seeds.values() for x in v})},
            "reachable": sum(1 for r in rows if r["status"] == "reachable"),
            "candidates": len(candidates),
            "candidates_by_reason": {
                k: sum(1 for r in candidates if r["status"] == k)
                for k in ("unused_declaration", "no_caller", "transitively_unreachable")
            },
            "candidates_that_write": len(cand_writes),
            "graph_blind_spot": len(blind),
            "component_unresolved": sum(1 for r in rows if r["status"] == "component_unresolved"),
        },
        "scope": "只覆盖可执行层 HTTP_ENTRY / SVC_OP / REPO_OP 与框架入口；DTO/getter/setter 不在图内",
        "limitations": [
            "无入口 ≠ 死代码：反射、事件总线、XML 装配、跨进程调用都可能不在图里",
            "lambda / 方法引用 / invokedynamic 不在调用图内，已单列为 graph_blind_spot 并排除",
            "输出是待确认清单，不是删除指令",
        ],
        "candidates": candidates,
        "candidates_that_write": cand_writes,
        "graph_blind_spot": blind,
        "rows": rows,
    }
    Path(args.out_json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    c = out["counts"]
    lines = [f"# 可达性与删除候选（{SRC.name}）", "",
             f"可执行节点 {c['code_nodes']}：可达 {c['reachable']} / "
             f"待确认候选 {c['candidates']} / 图表盲区 {c['graph_blind_spot']}", "",
             f"入口：{c['entries']}", "",
             "> 无入口 ≠ 死代码。以下是**待确认**清单，不是删除指令。", ""]
    groups = [
        ("unused_declaration", "接口声明但全仓库无调用点（最安全的候选）"),
        ("no_caller", "没有任何调用方"),
        ("transitively_unreachable", "有调用方，但调用方自身不可达"),
    ]
    for status, title in groups:
        items = [r for r in candidates if r["status"] == status]
        if not items:
            continue
        lines.append(f"## {title}（{len(items)}）")
        for r in items:
            eff = ""
            if r["writes"]:
                eff = "；写 " + ", ".join(x.split(":")[-1] for x in r["writes"])
            if r["derives"]:
                eff += "；改字段 " + ", ".join(r["derives"][:4])
            lines.append(f"- `{r['unit']}`（{r['layer']}，调用方 {r['callers']}{eff}）")
        lines.append("")
    if blind:
        lines.append(f"## 图表盲区（{len(blind)}，**不是死代码**）")
        for r in blind:
            lines.append(f"- `{r['unit']}` —— {r['reason']}")
        lines.append("")
    Path(args.out_md).write_text("\n".join(lines), encoding="utf-8")

    print(f"可执行节点 {c['code_nodes']} | 入口 {c['entries']} | 可达 {c['reachable']} | "
          f"待确认 {c['candidates']} {c['candidates_by_reason']} | 图表盲区 {c['graph_blind_spot']}")
    print(f"已写 {args.out_json} 和 {args.out_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
