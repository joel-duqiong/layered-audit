"""A1/A3 工具链守卫：变量替换、断言取值、模型输出解析与引用校验。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(_TOOLS))

import flow_runner as fr  # noqa: E402
import llm_extract as le  # noqa: E402


def test_flow_subst_and_get_path():
    v = {"STORE": 1, "orderId": 9, "uuid": "abc"}
    assert fr.subst({"storeId": "{{STORE}}", "id": "{{orderId}}"}, v) == {
        "storeId": 1, "id": 9}
    assert fr.get_path({"data": {"list": [{"id": 7}]}}, "data.list.0.id") == 7
    assert fr.get_path({"data": {}}, "data.missing") is None


def test_flow_runner_executes_against_local_stub(tmp_path):
    # 用极小 HTTP stub 验证执行/断言/提取，不依赖被测项目
    import http.server
    import threading

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.path == "/login":
                body = {"code": 0, "data": {"token": "t0k"}}
            elif self.path == "/order":
                auth = self.headers.get("Authorization")
                body = {"code": 0 if auth == "Bearer t0k" else 401,
                        "data": {"id": 12, "status": "paid"}}
            else:
                body = {"code": 404}
            raw = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    spec = {
        "base": base,
        "auth": [{"name": "u", "method": "POST", "path": "/login",
                  "extract": {"token": "data.token"}}],
        "steps": [{"name": "order", "role": "u", "method": "POST", "path": "/order",
                   "body": {}, "expect": {"code": 0, "data.status": "paid"},
                   "extract": {"orderId": "data.id"}}],
    }
    p = tmp_path / "spec.json"
    p.write_text(json.dumps(spec), encoding="utf-8")
    out = tmp_path / "evidence.json"
    assert fr.main.__globals__["_VAR"]  # noqa: SLF001
    import subprocess
    r = subprocess.run([sys.executable, str(_TOOLS / "flow_runner.py"),
                        "--spec", str(p), "--out", str(out)],
                       capture_output=True, text=True)
    srv.shutdown()
    assert r.returncode == 0, r.stdout + r.stderr
    ev = json.loads(out.read_text())
    assert ev["ok"] and ev["vars"]["orderId"] == 12


def test_llm_parse_and_citation_validation(tmp_path):
    doc = tmp_path / "docs"
    doc.mkdir()
    (doc / "prd.md").write_text("1: 金额字段：统一 decimal(10,2)\n", encoding="utf-8")
    cands = le.parse_json('[{"rule":"x","citation":"docs/prd.md:1","keywords":["金额字段"]}]')
    assert cands[0]["rule"] == "x"
    valid, invalid = le.validate_candidates(tmp_path, cands + [
        {"rule": "fake", "citation": "docs/prd.md:99", "keywords": ["金额字段"]},
        {"rule": "fake2", "citation": "docs/prd.md:1", "keywords": ["不存在的词"]},
    ])
    assert len(valid) == 1 and len(invalid) == 2
