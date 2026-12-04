"""通用流程执行器：把「候选流程 spec」变成真探针（A3 的执行端）。

spec（JSON）：
{
  "base": "http://127.0.0.1:18080",
  "vars": {"USER": "...", "PASSWORD": "...", "STORE": 1},
  "auth": [
    {"name": "user", "method": "POST", "path": "/api/open/auth/user/login/password",
     "body": {"account": "{{USER}}", "password": "{{PASSWORD}}"},
     "extract": {"userToken": "data.token"}}
  ],
  "steps": [
    {"name": "preview", "role": "user", "method": "POST",
     "path": "/api/app/trade/checkout/preview", "body": {...},
     "expect": {"code": 0, "data.payableAmount": 43.8},
     "extract": {"orderId": "data.id"}}
  ]
}

- `{{var}}` 在 path/body 中替换；内置 `{{uuid}}`。
- `role` 取 auth 里同名 token（多个 auth 可同时存在）。
- `extract` 支持点路径（data.list.0.id）。
- `expect` 键为点路径，值是期望值；`http` 可断言状态码。
- 任一断言失败 → 非零退出，证据全量落盘。
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.error
import urllib.request
import uuid
from pathlib import Path

_VAR = re.compile(r"\{\{(\w+)\}\}")


def get_path(obj, dotted: str):
    cur = obj
    for part in dotted.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def subst(value, variables):
    if isinstance(value, str):
        one = _VAR.fullmatch(value)  # 整串就是一个变量 → 保留原类型（数字/布尔）
        if one and one.group(1) in variables:
            return variables[one.group(1)]
        return _VAR.sub(lambda m: str(variables.get(m.group(1), m.group(0))), value)
    if isinstance(value, list):
        return [subst(v, variables) for v in value]
    if isinstance(value, dict):
        return {k: subst(v, variables) for k, v in value.items()}
    return value


def call(base, method, path, token=None, body=None):
    req = urllib.request.Request(base + path, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data, timeout=20) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--var", action="append", default=[], help="覆盖变量 k=v，可多次")
    args = ap.parse_args()

    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    variables = {k: str(v) for k, v in (spec.get("vars") or {}).items()}
    variables["uuid"] = uuid.uuid4().hex[:10]
    for kv in args.var:
        k, _, v = kv.partition("=")
        variables[k] = v

    base = spec["base"]
    tokens = {}
    evidence = {"ok": True, "failures": [], "steps": []}

    for a in spec.get("auth") or []:
        body = subst(a.get("body") or {}, variables)
        status, resp = call(base, a.get("method", "POST"), a["path"], None, body)
        token = None
        for _var, dotted in (a.get("extract") or {"token": "data.token"}).items():
            token = get_path(resp, dotted)
            break
        ok = status == 200 and bool(token)
        evidence["steps"].append({"step": f"auth:{a['name']}", "http": status,
                                  "code": resp.get("code"), "ok": ok})
        if not ok:
            evidence["ok"] = False
            evidence["failures"].append(f"auth:{a['name']} 失败 {status} {resp}")
        else:
            tokens[a["name"]] = token

    for s in spec.get("steps") or []:
        variables["uuid"] = uuid.uuid4().hex[:10]  # 每个步骤独立幂等键
        path = subst(s["path"], variables)
        body = subst(s.get("body"), variables) if s.get("body") is not None else None
        status, resp = call(base, s.get("method", "GET"), path,
                            tokens.get(s.get("role", "")), body)
        record = {"step": s["name"], "http": status, "code": resp.get("code"),
                  "message": resp.get("message")}
        ok = True
        expect = s.get("expect") or {}
        if "http" in expect and expect["http"] != status:
            ok = False
            record["http_expect"] = expect["http"]
        for key, want in expect.items():
            if key == "http":
                continue
            got = get_path(resp, key)
            record[key] = got
            if got != want:
                ok = False
                record[f"{key}_expect"] = want
        for var, dotted in (s.get("extract") or {}).items():
            variables[var] = get_path(resp, dotted)
            record[f"extract:{var}"] = variables[var]
        record["ok"] = ok
        evidence["steps"].append(record)
        if not ok:
            evidence["ok"] = False
            evidence["failures"].append(f"{s['name']} 断言失败: {record}")

    evidence["vars"] = {k: v for k, v in variables.items() if k not in ("PASSWORD",)}
    args.out.write_text(json.dumps(evidence, ensure_ascii=False, indent=1), encoding="utf-8")
    for st in evidence["steps"]:
        print(f"{st['step']:24} http={st['http']} code={st['code']} ok={st['ok']}")
    print("PASS" if evidence["ok"] else "FAIL: " + "; ".join(evidence["failures"]))
    return 0 if evidence["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
