#!/usr/bin/env python3
"""Spoon 模型 → fn_declaration.json + class_declaration.json。

替代「javap 字节码 + 源码正则」那套按项目绑定的抽取：
Spoon 已经给出类、注解（含取值）、字段、方法、调用，这里只做格式转换与降级标注。

**明确降级**（Spoon 模型里没有，不伪造）：
  · 常量字面量 / 分支数 / 返回点数 / 字节码大小 / 异常表 / 方法引用
  → 置空或 0，并在 meta 里写明；依赖这些字段的判据会自然落到 unknown。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parent
sys.path.insert(0, str(_PILOT))

import class_static as cs  # noqa: E402

SIMPLE = lambda fqcn: fqcn.rsplit(".", 1)[-1]  # noqa: E731


def _raw_annotation(ann: dict) -> dict:
    """{type, values} → {type, raw}。raw 拼成下游正则认得的形态。"""
    typ = ann.get("type", "")
    simple = SIMPLE(typ)
    vals = ann.get("values") or {}
    args = []
    for key in ("value", "path", "name", "method"):  # method= 是 RequestMapping / Solon Mapping 的动词来源
        if key in vals:
            args.append(f"{key}={vals[key]}")
    if args:
        return {"type": typ, "raw": f"@{simple}({', '.join(args)})"}
    return {"type": typ, "raw": f"@{simple}"}


def _ann_types(cls: dict) -> list[str]:
    return [a.get("type", "") for a in cls.get("annotations") or []]


def _has(cls: dict, suffix: str) -> bool:
    return any(t.endswith(suffix) for t in _ann_types(cls))


def build_fn(model: dict) -> dict:
    classes = model.get("classes") or []
    project = {c["fqcn"] for c in classes}
    functions = []
    for c in classes:
        kind = c.get("kind", "class")
        class_anns = [_raw_annotation(a) for a in c.get("annotations") or []]
        for idx, m in enumerate(c.get("methods") or []):
            mods = m.get("modifiers", "")
            # 接口/注解的方法在 Java 里隐含 public；Spoon 常给空修饰符，
            # 若原样传下去会被成员声明读成 package_private，导致大面积假「封装穿透」
            # （eladmin 实测 628 条，全是注解成员被跨类调用）。
            if kind in ("interface", "annotation") and "public" not in mods:
                mods = (mods + " public").strip()
            internal, external = [], []
            for call in m.get("calls") or []:
                if call.startswith("?"):
                    continue
                fqcn, _, meth = call.partition("#")
                # 下游统一按 `Class.method` 解析（relation_net 用 rpartition('.')）
                target = f"{fqcn}.{meth}"
                (internal if fqcn in project else external).append(target)
            side_effects = [t for t in internal
                            if SIMPLE(t.rpartition(".")[0]).endswith("Repository")]
            # javap 产物把类级注解挂在某个方法记录上；Spoon 挂在类上。
            # 入口契约推导按前者写，所以这里把类级注解并到第一个方法，避免基路径全空。
            anns = [_raw_annotation(a) for a in m.get("annotations") or []]
            if idx == 0 and class_anns:
                have = {(a["type"], a["raw"]) for a in class_anns}
                anns = class_anns + [a for a in anns if (a["type"], a["raw"]) not in have]
            functions.append({
                "class": c["fqcn"],
                "method": m["name"],
                "modifiers": mods,
                "returns": m.get("return", ""),
                "params": [p.get("type", "") for p in m.get("params") or []],
                "arity": len(m.get("params") or []),
                "caught_exceptions": [],
                "annotations": anns,
                "class_annotations": class_anns,
                "method_reference_calls": [],
                "internal_calls": sorted(set(internal)),
                "external_calls": sorted(set(external)),
                "side_effects": sorted(set(side_effects)),
                "is_pure": not side_effects,
                "constants": [],
                "branch_count": 0,
                "return_count": 0,
                "bytecode_size": 0,
                "null_guard_count": 0,
                "throws_business_exception": False,
                "file": c.get("file", ""),
                "class_kind": kind,
            })
    return {
        "meta": {
            "backend_repo": model.get("project", ""),
            "source": "spoon",
            "launcher_mode": model.get("mode", ""),
            "functions": len(functions),
            "degraded_fields": ["constants", "branch_count", "return_count",
                                "bytecode_size", "null_guard_count", "caught_exceptions",
                                "method_reference_calls"],
            "note": "声明侧事实来自 Spoon 模型（含模块与依赖解析）；"
                    "降级字段为 unknown，不得读成「没有」",
        },
        "functions": functions,
    }


def _columns(cls: dict) -> list[dict]:
    cols = []
    for f in cls.get("fields") or []:
        anns = {SIMPLE(a.get("type", "")): a for a in f.get("annotations") or []}
        if "Column" not in anns:
            continue
        vals = (anns["Column"].get("values") or {})
        name = _unquote(vals.get("name")) or cs.default_column_name(f["name"])
        cols.append({
            "field": f["name"],
            "column": name,
            "java_type": SIMPLE(f.get("type", "")),
            "nullable": str(vals.get("nullable", "true")).lower() != "false",
            "unique": str(vals.get("unique", "false")).lower() == "true",
            "length": _unquote(vals.get("length")),
            "enum": False,
        })
    return cols


def _unquote(v) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s[1:-1] if len(s) >= 2 and s[0] == s[-1] == '"' else s


def build_class_decl(model: dict, migrations: Path | None) -> dict:
    classes = model.get("classes") or []
    ddl = {"tables": {}, "indexes": []}
    if migrations and migrations.exists():
        cs.MIG = str(migrations)
        try:
            tables, indexes = cs.parse_ddl()
            ddl = {"tables": tables, "indexes": indexes}
        except Exception as exc:  # noqa: BLE001 - 迁移格式不可控
            ddl["note"] = f"DDL 解析失败：{exc}"

    jpa = {}
    for c in classes:
        anns = {SIMPLE(a.get("type", "")): a for a in c.get("annotations") or []}
        if "MappedSuperclass" in anns:
            jpa[c["fqcn"]] = {"file": c.get("file", ""), "table": None, "table_explicit": False,
                              "columns": _columns(c), "mapped_superclass": True,
                              "extends_mapped_superclass": False, "superclass": c.get("superclass")}
            continue
        if "Entity" not in anns:
            continue
        tbl = _unquote(((anns.get("Table") or {}).get("values") or {}).get("name"))
        jpa[c["fqcn"]] = {
            "file": c.get("file", ""),
            "table": tbl or cs.default_table_name(SIMPLE(c["fqcn"])),
            "table_explicit": bool(tbl),
            "columns": _columns(c),
            "mapped_superclass": False,
            "extends_mapped_superclass": False,
            "superclass": c.get("superclass"),
        }

    # 合并 @MappedSuperclass 父类列（与 class_static 同一规则）
    for rec in jpa.values():
        parent = rec.get("superclass")
        if rec.get("mapped_superclass") or not parent or parent not in jpa:
            continue
        if not jpa[parent].get("mapped_superclass"):
            continue
        have = {x["column"] for x in rec["columns"]}
        inherited = [x for x in jpa[parent]["columns"] if x["column"] not in have]
        if inherited:
            rec["columns"] = inherited + rec["columns"]
            rec["columns_from_parent"] = [x["column"] for x in inherited]
            rec["extends_mapped_superclass"] = True

    types = [{"fqcn": c["fqcn"], "kind": c.get("kind", "class"),
              "superclass": c.get("superclass"),
              "interfaces": list(c.get("interfaces") or [])} for c in classes]
    return {"generated_at": "", "ddl": ddl, "jpa": jpa, "types": types,
            "source": "spoon" if model else "none"}


def main() -> int:
    ap = argparse.ArgumentParser(description="Spoon 模型 → 声明产物")
    ap.add_argument("--spoon", required=True, help="Export.java 出的 JSON")
    ap.add_argument("--migrations", help="DDL 目录（可选）")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    model = json.loads(Path(args.spoon).read_text(encoding="utf-8"))
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    fn = build_fn(model)
    cd = build_class_decl(model, Path(args.migrations) if args.migrations else None)
    (out / "fn_declaration.json").write_text(json.dumps(fn, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "class_declaration.json").write_text(json.dumps(cd, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"fn_declaration: {len(fn['functions'])} 个方法 | "
          f"class_declaration: {len(cd['jpa'])} 个实体/超类, "
          f"{len((cd['ddl'].get('tables') or {}))} 张表")
    return 0


if __name__ == "__main__":
    sys.exit(main())
