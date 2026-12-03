"""把散文 PRD 转成**可评审的结构化规则表**（不自动确认、不猜语义）。

为什么不做「LLM 直接产出判据」：项目铁律是「模型只能出待验证线索，判定必须确定性」。
本工具只做确定性拆解：把句子按规则形态分类，能落封闭原语的就落，落不了的
显式标记「需人工拆解」。输出默认全部是「待确认」，人工把结论改成「一致」后才
会被 oracle_harvest 的确认表消费。

用法：
  python3 tools/prd_structurer.py --prd docs/PRD.md --out /tmp/prd_rules.md
  python3 tools/prd_structurer.py --prd a.md b.md --out /tmp/prd_rules.md --json /tmp/prd_rules.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

_RE_IDENT = re.compile(r"`([A-Za-z_]\w*)`")
_RE_CMP = re.compile(r"`?([A-Za-z_]\w*)`?\s*(>=|<=|>|<)\s*(-?\d+(?:\.\d+)?)")
_RE_ONLY = re.compile(r"`?([A-Za-z_]\w*)`?\s*(?:只能是|只能为|仅支持|仅允许)\s*(.+)$")
_RE_DEFAULT = re.compile(r"`?([A-Za-z_]\w*)`?[^。;；\n]{0,16}默认\s*(?:为|是)?\s*`?([A-Za-z0-9_.-]+)`?")
_RE_MAX = re.compile(r"`?([A-Za-z_]\w*)`?[^。;；\n]{0,16}最大\s*(\d+(?:\.\d+)?)")
_RE_MIN = re.compile(r"`?([A-Za-z_]\w*)`?[^。;；\n]{0,16}(?:最小|至少)\s*(\d+(?:\.\d+)?)")
_RE_REQUIRED = re.compile(r"`([A-Za-z_]\w*)`\s*(?:（|(?:\s*))(必填|不得为空|不能为空)")
_RE_UNIQUE = re.compile(r"`([A-Za-z_]\w*)`[^，。;；\n]{0,10}唯一")
_RE_EARS = re.compile(r"^(当|如果|若|一旦).{2,80}?(时|则|，)\s*[^。]*?[。；;]?$")
_RE_MUST = re.compile(r"必须|不得|不能|禁止|不允许|仅|只能|应确保|需要")
_RE_RULE_HINT = re.compile(r"必须|不得|不能|禁止|不允许|只能|仅|默认|最大|最小|至少|"
                           r"可为空|选填|非必填|唯一|必填|>=|应|当|如果|若|一旦")
_RE_VALUE_SPLIT = re.compile(r"[、,，/]|或者|或")


def _clean(s: str) -> str:
    return s.strip().strip("`").strip()


def _values(expr: str) -> list[str]:
    vals = []
    for part in _RE_VALUE_SPLIT.split(expr):
        v = _clean(part).strip("“”\"'")
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", v):
            vals.append(v)
    return vals


def extract_candidates(text: str, name: str) -> list[dict]:
    """逐行拆解。产出两类：可落原语的规则、需人工拆解的线索。"""
    out = []
    for idx, raw in enumerate(text.splitlines(), start=1):
        body = raw.strip()
        if not body.startswith(("-", "*")) and len(body) > 120:
            continue
        body = body.lstrip("-* ").strip()
        if not body or not _RE_RULE_HINT.search(body):
            continue
        ref = f"{name}:{idx}"
        rules: list[dict] = []

        m = _RE_CMP.search(body)
        if m:
            rules.append({"object": m.group(1), "kind": "range",
                          "assert": {"type": "field_cmp", "op": m.group(2),
                                     "value": float(m.group(3)) if "." in m.group(3) else int(m.group(3))}})
        m = _RE_ONLY.search(body)
        if m:
            vals = _values(m.group(2))
            if len(vals) >= 2:
                rules.append({"object": m.group(1), "kind": "enum",
                              "assert": {"type": "in", "value": vals}})
        m = _RE_DEFAULT.search(body)
        if m:
            rules.append({"object": m.group(1), "kind": "default",
                          "assert": {"type": "default", "value": _clean(m.group(2))}})
        m = _RE_MAX.search(body)
        if m:
            rules.append({"object": m.group(1), "kind": "max",
                          "assert": {"type": "field_cmp", "op": "<=",
                                     "value": float(m.group(2)) if "." in m.group(2) else int(m.group(2))}})
        m = _RE_MIN.search(body)
        if m:
            rules.append({"object": m.group(1), "kind": "min",
                          "assert": {"type": "field_cmp", "op": ">=",
                                     "value": float(m.group(2)) if "." in m.group(2) else int(m.group(2))}})
        m = _RE_REQUIRED.search(body)
        if m:
            rules.append({"object": m.group(1), "kind": "required",
                          "assert": {"type": "not_null"}})
        m = _RE_UNIQUE.search(body)
        if m:
            rules.append({"object": m.group(1), "kind": "unique",
                          "assert": {"type": "unique"}})

        if rules:
            for n, r in enumerate(rules, start=1):
                out.append({"id": f"prd:{name}:{idx}.{n}", "source": ref, "text": body,
                            "rule": r, "status": "待确认",
                            "ears_hint": _ears_hint(body)})
        elif _RE_EARS.match(body) or _RE_MUST.search(body):
            out.append({"id": f"prd:{name}:{idx}", "source": ref, "text": body,
                        "rule": None, "status": "需人工拆解",
                        "ears_hint": _ears_hint(body)})
    return out


def _ears_hint(body: str) -> str:
    if re.match(r"^(当|一旦)", body):
        return "WHEN 事件 THEN 系统 SHALL 响应"
    if re.match(r"^(如果|若)", body):
        return "IF 条件 THEN 系统 SHALL 响应"
    if "同时" in body or "并且" in body or "且" in body:
        return "WHEN 事件 AND 条件 THEN 系统 SHALL 响应"
    if "期间" in body or "时始终" in body:
        return "WHILE 状态 THE 系统 SHALL 响应"
    return "THE 系统 SHALL 响应（或 WHEN/IF 补触发条件）"


def render_md(cands: list[dict]) -> str:
    ok = [c for c in cands if c["rule"]]
    manual = [c for c in cands if not c["rule"]]
    lines = ["# PRD 结构化规则表（自动拆解，默认未确认）", "",
             "> 本文件由 tools/prd_structurer.py 生成。**待确认的规则不会被审计采信**。",
             "> 人工评审后：把要采信的行的「结论」改为 `一致`，并移到「## 已确认规则」小节；",
             "> 然后以 `--docs 本文件` 传给 audit_entry。", "",
             f"自动拆解 {len(ok)} 条；需人工拆解 {len(manual)} 条。", "",
             "## 自动拆解（待确认）", "",
             "| 规则 | 对象 | 断言 | 取值 | 来源 | 结论 |",
             "|---|---|---|---|---|---|"]
    for c in ok:
        r = c["rule"]; a = r["assert"]
        val = a.get("value")
        if isinstance(val, list):
            val = "/".join(map(str, val))
        elif r["kind"] == "range" or r["kind"] == "max" or r["kind"] == "min":
            val = f"{a.get('op')} {a.get('value')}".strip() if a.get("op") else val
        lines.append(f"| {c['id']} | {r['object']} | {a['type']} | {val or ''} | {c['source']} | 待确认 |")
    lines += ["", "## 需人工拆解（散文/EARS）", "",
              "| 原文 | 建议句式 | 来源 | 结论 |", "|---|---|---|---|"]
    for c in manual:
        text = c["text"].replace("|", "\\|")[:160]
        lines.append(f"| {text} | {c['ears_hint']} | {c['source']} | 待拆解 |")
    lines += ["", "## 已确认规则", "",
              "| 规则 | 对象 | 断言 | 取值 | 来源 | 结论 |",
              "|---|---|---|---|---|---|", ""]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="散文 PRD → 结构化规则表（默认未确认）")
    ap.add_argument("--prd", nargs="+", required=True)
    ap.add_argument("--out", required=True, help="输出 Markdown（人评审；确认后可喂给审计）")
    ap.add_argument("--json", help="输出机器可读候选")
    args = ap.parse_args()
    cands: list[dict] = []
    for p in map(Path, args.prd):
        cands.extend(extract_candidates(p.read_text(encoding="utf-8", errors="replace"), p.name))
    Path(args.out).write_text(render_md(cands), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(cands, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for c in cands if c["rule"])
    print(f"候选 {len(cands)} 条 | 可自动拆解 {ok} | 需人工 {len(cands) - ok} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
