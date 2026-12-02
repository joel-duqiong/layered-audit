#!/usr/bin/env python3
"""业务视图：把已有的机械证据，换成「域 → 流程 → 步骤」的说法。

不新增任何判断，不调模型。只做三件事：
  1. 用 URL 的第一段 + 控制器上的 @Tag(name) 划分业务域
  2. 每个已绑定的 HTTP 端点 = 一条业务流程（entryPoint / entryType）
  3. 从处理器沿 CALLS 展开 = 业务步骤，并把已有的规则、缺陷挂到对应步骤上

诚实边界：
  · 步骤顺序 = BFS 层数，**不是源码里的调用顺序**，报告里如实标注
  · 使命为 unknown 的步骤，只给证据，不编目的
  · 未绑定实现的端点单列，不混进流程里假装已实现
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict, deque
from pathlib import Path

MAX_DEPTH = 6


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _tag_of(source_root: Path, file_rel: str) -> str | None:
    txt = _read(source_root / file_rel)
    m = re.search(r'@Tag\(name\s*=\s*"([^"]+)"\)', txt)
    return m.group(1) if m else None


def _first_ref(mission: dict | None) -> str:
    if not mission:
        return ""
    refs = mission.get("references") or []
    return refs[0] if refs else ""


# 只认作者写下的、可读的目的。注解回声与名字回显一律不当目的 ——
# 这是已知缺陷（172 条 derived 里 93 条是纯注解），不能让它在报告里冒充理解。
PURPOSE_TIERS = {"confirmed_test", "declared_comment"}


def _purpose(mission: dict | None) -> tuple[str, str] | None:
    if not mission:
        return None
    st = (mission.get("statement") or "").strip()
    tier = mission.get("tier", "unknown")
    if not st or tier not in PURPOSE_TIERS:
        return None
    if st.startswith("声明 "):
        return None
    return tier, st


def _short(oracle_id: str) -> str:
    return oracle_id.split(":", 1)[-1]


def main() -> int:
    ap = argparse.ArgumentParser(description="域→流程→步骤 业务视图（纯确定性）")
    ap.add_argument("--pilot", default=".", help="pilot 目录（各产物所在处）")
    ap.add_argument("--source-root", required=True, help="被测仓库根")
    ap.add_argument("--out-json", default="business_view.json")
    ap.add_argument("--out-md", default="business_view.md")
    args = ap.parse_args()

    P = Path(args.pilot).expanduser().resolve()
    SRC = Path(args.source_root).expanduser().resolve()

    rn = _load(P / "relation_net.json")
    units = {u["unit_key"]: u for u in _load(P / "units.json")["units"]}
    cm = _load(P / "capability_map.json")
    missions = cm["missions"]
    impl = cm["implemented_by"]
    findings = _load(P / "all_findings.json")["findings"]
    fns = _load(P / "fn_declaration.json")["functions"]
    params_by_unit = {
        f"{f['class']}#{f['method']}": f.get("params") or []
        for f in fns if f.get("class") and f.get("method")
    }

    nodes = rn["nodes"]
    adj: dict[str, list[str]] = defaultdict(list)
    for e in rn["edges"]:
        if e.get("type") == "CALLS":
            adj[e["from"]].append(e["to"])
    effects: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for e in rn["edges"]:
        if e.get("type") in ("READS", "WRITES"):
            effects[e["from"]].append((e["type"], e["to"]))

    rules_by_unit: dict[str, list[dict]] = defaultdict(list)
    for e in impl:
        enf = e.get("enforcement") or {}
        rules_by_unit[e["unit_key"]].append({
            "oracle": e["oracle_id"],
            "level": e.get("oracle_level", ""),
            "resolution": e.get("resolution", ""),
            "enforced": isinstance(enf, dict) and enf.get("kind") == "guard",
            "reference": (enf or {}).get("reference", "") if isinstance(enf, dict) else "",
        })

    findings_by_unit: dict[str, list[dict]] = defaultdict(list)
    findings_by_endpoint: dict[str, list[dict]] = defaultdict(list)
    for f in findings:
        loc = f.get("location") or {}
        if loc.get("endpoint"):
            findings_by_endpoint[loc["endpoint"]].append(f)
        sym = loc.get("symbol") or ""
        file_rel = ""
        if loc.get("file"):
            try:
                file_rel = str(Path(loc["file"]).resolve().relative_to(SRC))
            except ValueError:
                file_rel = ""
        for uk in units:
            u = units[uk]
            if u.get("file") != file_rel:
                continue
            meth = uk.split("#")[-1]
            if meth and meth in sym:
                findings_by_unit[uk].append(f)

    def walk_steps(handler: str) -> list[dict]:
        seen = {handler}
        q = deque([(handler, 0)])
        out = []
        while q:
            cur, d = q.popleft()
            out.append({"unit": cur, "depth": d})
            if d >= MAX_DEPTH:
                continue
            for nxt in adj.get(cur, []):
                if nxt in seen or nxt not in nodes:
                    continue
                seen.add(nxt)
                q.append((nxt, d + 1))
        return out

    domains: dict[str, dict] = {}
    for endpoint, handler in rn["bindings"].items():
        http_method, path = endpoint.split(" ", 1)
        cls, meth = handler.split("#", 1)
        simple = cls.rsplit(".", 1)[-1]
        domain_key = re.sub(r"Controller$", "", simple).lower() or simple.lower()
        ctrl_unit = units.get(cls) or {}
        tag = _tag_of(SRC, ctrl_unit.get("file", "")) if ctrl_unit.get("file") else None
        dom = domains.setdefault(domain_key, {
            "id": f"domain:{domain_key}",
            "name": tag or domain_key,
            "name_source": "controller @Tag" if tag else "url segment",
            "controller": cls,
            "flows": [],
        })
        steps = []
        for s in walk_steps(handler):
            uk = s["unit"]
            mission = missions.get(uk) or {}
            purpose = _purpose(mission)
            file_rel = units.get(uk, {}).get("file", "") or units.get(uk.split("#")[0], {}).get("file", "")
            steps.append({
                "depth": s["depth"],
                "depth_basis": "BFS 层数，非源码调用顺序",
                "unit": uk,
                "file": file_rel,
                "reference": _first_ref(mission),
                "purpose": purpose[1] if purpose else None,
                "purpose_tier": purpose[0] if purpose else None,
                "evidence_tier": mission.get("tier", "unknown"),
                "effects": sorted(set(effects.get(uk, []))),
                "rules": rules_by_unit.get(uk, []),
                "findings": [{"id": f["id"], "title": f.get("title", ""), "severity": f.get("severity", "")}
                             for f in findings_by_unit.get(uk, [])],
            })
        dom["flows"].append({
            "id": f"flow:{domain_key}:{http_method.lower()}-{path.strip('/').replace('/', '-')}",
            "name": f"{http_method} {path}",
            "entryPoint": endpoint,
            "entryType": "http",
            "handler": handler,
            "handler_file": units.get(handler, {}).get("file", ""),
            "params": params_by_unit.get(handler, []),
            "steps": steps,
            "findings": [{"id": f["id"], "title": f.get("title", ""), "severity": f.get("severity", "")}
                         for f in findings_by_endpoint.get(endpoint, [])],
            "bound": True,
        })

    unbound = [{"entryPoint": e, "entryType": "http", "status": "未绑定到实现（实现缺失或解析缺口）",
                "note": "不得读成「没实现」—— 需要人工确认"} for e in rn.get("unbound", [])]

    view = {
        "schema": "business-view/1",
        "source_root": str(SRC),
        "counts": {
            "domains": len(domains),
            "flows_bound": sum(1 for d in domains.values() for f in d["flows"] if f["bound"]),
            "flows_unbound": len(unbound),
            "steps": sum(len(f["steps"]) for d in domains.values() for f in d["flows"]),
        },
        "order_basis": "BFS 层数（非源码调用顺序）",
        "domains": list(domains.values()),
        "unbound_endpoints": unbound,
        "limitations": [
            "步骤顺序是 BFS 层数，不是源码里的调用先后；要真实顺序需要执行轨迹或字节码指令序",
            "使命为 unknown 的步骤只列证据，不写目的",
            "未绑定端点不得读成「未实现」",
        ],
    }

    Path(args.out_json).write_text(json.dumps(view, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = [f"# 业务视图（{SRC.name}）", "",
             f"**{view['counts']['domains']} 个业务域 / {view['counts']['flows_bound']} 条已绑定流程"
             f" / {view['counts']['steps']} 个步骤 / {view['counts']['flows_unbound']} 个未绑定端点**", "",
             "> 步骤顺序 = BFS 层数，非源码调用顺序。使命为 unknown 的只列证据。", ""]
    for d in view["domains"]:
        lines.append(f"## 域：{d['name']}  `{d['controller'].rsplit('.',1)[-1]}`")
        lines.append(f"（名称来源：{d['name_source']}）")
        lines.append("")
        for f in d["flows"]:
            lines.append(f"### 流程 {f['entryPoint']}")
            lines.append(f"处理器 `{f['handler']}`　文件 `{f['handler_file']}`")
            if f.get("params"):
                lines.append(f"入参：{', '.join(f['params'])}")
            if f["findings"]:
                lines.append(f"端点级缺陷：{', '.join(x['id'] for x in f['findings'])}")
            lines.append("")
            for s in f["steps"]:
                head = f"- [第{s['depth']}层] `{s['unit'].split('.')[-1]}`"
                if s["reference"]:
                    head += f"  — {s['reference']}"
                elif s["file"]:
                    head += f"  — {s['file']}"
                lines.append(head)
                if s["purpose"]:
                    lines.append(f"    - 目的（{s['purpose_tier']}）：{s['purpose']}")
                else:
                    lines.append(f"    - 目的未证实（证据档：{s['evidence_tier']}）")
                for t, tbl in s["effects"]:
                    lines.append(f"    - {'写' if t == 'WRITES' else '读'} `{tbl}`")
                enforced = [r for r in s["rules"] if r["enforced"]]
                reach = [r for r in s["rules"] if not r["enforced"]]
                if enforced:
                    lines.append(f"    - 规则 {len(enforced)} 条已证明执行：" + "；".join(
                        f"`{_short(r['oracle'])}`" + (f" @ {r['reference']}" if r["reference"] else "")
                        for r in enforced[:3]))
                if reach:
                    lines.append(f"    - 另有 {len(reach)} 条仅数据流到达（不证明执行）")
                for x in s["findings"]:
                    lines.append(f"    - 缺陷 `{x['id']}` [{x['severity']}] {x['title']}")
            lines.append("")
    if unbound:
        lines.append("## 未绑定到实现的端点")
        for u in unbound:
            lines.append(f"- `{u['entryPoint']}` —— {u['status']}")
        lines.append("")

    Path(args.out_md).write_text("\n".join(lines), encoding="utf-8")
    c = view["counts"]
    print(f"域 {c['domains']} / 已绑定流程 {c['flows_bound']} / 步骤 {c['steps']} / 未绑定 {c['flows_unbound']}")
    print(f"已写 {args.out_json} 和 {args.out_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
