"""从审计产物反推「功能地图」——没有 PRD 时，用代码告诉人这系统能干什么。

输入：audit_entry 产物（openapi / class_declaration / triggers / external_calls / data_access）
可选：仓库源码（解析枚举，作为状态机候选）

输出：Markdown：
  · 接口地图：按控制器（tag）分组的接口数与代表路径
  · 数据地图：按表前缀分组
  · 状态机候选：代码里的枚举及取值
  · 跨系统/自运行：外部依赖与触发器
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

_GENERIC_PREFIX = {"sys", "ops", "t"}


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audit", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--repo", type=Path, help="源码根（可选，解析枚举）")
    args = ap.parse_args()

    up = args.audit / "upstream"
    openapi = load(up / "openapi.json")
    class_decl = load(up / "class_declaration.json")
    triggers = load(up / "triggers.json")
    external = load(up / "external_calls.json")
    data_access = load(up / "data_access.json")

    # 接口地图
    by_tag = defaultdict(lambda: {"ops": 0, "verbs": Counter(), "paths": []})
    for path, item in (openapi.get("paths") or {}).items():
        for verb, op in item.items():
            tags = (op or {}).get("tags") or ["(untagged)"]
            tag = tags[0]
            rec = by_tag[tag]
            rec["ops"] += 1
            rec["verbs"][verb.upper()] += 1
            if len(rec["paths"]) < 4:
                rec["paths"].append(f"{verb.upper()} {path}")

    # 数据地图
    tables = list(((class_decl.get("ddl") or {}).get("tables") or {}).keys())
    by_prefix = defaultdict(list)
    for t in tables:
        prefix = t.split("_")[0]
        by_prefix[prefix].append(t)

    # 状态机候选（枚举）
    enums = {}
    if args.repo and args.repo.exists():
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import enforcement_report as er
        enums = {k: sorted(v["values"]) for k, v in er.parse_enums(args.repo).items()
                 if len(v["values"]) >= 2}

    lines = ["# 功能地图（从代码反推，不依赖 PRD）", "",
             f"- 接口：**{sum(r['ops'] for r in by_tag.values())}** 个，"
             f"分布在 **{len(by_tag)}** 个控制器",
             f"- 数据表：**{len(tables)}** 张",
             f"- 状态机候选：**{len(enums)}** 个枚举", "",
             "## 接口地图（按控制器）", "",
             "| 控制器 | 接口数 | 方法 | 代表路径 |", "|---|---|---|---|"]
    for tag, rec in sorted(by_tag.items(), key=lambda kv: -kv[1]["ops"]):
        verbs = "/".join(f"{k}:{v}" for k, v in rec["verbs"].most_common())
        paths = "<br>".join(rec["paths"][:3])
        lines.append(f"| `{tag}` | {rec['ops']} | {verbs} | {paths} |")

    lines += ["", "## 数据地图（按表前缀）", "",
              "| 域前缀 | 表数 | 表 |", "|---|---|---|"]
    for prefix, ts in sorted(by_prefix.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"| `{prefix}_` | {len(ts)} | {', '.join(sorted(ts)[:8])}"
                     f"{'…' if len(ts) > 8 else ''} |")

    if enums:
        lines += ["", "## 状态机候选（代码枚举）", "",
                  "| 枚举 | 取值 |", "|---|---|"]
        for name, vals in sorted(enums.items()):
            lines.append(f"| `{name}` | {', '.join(vals)} |")

    lines += ["", "## 跨系统与自运行", ""]
    ext = (external.get("by_family") or {})
    trig = (triggers.get("by_family") or {})
    fam = (data_access.get("by_family") or {})
    lines.append(f"- 数据访问家族：{', '.join(f'{k}({v})' for k, v in fam.items()) or '—'}")
    lines.append(f"- 跨系统家族：{', '.join(f'{k}({v})' for k, v in ext.items()) or '—'}")
    lines.append(f"- 自运行任务：{', '.join(f'{k}({v})' for k, v in trig.items()) or '—'}")

    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"功能地图 -> {args.out} | 接口 {sum(r['ops'] for r in by_tag.values())} "
          f"| 控制器 {len(by_tag)} | 表 {len(tables)} | 枚举 {len(enums)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
