#!/usr/bin/env python3
"""跨栈一致性回归 —— 把「通用」从声称变成每次都能验的断言。

背景（实测）：
  jiuyan(JPA+Flyway) 基线 → eladmin(JPA+多模块) 翻出 6 处假设 → newbee(MyBatis) 又翻出 4 处。
  每次都是「某层静默归零」，报告照常输出，看不出用不了。

本脚本对每个目标仓库跑一遍完整流水线，断言**核心层不得为零**：
  HTTP_ENTRY / REPO_OP / TABLE / WRITES+READS / bindings，且覆盖自检必须为空。

用法：
  python3 tools/conformance.py            # 跑全部已就位目标
  python3 tools/conformance.py --list     # 只看目标与门槛

退出码：0 全过 / 1 有目标低于门槛 / 2 有目标缺失（未就位）
目标缺失不算失败，但必须显式可见 —— 缺失的样本会让「通用」重新变成声称。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "pilot" / "engine" / "audit_entry.py"

# 门槛取实测值的 ~75%，不追求精确 —— 要抓的是「整层归零」，不是轻微波动。
TARGETS: list[dict] = [
    {
        "name": "jiuyan",
        "path": "/Users/june/jiuyan",
        "extra": ["--classes-dir", "/Users/june/jiuyan/backend/target/classes"],
        "min": {"HTTP_ENTRY": 18, "REPO_OP": 20, "TABLE": 4, "WRITES": 10, "READS": 15,
                "bindings": 15},
        "source": "本地：JPA + Flyway + 单模块",
    },
    {
        "name": "eladmin",
        "path": "/tmp/eladmin",
        "extra": ["--spoon", "/tmp/eladmin-spoon.json"],
        "min": {"HTTP_ENTRY": 100, "REPO_OP": 80, "TABLE": 25, "WRITES": 40, "READS": 70,
                "bindings": 80},
        "source": "git@github.com:elunez/eladmin.git（JPA + 多模块）",
    },
    {
        "name": "newbee",
        "path": "/tmp/newbee",
        "extra": ["--spoon", "/tmp/newbee-spoon.json"],
        "min": {"HTTP_ENTRY": 50, "REPO_OP": 70, "TABLE": 7, "WRITES": 35, "READS": 30,
                "bindings": 20},
        "source": "git@github.com:newbee-ltd/newbee-mall.git（MyBatis）",
    },
    {
        "name": "ruoyi",
        "path": "/tmp/ruoyi",
        "extra": ["--spoon", "/tmp/ruoyi-spoon.json"],
        "min": {"HTTP_ENTRY": 240, "REPO_OP": 120, "TABLE": 24, "WRITES": 190, "READS": 60,
                "bindings": 200},
        "source": "git@github.com:yangzongzhuan/RuoYi.git（Shiro + MyBatis + Quartz + 多模块）",
    },
]


def evaluate(name: str, counts: dict, minimums: dict[str, int],
             selfcheck: list[str]) -> list[str]:
    """返回不达标项（空 = 通过）。只比较核心层，不追求精确值。"""
    by_type = counts.get("by_type") or {}
    by_edge = counts.get("edges_by_type") or {}
    actual = {
        "HTTP_ENTRY": by_type.get("HTTP_ENTRY", 0),
        "REPO_OP": by_type.get("REPO_OP", 0),
        "TABLE": by_type.get("TABLE", 0),
        "WRITES": by_edge.get("WRITES", 0),
        "READS": by_edge.get("READS", 0),
        "bindings": counts.get("bindings", 0),
    }
    fails = [f"{k} {actual[k]} < {v}" for k, v in minimums.items() if actual.get(k, 0) < v]
    if selfcheck:
        fails.append("覆盖自检非空：" + "；".join(selfcheck))
    return fails


def run_target(t: dict, out_root: Path) -> tuple[str, list[str], dict]:
    repo = Path(t["path"])
    if not repo.exists():
        return "MISSING", [f"仓库未就位：{repo}（{t['source']}）"], {}
    spoon = next((t["extra"][i + 1] for i, x in enumerate(t["extra"]) if x == "--spoon"), None)
    if spoon and not Path(spoon).exists():
        return "MISSING", [f"Spoon 模型缺失：{spoon}（先跑 tools/spoon-export 的 Export）"], {}

    out = out_root / t["name"]
    cmd = [sys.executable, str(AUDIT), "--repo", str(repo), "--out", str(out), *t["extra"]]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    report = out / "audit_report.json"
    if not report.is_file():
        return "FAIL", [f"未产出报告（rc={proc.returncode}）：{proc.stderr[-300:]}"], {}

    rep = json.loads(report.read_text(encoding="utf-8"))
    net_path = out / "upstream" / "relation_net.json"
    counts = json.loads(net_path.read_text(encoding="utf-8"))["counts"] if net_path.is_file() else {}
    selfcheck = ((rep.get("upstream") or {}).get("coverage_selfcheck")) or []
    fails = evaluate(t["name"], counts, t["min"], selfcheck)
    return ("PASS" if not fails else "FAIL"), fails, counts


def main() -> int:
    ap = argparse.ArgumentParser(description="跨栈一致性回归")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "conformance"))
    args = ap.parse_args()

    if args.list:
        for t in TARGETS:
            print(f"{t['name']:<10} {t['path']:<26} 门槛 {t['min']}  ← {t['source']}")
        return 0

    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    results, missing = [], 0
    for t in TARGETS:
        state, fails, counts = run_target(t, out_root)
        if state == "MISSING":
            missing += 1
        results.append((t["name"], state, fails, counts))
        mark = {"PASS": "✔", "FAIL": "✘", "MISSING": "—"}[state]
        print(f"{mark} {t['name']:<10} {state:<8}", end="")
        if fails:
            print(" " + "；".join(fails[:3]))
        else:
            print()

    failed = [r for r in results if r[1] == "FAIL"]
    if failed:
        return 1
    return 2 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
