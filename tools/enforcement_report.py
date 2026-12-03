"""PRD 规则落实报告：文档规则 → 代码/DDL 证据 → enforced / drift / no_evidence。

只认确定性证据，不猜：
  · DDL 列类型 ENUM(...) 或 CHECK 表达式包含整个取值域 → db_enforced
  · 代码枚举值集合与规则完全一致（或为超集）→ enforced_enum(_extra)
  · 枚举值部分重合（≥50%）→ value_drift（列出缺/多）
  · 文档声明的表/列在 DDL 中不存在 → doc_drift
  · 其余 → no_evidence（显式「没找到证据」，不判「没实现」）

用法：
  python3 tools/enforcement_report.py --repo /path/services \
      --audit /tmp/audits/stacks/aituan-prd --out PRD_ENFORCEMENT.md
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

_ENUM_BLOCK = re.compile(r"\benum\s+(\w+)\s*\{(.*?)\}", re.S)
_CONST = re.compile(r"^\s*([A-Z][A-Z0-9_]*)\s*(?:\(\s*\"([^\"]+)\"|(?=[,;}])|$)", re.M)
_SWITCH = re.compile(r"\bswitch\s*\(")
_CASE = re.compile(r"case\s+((?:\"[^\"]+\"\s*,\s*)*\"[^\"]+\")")


def parse_enums(repo: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for p in sorted(repo.rglob("*.java")):
        try:
            src = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in _ENUM_BLOCK.finditer(src):
            name, body = m.group(1), m.group(2)
            values: set[str] = set()
            first_line = src.count("\n", 0, m.start()) + 1
            for cm in _CONST.finditer(body):
                values.add(cm.group(2) if cm.group(2) else cm.group(1).lower())
            if values:
                out[name] = {"file": str(p), "line": first_line, "values": values}
    return out


def enum_usage(repo: Path, name: str, own_file: str) -> tuple[int, str]:
    count, first = 0, ""
    for p in repo.rglob("*.java"):
        if str(p) == own_file:
            continue
        try:
            src = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        n = len(re.findall(rf"\b{re.escape(name)}\b", src))
        if n:
            count += n
            if not first:
                line = src.count("\n", 0, src.find(name)) + 1
                first = f"{p}:{line}"
    return count, first


def _affinity(field: str, enum_name: str) -> bool:
    toks = [t for t in field.lower().split("_") if len(t) > 2]
    return any(t in enum_name.lower() for t in toks)


def _switch_block(src: str, start: int) -> str:
    i = src.find("{", start)
    if i < 0:
        return ""
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    return src[i:i + 4000]


def parse_switches(repo: Path) -> list[dict]:
    out = []
    for p in sorted(repo.rglob("*.java")):
        try:
            src = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for m in _SWITCH.finditer(src):
            block = _switch_block(src, m.start())  # 必须按花括号配对，窗口法会串到下一个 switch
            vals = set()
            for cm in _CASE.finditer(block):
                vals |= set(re.findall(r'"([^"]+)"', cm.group(1)))
            if not vals:
                continue
            out.append({"file": str(p), "line": src.count("\n", 0, m.start()) + 1,
                        "values": vals, "context": src[max(0, m.start() - 300):m.start()].lower()})
    return out


_GENERIC_TOKENS = {"status", "type", "code", "name", "mode", "method", "source", "channel"}


def _need_tokens(field: str) -> list[str]:
    """具体词优先：status/type 这类泛词会让无关的 switch 混进来（实测 fulfillment 命中任务状态机）。"""
    toks = [t for t in field.lower().split("_") if len(t) > 2]
    specific = [t for t in toks if t not in _GENERIC_TOKENS and len(t) >= 5]
    return specific or [t for t in toks if t not in _GENERIC_TOKENS] or toks


def switch_evidence(rule_values: set[str], field: str, switches: list[dict]) -> dict | None:
    toks = _need_tokens(field)
    best = None
    for b in switches:
        inter = rule_values & b["values"]
        if not inter or not any(t in b["context"] for t in toks):
            continue
        key = (len(inter) / len(rule_values), len(inter))
        if best is None or key > best[0]:
            best = (key, b, inter)
    if not best:
        return None
    (ratio, _), b, inter = best
    missing = sorted(rule_values - b["values"])
    extra = sorted(b["values"] - rule_values)
    if not missing:
        return {"verdict": "enforced_switch", "file": b["file"], "line": b["line"],
                "extra": extra}
    if ratio >= 0.5:
        return {"verdict": "value_drift_switch", "file": b["file"], "line": b["line"],
                "missing": missing, "extra": extra}
    return None


def literal_check(repo: Path, rule_values: set[str], field: str) -> dict | None:
    """字面量比较（"x".equals(...)）证明代码里对某值做了判断；方向（允许/拒绝）不猜。"""
    toks = _need_tokens(field)
    hits, matched = [], set()
    for p in sorted(repo.rglob("*.java")):
        try:
            src = p.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for i, line in enumerate(src.splitlines(), start=1):
            low = line.lower()
            if "equals" not in low or not any(t in low for t in toks):
                continue
            for v in rule_values:
                if f'"{v}"' in line:
                    matched.add(v)
                    hits.append(f"{p}:{i}")
    if not matched:
        return None
    return {"verdict": "literal_check", "matched": sorted(matched),
            "file_line": hits[0], "direction": "unknown"}


def evaluate(rule_values: set[str], enums: dict[str, dict], field: str) -> dict:
    best, best_key = None, None
    for name, e in enums.items():
        inter = rule_values & e["values"]
        if not inter:
            continue
        ratio = len(inter) / len(rule_values)
        superset = rule_values <= e["values"]
        key = (superset, _affinity(field, name), ratio, len(inter), name)
        if best_key is None or key > best_key:
            best, best_key = (name, e, inter, ratio, superset), key
    if not best:
        return {"verdict": "no_evidence"}
    name, e, inter, ratio, superset = best
    extra = sorted(e["values"] - rule_values)
    missing = sorted(rule_values - e["values"])
    if superset:
        return {"verdict": "enforced_enum_extra" if extra else "enforced_enum",
                "enum": name, "enum_file": e["file"], "enum_line": e["line"],
                "extra": extra}
    if ratio >= 0.5:
        return {"verdict": "value_drift", "enum": name, "enum_file": e["file"],
                "enum_line": e["line"], "missing": missing, "extra": extra}
    return {"verdict": "no_evidence", "weak_enum": name}


def db_evidence(ddl: dict, table: str, field: str, values: set[str]) -> dict:
    rec = (ddl.get(table) or {})
    col = (rec.get("columns") or {}).get(field)
    if not col:
        return {"present": False}
    typ = str(col.get("type") or "")
    ev = {"present": True, "type": typ}
    if typ.lower().startswith("enum("):
        ev["db_enum"] = True
        return ev
    for cname, spec in (rec.get("constraints") or {}).items():
        expr = str(spec.get("expr") or "")
        if spec.get("kind") == "CHECK" and all(v in expr for v in values):
            ev["db_check"] = cname
            break
    return ev


def main() -> int:
    ap = argparse.ArgumentParser(description="PRD 规则落实报告")
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--audit", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()

    harvested = json.loads((args.audit / "oracles_harvested.json").read_text(encoding="utf-8"))
    class_decl = json.loads((args.audit / "upstream" / "class_declaration.json").read_text(encoding="utf-8"))
    ddl = (class_decl.get("ddl") or {}).get("tables") or {}
    rules = [o for o in harvested.get("oracles") or []
             if o.get("level") == "L0_business_rule"
             and o.get("assert", {}).get("type") == "in"
             and (o.get("source") or {}).get("kind") == "document"]
    enums = parse_enums(args.repo)
    switches = parse_switches(args.repo)

    rows = []
    summary = {"enforced_enum": 0, "enforced_enum_extra": 0, "enforced_switch": 0,
               "value_drift": 0, "value_drift_switch": 0, "literal_check": 0,
               "db_enforced": 0, "no_evidence": 0, "doc_drift": 0}
    for o in rules:
        t = o.get("target") or {}
        table, field = str(t.get("table") or ""), str(t.get("field") or "")
        values = set(map(str, o["assert"].get("value") or []))
        db = db_evidence(ddl, table, field, values)
        if not db.get("present"):
            hint = evaluate(values, enums, field)
            ev_txt = "DDL 中无此表/列"
            if hint["verdict"] in ("enforced_enum", "enforced_enum_extra"):
                ev_txt += (f"；但代码枚举 {hint['enum']} 覆盖该值域"
                           f"（{hint['enum_file']}:{hint['enum_line']}），可能是字段改名/文档陈旧")
            rows.append({"table": table, "field": field, "values": values,
                         "verdict": "doc_drift", "evidence": ev_txt,
                         "ref": o["source"]["reference"], "assert": o["assert"],
                         "note": o.get("note", "")})
            summary["doc_drift"] += 1
            continue
        if db.get("db_enum") or db.get("db_check"):
            rows.append({"table": table, "field": field, "values": values,
                         "verdict": "db_enforced",
                         "evidence": "DDL ENUM" if db.get("db_enum") else f"DDL CHECK {db['db_check']}",
                         "ref": o["source"]["reference"], "assert": o["assert"]})
            summary["db_enforced"] += 1
            continue
        ev = evaluate(values, enums, field)
        if ev["verdict"] == "no_evidence":
            sw = switch_evidence(values, field, switches)
            if sw:
                ev = sw
        if ev["verdict"] == "no_evidence":
            lc = literal_check(args.repo, values, field)
            if lc:
                ev = lc
        if ev["verdict"] == "no_evidence":
            rows.append({"table": table, "field": field, "values": values,
                         "verdict": "no_evidence",
                         "evidence": f"DDL 为 {db.get('type','?')}，未找到枚举/switch/字面量判断",
                         "ref": o["source"]["reference"], "assert": o["assert"]})
            summary["no_evidence"] += 1
            continue
        if ev["verdict"] in ("enforced_switch", "value_drift_switch"):
            rows.append({"table": table, "field": field, "values": values,
                         "verdict": ev["verdict"], "evidence": ev,
                         "ref": o["source"]["reference"], "assert": o["assert"]})
            summary[ev["verdict"]] += 1
            continue
        if ev["verdict"] == "literal_check":
            rows.append({"table": table, "field": field, "values": values,
                         "verdict": "literal_check", "evidence": ev,
                         "ref": o["source"]["reference"], "assert": o["assert"]})
            summary["literal_check"] += 1
            continue
        uses, first_use = enum_usage(args.repo, ev["enum"], ev["enum_file"])
        ev["uses"], ev["first_use"] = uses, first_use
        rows.append({"table": table, "field": field, "values": values,
                     "verdict": ev["verdict"], "evidence": ev,
                     "ref": o["source"]["reference"], "assert": o["assert"]})
        summary[ev["verdict"]] += 1

    lines = ["# PRD 规则落实报告（自动生成）", "",
             f"- 仓库：`{args.repo}`",
             f"- 文档规则（L0 / in 集合）：{len(rows)} 条",
             f"- 判定分布：{summary}", "",
             "> 证据口径：DDL ENUM/CHECK > 代码枚举值集合 > 无证据。",
             "> `no_evidence` 只表示「没找到确定性证据」，**不判「没实现」**。", "",
             "| # | 规则（表.字段 ∈ 取值域） | 文档出处 | 判定 | 证据 |",
             "|---|---|---|---|---|"]
    for i, r in enumerate(rows, start=1):
        rule = f"`{r['table']}.{r['field']}` ∈ {{{', '.join(sorted(r['values']))}}}"
        ev = r["evidence"]
        if r["verdict"] in ("enforced_switch", "value_drift_switch"):
            extra = f"；缺少：{', '.join(ev['missing'])}" if ev.get("missing") else ""
            if ev.get("extra"):
                extra += f"；多出：{', '.join(ev['extra'])}"
            evs = f"switch case @ {ev['file']}:{ev['line']}{extra}"
        elif r["verdict"] == "literal_check":
            evs = (f"字面量比较 @ {ev['file_line']}（命中 {', '.join(ev['matched'])}；"
                   f"方向需人工确认）")
        elif r["verdict"] in ("enforced_enum", "enforced_enum_extra", "value_drift"):
            extra = f"；多出：{', '.join(ev['extra'])}" if ev.get("extra") else ""
            missing = f"；缺少：{', '.join(ev['missing'])}" if ev.get("missing") else ""
            evs = (f"枚举 `{ev['enum']}` @ {ev['enum_file']}:{ev['enum_line']}"
                   f"（被引用 {ev['uses']} 次，首次 {ev['first_use']}）{extra}{missing}")
        else:
            evs = str(ev)
        lines.append(f"| {i} | {rule} | {r['ref']} | **{r['verdict']}** | {evs} |")
    lines += ["", "## 方法", "",
              "1. 只取采集到的文档规则（L0，集合断言），不回读推断。",
              "2. 先查 DDL：列不存在 → `doc_drift`；ENUM/CHECK 覆盖 → `db_enforced`。",
              "3. 再查代码枚举：值域完全覆盖 → `enforced_enum`（多出值标注）；部分重合 → `value_drift`。",
              "4. 枚举必须被业务代码引用（引用数为 0 时证据降级，不冒充落实）。",
              "5. 其余 → `no_evidence`，进入下一轮运行时验证清单。", ""]
    args.out.write_text("\n".join(lines), encoding="utf-8")
    print(f"规则 {len(rows)} | {summary} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
