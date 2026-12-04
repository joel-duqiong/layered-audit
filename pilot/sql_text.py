#!/usr/bin/env python3
"""SQL 文本 → 表名：把 JDBC / MyBatis 注解 / JPA @Query 里的语句落到具体表。

只看**字面量原文**，不做语义推断：
  · 首词决定读写：select → read；insert/update/delete/merge → write
  · 表名取自 from / join / into / update / delete from 后的标识符
  · 动态拼接（SQL 是变量、或被 + 拆开）→ 表名可能不全，单列 unresolved，不猜

来源（都在 Spoon 模型里，不需要再读源码）：
  · 方法体里的字符串字面量
  · 注解取值：@Query / @Insert / @Update / @Delete / @Select
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RE_TABLE = re.compile(
    r"(?is)\b(?:from|join|into)\s+([`\"\[]?[A-Za-z_][\w.]*[`\"\]]?)"
    r"|\bupdate\s+([`\"\[]?[A-Za-z_][\w.]*[`\"\]]?)\s+set\b"
)
SQL_ANN = ("Query", "Insert", "Update", "Delete", "Select")


def _clean(name: str) -> str:
    return name.strip("`\"[]").split(".")[-1].lower()


def _tables(sql: str) -> set[str]:
    out = set()
    for m in RE_TABLE.finditer(sql):
        raw = m.group(1) or m.group(2)
        if raw and raw[0] not in "(":
            out.add(_clean(raw))
    return out


def _access(sql: str) -> str:
    head = sql.strip().lstrip("(`").lower()
    if head.startswith("select"):
        return "read"
    if head.startswith(("insert", "update", "delete", "merge", "replace", "truncate", "alter", "create", "drop")):
        return "write"
    return "unknown"


def _annotation_sql(ann: dict) -> str | None:
    typ = str(ann.get("type", ""))
    if typ.rsplit(".", 1)[-1] not in SQL_ANN:
        return None
    vals = ann.get("values") or {}
    for key in ("value", "sql"):
        v = vals.get(key)
        if isinstance(v, str):
            return v.strip('"')
    return None


def scan(model: dict) -> dict:
    units: dict[str, list[dict]] = {}
    unresolved: list[str] = []
    for c in model.get("classes") or []:
        for m in c.get("methods") or []:
            unit = f"{c['fqcn']}#{m.get('name')}"
            events = []
            for sql in m.get("sql") or []:
                acc = _access(sql)
                tabs = _tables(sql)
                events.append({"access": acc, "tables": sorted(tabs),
                               "source": "literal", "text": sql.strip()[:160]})
                if acc in ("read", "write") and not tabs:
                    unresolved.append(f"{unit}:literal")
            for ann in m.get("annotations") or []:
                sql = _annotation_sql(ann)
                if not sql:
                    continue
                acc = _access(sql)
                tabs = _tables(sql)
                events.append({"access": acc, "tables": sorted(tabs),
                               "source": "annotation:" + str(ann.get("type")).rsplit(".", 1)[-1],
                               "text": sql[:160]})
                if acc in ("read", "write") and not tabs:
                    unresolved.append(f"{unit}:{str(ann.get('type')).rsplit('.', 1)[-1]}")
            if events:
                units[unit] = events
    return {"units": units, "unresolved": sorted(set(unresolved))}


def main() -> int:
    ap = argparse.ArgumentParser(description="SQL 文本 → 表名")
    ap.add_argument("--spoon", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    model = json.loads(Path(args.spoon).read_text(encoding="utf-8"))
    rep = scan(model)
    tables = sorted({t for evs in rep["units"].values() for e in evs for t in e["tables"]})
    from collections import Counter
    acc = Counter(e["access"] for evs in rep["units"].values() for e in evs)
    out = {
        "schema": "sql-text/1",
        "units_with_sql": len(rep["units"]),
        "statements": sum(len(v) for v in rep["units"].values()),
        "by_access": dict(acc),
        "tables": tables,
        "unresolved": rep["unresolved"],
        "units": rep["units"],
        "limitations": [
            "只认字面量与注解原文；动态拼接（变量/字符串相加）可能取不到表名",
            "未解析的单列在 unresolved，不当成「没有表访问」",
        ],
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"语句 {out['statements']} 条 / 单元 {out['units_with_sql']} / "
          f"表 {len(tables)} 张 / 未解析 {len(out['unresolved'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
