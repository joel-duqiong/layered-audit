"""A1 适配器：文档 → 规则候选（模型只出候选，引用必须可校验）。

设计：
  · 上下文只给「证据包」：文档中命中规则关键词的行（带行号）+ 相关表列名 + 封闭原语；
  · 模型输出 JSON 数组：{rule, citation, keywords, assert, value, confidence, ambiguity}；
  · 校验：citation 行必须存在且包含 keywords，否则整条作废；
  · 不做判定：只输出候选，供 prose_candidates / oracle_harvest 使用。

用法：
  # 只看提示词（无需 API key）
  python3 tools/llm_extract.py --repo R --audit A --docs doc.md --dry-run --out prompt.txt
  # 调 OpenAI 兼容接口
  OPENAI_BASE_URL=... OPENAI_API_KEY=... OPENAI_MODEL=... \
  python3 tools/llm_extract.py --repo R --audit A --docs doc.md --out candidates.json
  # 离线校验一份模型返回（便于测试）
  python3 tools/llm_extract.py --repo R --audit A --docs doc.md --response resp.json --out candidates.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

HINTS = ("必须", "不得", "只能", "仅", "默认", "最大", "最小", "至少", "可为空",
         "选填", "非必填", "唯一", "必填", "统一", ">=<=")
PRIMITIVES = ["not_null", "not_blank", "in", "range", "field_cmp", "default",
              "pattern", "unique", "size"]

_SYSTEM = (
    "你是需求提取器，不是判定器。只输出 JSON 数组，不要解释。\n"
    "每项结构：{\"rule\": \"一句话规则\", \"citation\": \"文件:行号\", "
    "\"keywords\": [\"引用行里必须出现的词\"], \"assert\": {\"type\": ..., ...}, "
    "\"value\": ..., \"confidence\": 0到1, \"ambiguity\": \"范围不清时写这里\"}。\n"
    "规则必须来自给出的文档行；禁止推断未写内容；引用行必须逐字包含 keywords。"
    "范围不明确（如「核心表」「大多数」）写进 ambiguity，不许自行扩大。"
)


def rule_lines(doc: Path, limit: int = 200) -> list[tuple[int, str]]:
    out = []
    for i, line in enumerate(doc.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        s = line.strip()
        if s and any(h in s for h in HINTS):
            out.append((i, s))
    return out[:limit]


def schema_summary(class_decl: dict, limit: int = 80) -> str:
    tables = (class_decl.get("ddl") or {}).get("tables") or {}
    lines = []
    for t, rec in list(tables.items())[:limit]:
        cols = ", ".join(list((rec.get("columns") or {}).keys())[:20])
        lines.append(f"{t}: {cols}")
    return "\n".join(lines)


def build_prompt(repo: Path, audit: Path, docs: list[Path]) -> str:
    class_decl = json.loads((audit / "upstream" / "class_declaration.json")
                            .read_text(encoding="utf-8"))
    parts = []
    for doc in docs:
        rel = doc.resolve().relative_to(repo.resolve()) if doc.is_relative_to(repo) else doc
        rows = rule_lines(doc)
        parts.append(f"## 文档 {rel}（规则候选行）")
        parts.extend(f"{i}: {s}" for i, s in rows)
    return ("\n".join(parts)
            + "\n\n## 相关表列名\n" + schema_summary(class_decl)
            + "\n\n## 封闭原语\n" + ", ".join(PRIMITIVES))


def parse_json(text: str) -> list[dict]:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("rules") or data.get("candidates") or []
    if not isinstance(data, list):
        raise ValueError("模型输出不是数组")
    return data


def validate_candidates(repo: Path, cands: list[dict]) -> tuple[list[dict], list[dict]]:
    valid, invalid = [], []
    for c in cands:
        citation = str(c.get("citation") or "")
        path_s, _, line_s = citation.rpartition(":")
        keywords = c.get("keywords") or []
        reason = ""
        if not path_s or not line_s.isdigit():
            reason = "引用格式非 文件:行号"
        else:
            p = repo / path_s
            if not p.exists():
                reason = f"引用文件不存在 {path_s}"
            else:
                lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
                idx = int(line_s)
                if not (1 <= idx <= len(lines)):
                    reason = "行号越界"
                else:
                    text = lines[idx - 1]
                    missing = [k for k in keywords if k not in text]
                    if missing:
                        reason = f"引用行缺关键词 {missing}"
        if reason:
            invalid.append({**c, "invalid_reason": reason})
        else:
            valid.append(c)
    return valid, invalid


def call_model(prompt: str) -> str:
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    key = os.environ.get("OPENAI_API_KEY")
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    if not key:
        raise SystemExit("未设置 OPENAI_API_KEY（可用 --dry-run 只看提示词）")
    body = {"model": model, "temperature": 0, "messages": [
        {"role": "system", "content": _SYSTEM},
        {"role": "user", "content": prompt}]}
    req = urllib.request.Request(base + "/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode())
    return data["choices"][0]["message"]["content"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--audit", required=True, type=Path)
    ap.add_argument("--docs", nargs="+", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--response", type=Path, help="离线：直接校验一份模型返回文本/JSON")
    args = ap.parse_args()

    prompt = build_prompt(args.repo, args.audit, args.docs)
    if args.dry_run:
        args.out.write_text(_SYSTEM + "\n\n" + prompt, encoding="utf-8")
        print(f"prompt chars={len(prompt)} -> {args.out}")
        return 0

    if args.response:
        raw = args.response.read_text(encoding="utf-8")
    else:
        raw = call_model(prompt)
    cands = parse_json(raw)
    valid, invalid = validate_candidates(args.repo, cands)
    result = {"valid": valid, "invalid": invalid,
              "counts": {"total": len(cands), "valid": len(valid), "invalid": len(invalid)}}
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(result["counts"], ensure_ascii=False))
    return 0 if valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
