#!/usr/bin/env python3
"""把 open-code-review 当「确定性前端」用 —— 只出评审规格，不调模型。

分工（这是本项目与 ocr 的边界）：

  ocr（delegate 模式）  选文件、按文件特征匹配规则、可吃一份需求文档作背景
  我们                 判定。三态结论、证据回链、台账

`delegate` 不需要模型 provider，**不会把源码发给任何第三方**。
真正出「审查意见」才需要模型，而那条路我们不接。

用法：
  python3 pilot/ocr_delegate.py --repo <repo> --files A.java,B.java --out spec.md
  python3 pilot/ocr_delegate.py --repo <repo> --files A.java --background PRD.md --out spec.md
  python3 pilot/ocr_delegate.py --repo <repo> --files A.java --dry-run
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

PKG = "@alibaba-group/open-code-review"
BASE = ["npx", "-y", PKG, "delegate", "rule"]


def build_cmd(repo: Path, files: list[str], background: Path | None) -> list[str]:
    cmd = list(BASE)
    if background is not None:
        cmd += ["--background-file", str(background)]
    cmd += files
    return cmd


def main() -> int:
    ap = argparse.ArgumentParser(description="ocr delegate：只出评审规格，不调模型")
    ap.add_argument("--repo", required=True, help="仓库根目录（必须是 git 仓库）")
    ap.add_argument("--files", required=True, help="逗号分隔的仓库内相对路径")
    ap.add_argument("--background", help="需求/PRD 文档，作为评审背景")
    ap.add_argument("--out", help="把规格写到文件；不给则打印")
    ap.add_argument("--dry-run", action="store_true", help="只打印将要执行的命令")
    args = ap.parse_args()

    repo = Path(args.repo).expanduser().resolve()
    files = [f.strip() for f in args.files.split(",") if f.strip()]
    if not files:
        print("--files 为空", file=sys.stderr)
        return 1
    if not (repo / ".git").exists():
        print(f"{repo} 不是 git 仓库 —— ocr delegate 需要 git 上下文（可 git init）", file=sys.stderr)
        return 1
    background = Path(args.background).expanduser().resolve() if args.background else None
    if background is not None and not background.is_file():
        print(f"背景文档不存在: {background}", file=sys.stderr)
        return 1

    cmd = build_cmd(repo, files, background)
    if args.dry_run:
        print("cd", repo, "&&", " ".join(cmd))
        return 0

    if shutil.which("npx") is None:
        print("找不到 npx —— 需要 Node.js", file=sys.stderr)
        return 1

    # delegate 是纯本地模式：不读 provider 配置、不发网络请求（命令自身语义保证）
    r = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        print(r.stderr.strip()[:2000], file=sys.stderr)
        return r.returncode

    spec = r.stdout
    if args.out:
        Path(args.out).write_text(spec, encoding="utf-8")
        print(f"规格已写入 {args.out}（{len(spec)} 字符，{len(files)} 个文件）")
    else:
        print(spec)
    # 明确声明：这一步没有产出任何「结论」，结论必须由确定性层给出
    print("提示：delegate 只给规则与文件范围；判定仍由本项目的三态层做。",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
