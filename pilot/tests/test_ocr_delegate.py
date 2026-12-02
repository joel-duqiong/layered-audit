"""ocr delegate 包装的守卫 —— 只出规格、不调模型、不把源码发出去。

这里不测 ocr 本身的行为（那属于外部依赖），只锁三件事：
  1. 命令拼装正确（含/不含背景文档）
  2. 非 git 仓库直接拒绝（ocr 需要 git 上下文）
  3. 背景文档不存在时拒绝，不静默降级
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
TOOL = _PILOT / "ocr_delegate.py"


def _git_repo(tmp: Path) -> Path:
    (tmp / ".git").mkdir(parents=True, exist_ok=True)
    (tmp / "A.java").write_text("class A {}\n", encoding="utf-8")
    (tmp / "PRD.md").write_text("# 需求\n- 金额不能为负\n", encoding="utf-8")
    return tmp


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, timeout=60)


def test_dry_run_builds_command_with_background(tmp_path):
    _git_repo(tmp_path)
    r = _run("--repo", str(tmp_path), "--files", "A.java",
             "--background", str(tmp_path / "PRD.md"), "--dry-run")
    assert r.returncode == 0, r.stderr
    assert "delegate rule" in r.stdout
    assert "--background-file" in r.stdout
    assert "A.java" in r.stdout


def test_dry_run_without_background(tmp_path):
    _git_repo(tmp_path)
    r = _run("--repo", str(tmp_path), "--files", "A.java", "--dry-run")
    assert r.returncode == 0, r.stderr
    assert "--background-file" not in r.stdout


def test_refuses_non_git_directory(tmp_path):
    (tmp_path / "A.java").write_text("class A {}\n", encoding="utf-8")
    r = _run("--repo", str(tmp_path), "--files", "A.java", "--dry-run")
    assert r.returncode == 1
    assert "不是 git 仓库" in r.stderr


def test_refuses_missing_background(tmp_path):
    _git_repo(tmp_path)
    r = _run("--repo", str(tmp_path), "--files", "A.java",
             "--background", str(tmp_path / "nope.md"), "--dry-run")
    assert r.returncode == 1
    assert "背景文档不存在" in r.stderr
