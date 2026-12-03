"""散文规则候选校验器：模型出候选，确定性校验，人只裁歧义。

候选 JSON 每条形如：
  {"id": "...", "kind": "column_present|column_type|column_type_pattern",
   "column"/"columns"/"pattern": ..., "expect_type": "...",
   "citation": "docs/...:45", "keywords": ["..."]}

校验：
  1. 引用行必须存在且包含 keywords —— 否则整条候选判 invalid（防模型编造）；
  2. 规则必须能落到 DDL 的列/类型 —— 落不了的标 no_evidence；
  3. 差异列出具体表/列，供人工确认「文档对还是实现对」。

用法：
  python3 tools/prose_candidates.py --repo /path/to/repo \
      --audit /tmp/audits/stacks/aituan-prd --candidates prose_candidates_aituan.json \
      --out PROSE_CANDIDATES_AITUAN.md
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def check_citation(repo: Path, citation: str, keywords: list[str]) -> tuple[bool, str]:
    path_s, _, line_s = citation.rpartition(":")
    if not path_s or not line_s.isdigit():
        return False, "引用格式应为 文件:行号"
    p = repo / path_s
    if not p.exists():
        return False, f"引用文件不存在：{path_s}"
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    idx = int(line_s)
    if idx < 1 or idx > len(lines):
        return False, f"行号越界：{citation}"
    text = lines[idx - 1]
    missing = [k for k in keywords if k not in text]
    if missing:
        return False, f"引用行与该规则不符（缺 {missing}）：{text.strip()[:80]}"
    return True, text.strip()


def norm_type(t: str) -> str:
    """MySQL 8 不保留整数显示宽度：tinyint(1) 与 tinyint 语义相同。"""
    s = re.sub(r"\s+", "", str(t or "")).lower()
    return re.sub(r"^(tinyint|smallint|mediumint|int|bigint)\(\d+\)$", r"\1", s)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--audit", required=True, type=Path)
    ap.add_argument("--candidates", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()

    cd = load(args.audit / "upstream" / "class_declaration.json")
    tables = (cd.get("ddl") or {}).get("tables") or {}
    cands = load(args.candidates)

    rows = []
    for c in cands:
        ok, info = check_citation(args.repo, c["citation"], c.get("keywords") or [])
        if not ok:
            rows.append({**c, "status": "invalid", "detail": info})
            continue
        kind = c["kind"]
        missing, mismatch = [], []
        if kind == "column_present":
            col = c["column"]
            missing = [t for t, rec in tables.items() if col not in (rec.get("columns") or {})]
            status = "diff" if missing else "pass"
            detail = f"{len(missing)}/{len(tables)} 张表没有 `{col}`"
        elif kind == "column_type":
            cols = c.get("columns") or [c.get("column")]
            expect = norm_type(c["expect_type"])
            for t, rec in tables.items():
                for col in cols:
                    spec = (rec.get("columns") or {}).get(col)
                    if spec and norm_type(spec.get("type")) != expect:
                        mismatch.append(f"{t}.{col}={spec.get('type')}")
            status = "diff" if mismatch else "pass"
            detail = f"{len(mismatch)} 处类型不是 {c['expect_type']}"
        elif kind == "table_name_pattern":
            pat = re.compile(c["pattern"])
            bad = [t for t in tables if not pat.fullmatch(t)]
            status = "diff" if bad else "pass"
            detail = f"{len(bad)}/{len(tables)} 张表名不符合 {c['pattern']}"
            mismatch = bad
        elif kind == "column_name_type":
            pat = re.compile(c["pattern"])
            expect = norm_type(c["expect_type"])
            for t, rec in tables.items():
                for col, spec in (rec.get("columns") or {}).items():
                    if pat.search(col) and norm_type(spec.get("type")) != expect:
                        mismatch.append(f"{t}.{col}={spec.get('type')}")
            status = "diff" if mismatch else "pass"
            detail = f"{len(mismatch)} 个匹配列类型不是 {c['expect_type']}"
        elif kind == "table_column_present":
            spec = ((tables.get(c["table"]) or {}).get("columns") or {}).get(c["column"])
            status = "pass" if spec else "diff"
            detail = "存在" if spec else f"{c['table']}.{c['column']} 不存在"
        elif kind == "grep_present":
            hits = []
            for f in args.repo.glob(c["glob"]):
                try:
                    for i, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                        if re.search(c["pattern"], line):
                            hits.append(f"{f}:{i}")
                except OSError:
                    continue
            status = "pass" if len(hits) >= c.get("min_count", 1) else "diff"
            detail = f"命中 {len(hits)} 处（需 ≥{c.get('min_count', 1)}）"
            mismatch = hits[:10]
        elif kind == "grep_absent":
            hits = []
            for f in args.repo.glob(c["glob"]):
                try:
                    for i, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                        if re.search(c["pattern"], line):
                            hits.append(f"{f}:{i}")
                except OSError:
                    continue
            status = "diff" if hits else "pass"
            detail = f"发现 {len(hits)} 处文档不允许的写法" if hits else "未发现"
            mismatch = hits[:10]
        elif kind == "column_type_pattern":
            pat = re.compile(c["pattern"])
            expect = norm_type(c["expect_type"])
            for t, rec in tables.items():
                for col, spec in (rec.get("columns") or {}).items():
                    if pat.search(col) and norm_type(spec.get("type")) != expect:
                        mismatch.append(f"{t}.{col}={spec.get('type')}")
            status = "diff" if mismatch else "pass"
            detail = f"{len(mismatch)} 处金额列不是 {c['expect_type']}"
        else:
            status, detail = "invalid", f"未知 kind {kind}"
        if status == "pass" and c.get("ambiguity"):
            status = "needs_review"
        rows.append({**c, "status": status, "detail": detail,
                     "citation_text": info, "missing": missing[:15], "mismatch": mismatch[:15]})

    lines = ["# 散文规则候选：模型提取 + 确定性校验", "",
             f"- 候选 {len(rows)} 条；校验通过引用 {sum(1 for r in rows if r['status'] != 'invalid')} 条",
             "- `diff` 表示文档与实现存在差异（需人工确认哪边权威），`pass` 表示一致。", "",
             "| 候选 | 引用 | 校验 | 结果 |", "|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['citation']} | {r['status']} | {r['detail']} |")
    lines += ["", "## 差异明细", ""]
    for r in rows:
        if r["status"] != "diff":
            continue
        lines.append(f"### {r['id']}（{r['citation']}）")
        if r.get("missing"):
            lines.append("- 缺列：" + "、".join(r["missing"]))
        if r.get("mismatch"):
            label = {"grep_absent": "命中（文档不允许的写法）",
                     "grep_present": "命中位置",
                     "table_name_pattern": "不合规表名",
                     "column_name_type": "匹配列"}.get(r["kind"], "类型不符")
            lines.append(f"- {label}：" + "、".join(r["mismatch"]))
        lines.append(f"- 原文：{r.get('citation_text','')}")
        lines.append("")
    lines += ["## 需要人裁的歧义", ""]
    for r in rows:
        if r.get("ambiguity"):
            lines.append(f"- `{r['id']}`：{r['ambiguity']}")
    if not any(r.get("ambiguity") for r in rows):
        lines.append("- 无")
    lines.append("")
    args.out.write_text("\n".join(lines), encoding="utf-8")
    print(f"候选 {len(rows)} | " + ", ".join(f"{r['id']}={r['status']}" for r in rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
