#!/usr/bin/env python3
"""数据视图：以「表」为中心，回答它是什么、谁读谁写、哪些接口碰它。

出发点是用户的判断：**程序的存在理由就是处理数据** —— 读、写、或转换。
所以反过来，每张表都应该能说清：

  它是干什么的（由触达它的业务域推导，标注来源）
  有哪些列、哪些非空、哪些检查约束
  谁写它、谁读它（仓库方法，带 FQCN）
  哪些对外接口会碰到它（从入口顺着调用可达）
  哪些 DTO 对应它（按字段重合推断，标注 inferred）

另外单列「不碰任何数据的可执行单元」—— 按上述前提，它们最可疑。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

SKIP_DIRS = {"target", "build", ".git", "node_modules", "out", ".idea", "dist"}
DTO_SUFFIX = ("DTO", "Dto", "Request", "Response", "VO", "Vo")
RE_CLASS = re.compile(r"(?:public\s+)?(?:final\s+)?(?:class|record)\s+(\w+)")
RE_FIELD = re.compile(r"^\s*private\s+(?:static\s+)?(?:final\s+)?[\w<>\[\],.?\s]+\s+(\w+)\s*(?:=[^;]*)?;", re.M)
RE_RECORD = re.compile(r"\brecord\s+(\w+)\s*\(")
RE_ANN = re.compile(r"@\w+(?:\([^)]*\))?")


def _record_components(txt: str, open_idx: int) -> list[str]:
    """`record X(@NotBlank String a, List<Y> b)` → ['a', 'b']。

    参数名是每段最后一个标识符；泛型里的类型名不算。括号深度用于跳过 @Size(...) 这类注解参数。
    """
    depth, i = 1, open_idx + 1
    while i < len(txt) and depth:
        if txt[i] == "(":
            depth += 1
        elif txt[i] == ")":
            depth -= 1
        i += 1
    body = RE_ANN.sub(" ", txt[open_idx + 1:i - 1])
    names = []
    for part in body.split(","):
        toks = part.strip().split()
        if toks:
            name = re.sub(r"[^\w]", "", toks[-1])
            if name:
                names.append(name)
    return names


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _read(p: Path, limit: int = 500_000) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""


def scan_dtos(source_root: Path) -> dict[str, dict]:
    """类名以 DTO/Request/Response/VO 结尾的类 → 字段集合。只看声明，不推断语义。"""
    out: dict[str, dict] = {}
    for p in source_root.rglob("*.java"):
        if not p.is_file() or any(part in SKIP_DIRS for part in p.parts):
            continue
        if not p.stem.endswith(DTO_SUFFIX):
            continue
        txt = _read(p)
        m = RE_CLASS.search(txt)
        if not m:
            continue
        rec = RE_RECORD.search(txt)
        if rec:
            fields = _record_components(txt, rec.end() - 1)
        else:
            fields = RE_FIELD.findall(txt)
        out[m.group(1)] = {"file": str(p.relative_to(source_root)),
                           "kind": "record" if rec else "class",
                           "fields": sorted(set(fields))}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="数据视图：表为中心")
    ap.add_argument("--pilot", default=".")
    ap.add_argument("--source-root", required=True)
    ap.add_argument("--out-json", default="data_view.json")
    ap.add_argument("--out-md", default="data_view.md")
    args = ap.parse_args()

    P = Path(args.pilot).expanduser().resolve()
    SRC = Path(args.source_root).expanduser().resolve()

    rn = _load(P / "relation_net.json")
    cd = _load(P / "class_declaration.json")
    nodes = rn["nodes"]

    fwd: dict[str, list[str]] = defaultdict(list)
    for e in rn["edges"]:
        if e.get("type") == "CALLS":
            fwd[e["from"]].append(e["to"])
    writers: dict[str, list[str]] = defaultdict(list)
    readers: dict[str, list[str]] = defaultdict(list)
    for e in rn["edges"]:
        tbl = e["to"].split(":", 1)[-1] if ":" in e["to"] else ""
        if e.get("type") == "WRITES":
            writers[tbl].append(e["from"])
        elif e.get("type") == "READS":
            readers[tbl].append(e["from"])
    data_units = {e["from"] for e in rn["edges"] if e.get("type") in ("READS", "WRITES", "DERIVES")}

    # 每个端点能触及哪些单元
    reach: dict[str, set[str]] = {}
    for endpoint, handler in (rn.get("bindings") or {}).items():
        seen, q = {handler}, deque([handler])
        while q:
            cur = q.popleft()
            for nxt in fwd.get(cur, []):
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        reach[endpoint] = seen

    # 业务域命名：复用 business_view 的推导，没有就退回控制器名
    domain_of: dict[str, str] = {}
    bv_path = P / "business_view.json"
    if bv_path.exists():
        bv = _load(bv_path)
        for dom in bv.get("domains", []):
            for f in dom.get("flows", []):
                domain_of[f["entryPoint"]] = dom["name"]
    for endpoint, handler in (rn.get("bindings") or {}).items():
        if endpoint not in domain_of:
            simple = handler.split("#")[0].rsplit(".", 1)[-1]
            domain_of[endpoint] = re.sub(r"Controller$", "", simple)

    jpa_by_table = {}
    for ent, rec in (cd.get("jpa") or {}).items():
        if rec.get("table") and not rec.get("mapped_superclass"):
            jpa_by_table[rec["table"]] = {"entity": ent, "fields": sorted(
                c["field"] for c in rec.get("columns", []))}

    ddl_tables = (cd.get("ddl") or {}).get("tables") or {}
    dtos = scan_dtos(SRC)
    dto_map: dict[str, list[dict]] = defaultdict(list)
    dto_unmapped: list[str] = []
    for dto_name, rec in dtos.items():
        fset = set(rec["fields"])
        if not fset:
            continue
        best, best_score, best_shared = None, 0.0, 0
        for table, info in jpa_by_table.items():
            eset = set(info["fields"])
            if not eset:
                continue
            shared = len(fset & eset)
            score = shared / len(fset)
            if score > best_score:
                best, best_score, best_shared = table, score, shared
        # 一个只有 1 个字段的 DTO 会和任何带该字段的表「重合 1.0」——那是噪声。
        # 要求至少 3 个字段重合，宁可少归属，不可乱归属。
        if best and best_score >= 0.5 and best_shared >= 3:
            dto_map[best].append({"dto": dto_name, "score": round(best_score, 2),
                                  "shared_fields": best_shared,
                                  "file": rec["file"], "basis": "字段重合（推断）"})
        else:
            dto_unmapped.append(dto_name)

    tables = []
    for tbl_node, meta in nodes.items():
        if meta.get("type") != "TABLE":
            continue
        name = tbl_node.split(":", 1)[-1]
        cols = (ddl_tables.get(name) or {}).get("columns") or {}
        w = sorted(set(writers.get(name, [])))
        r = sorted(set(readers.get(name, [])))
        eps = sorted(ep for ep, seen in reach.items() if seen & (set(w) | set(r)))
        dom_counts = Counter(domain_of.get(ep, "") for ep in eps if domain_of.get(ep))
        top = dom_counts.most_common(2)
        tables.append({
            "table": name,
            "entity": (jpa_by_table.get(name) or {}).get("entity"),
            "columns_total": len(cols),
            "columns_not_null": sum(1 for c in cols.values() if c.get("not_null")),
            "columns_primary_key": [k for k, c in cols.items() if c.get("primary_key")],
            "writers": w,
            "readers": r,
            "endpoints": eps,
            "domains": [{"domain": k, "endpoints": v} for k, v in dom_counts.most_common()],
            "purpose": ("、".join(f"{k}({v})" for k, v in top) + " 相关的数据") if top else "无法从入口推导用途",
            "purpose_basis": "按触达接口所属业务域计数推导",
            "dtos": dto_map.get(name, []),
        })
    tables.sort(key=lambda t: (-len(t["endpoints"]), t["table"]))

    # 传递闭包：自己不读写、但调用链最终会碰数据的，不算「与数据无关」。
    # 否则所有 Controller 都会被列进来（它们只编排）—— 那是噪声，不是结论。
    rev: dict[str, list[str]] = defaultdict(list)
    for e in rn["edges"]:
        if e.get("type") == "CALLS":
            rev[e["to"]].append(e["from"])
    reach_data = set(data_units)
    q = deque(data_units)
    while q:
        cur = q.popleft()
        for caller in rev.get(cur, []):
            if caller not in reach_data:
                reach_data.add(caller)
                q.append(caller)

    exec_units = [n for n, v in nodes.items()
                  if v.get("type") in ("HTTP_ENTRY", "SVC_OP", "REPO_OP", "COMPONENT")]
    no_data = sorted(u for u in exec_units if u not in reach_data)

    out = {
        "schema": "data-view/1",
        "counts": {
            "tables": len(tables),
            "dtos_mapped": sum(len(t["dtos"]) for t in tables),
            "dtos_scanned": len(dtos),
            "dtos_unmapped": len(dto_unmapped),
            "exec_units": len(exec_units),
            "exec_units_without_data": len(no_data),
        },
        "scope": "表来自 DDL；实体来自 JPA；DTO 归属为字段重合推断，不是确定事实",
        "tables": tables,
        "exec_units_without_data": no_data,
        "dtos_unmapped": dto_unmapped,
    }
    Path(args.out_json).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = [f"# 数据视图（{SRC.name}）", "",
             f"{out['counts']['tables']} 张表 / DTO 归属 {out['counts']['dtos_mapped']} 个"
             f"（未归属 {out['counts']['dtos_unmapped']}）"
             f" / 不碰数据的可执行单元 {len(no_data)} 个", "",
             "> 「用途」由触达它的业务域推导，不是业务方原话。DTO 归属是字段重合推断。", ""]
    for t in tables:
        lines.append(f"## 表 {t['table']}" + (f"（实体 {t['entity']}）" if t["entity"] else ""))
        lines.append(f"- 列 {t['columns_total']}（非空 {t['columns_not_null']}，主键 {', '.join(t['columns_primary_key']) or '—'}）")
        lines.append(f"- 用途（推导）：{t['purpose']}")
        lines.append(f"- 写入：{', '.join(w.split('.')[-1] for w in t['writers']) or '无直接写入（可能经 JPA 级联）'}")
        lines.append(f"- 读取：{len(t['readers'])} 个仓库方法")
        lines.append(f"- 触达接口 {len(t['endpoints'])} 个：{', '.join(e.split(' ',1)[0] + ' ' + e.split(' ',1)[1] for e in t['endpoints'][:6]) or '无'}")
        if t["dtos"]:
            lines.append("- 对应 DTO：" + "，".join(f"{d['dto']}（重合 {d['score']}）" for d in t["dtos"]))
        lines.append("")
    if no_data:
        lines.append(f"## 不读不写不改数据的可执行单元（{len(no_data)}）")
        lines.append("> 按「程序为处理数据而存在」的前提，这些最可疑；但入口可达的仍可能是纯编排/校验。")
        for u in no_data[:40]:
            lines.append(f"- `{u}`")
        lines.append("")
    Path(args.out_md).write_text("\n".join(lines), encoding="utf-8")

    print(f"表 {out['counts']['tables']} | DTO 归属 {out['counts']['dtos_mapped']}/{out['counts']['dtos_scanned']}"
          f" | 可执行单元 {out['counts']['exec_units']}（不碰数据 {len(no_data)}）")
    print(f"已写 {args.out_json} 和 {args.out_md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
