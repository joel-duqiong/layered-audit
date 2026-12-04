#!/usr/bin/env python3
"""生成「技术栈支持矩阵」—— 直接读代码里的家族表，不手写清单。

用法：python3 tools/support_matrix.py [--write SUPPORT_MATRIX.md]
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pilot"))
sys.path.insert(0, str(ROOT / "pilot" / "engine"))

import conventions as cv  # noqa: E402
import data_access as da  # noqa: E402
import external_calls as ec  # noqa: E402
import triggers as tg  # noqa: E402


def render() -> str:
    doc = cv.load()
    layers = doc["layers"]
    da_fam = Counter(f for f, *_ in da.RULES)
    ec_fam = Counter(f for f, *_ in ec.RULES)
    tr_fam = Counter(tg.ANNOTATION_FAMILIES.values()) + Counter(tg.INTERFACE_FAMILIES.values()) + Counter(tg.SUPERCLASS_FAMILIES.values())

    lines = ["# 技术栈支持矩阵", "",
             "> 由代码里的家族表直接生成（`python3 tools/support_matrix.py`），不是手写清单。",
             "> 原则：宁可多收（误判为某层，由覆盖自检暴露），不可漏收（整层归零、静默失效）。", "",
             "## 分层命名", ""]
    for layer, prefixes in layers.items():
        lines.append(f"- **{layer}**：{' / '.join(prefixes)}")
    lines.append(f"- 仅接口才算数据层：{' / '.join(doc.get('interface_only') or [])}")
    lines += ["", "## 数据访问家族", "",
              "| 家族 | 规则数 |", "|---|---|"]
    for fam, n in sorted(da_fam.items()):
        lines.append(f"| {fam} | {n} |")
    lines += ["", "## 跨系统家族", "", "| 家族 | 规则数 |", "|---|---|"]
    for fam, n in sorted(ec_fam.items()):
        lines.append(f"| {fam} | {n} |")
    lines += ["", "## 自运行任务家族", "", "| 家族 | 入口数 |", "|---|---|"]
    for fam, n in sorted(tr_fam.items()):
        lines.append(f"| {fam} | {n} |")
    lines += ["", "## 怎么验证", "",
              "```bash",
              "python3 -m pytest pilot/tests/test_stack_zoo.py -q   # 每个家族一条可执行断言",
              "python3 tools/conformance.py                        # 四个真实仓库端到端",
              "```", ""]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", help="写入文件（缺省只打印）")
    args = ap.parse_args()
    text = render()
    if args.write:
        Path(args.write).write_text(text, encoding="utf-8")
        print(f"已写 {args.write}（{len(text.splitlines())} 行）")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
