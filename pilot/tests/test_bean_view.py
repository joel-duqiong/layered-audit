"""Bean 装配守卫 —— 补的是调用图看不见的那条边：谁创建、谁使用。

关键纪律：无消费者 ≠ 死代码。OpenAPI 这类 Bean 由框架消费，
用 ApplicationContext 按名查找的也看不见。所以只能报「无消费者」，不能报「可删」。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
TOOL = _PILOT / "bean_view.py"

BEAN = "org.springframework.context.annotation.Bean"
CONF = "org.springframework.context.annotation.Configuration"


def _run(tmp: Path, fns: list[dict]) -> dict:
    (tmp / "fn_declaration.json").write_text(json.dumps({"functions": fns}), encoding="utf-8")
    out = tmp / "bv.json"
    r = subprocess.run([sys.executable, str(TOOL), "--pilot", str(tmp),
                        "--out-json", str(out), "--out-md", str(tmp / "bv.md")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(out.read_text(encoding="utf-8"))


def test_producer_and_two_kinds_of_consumer(tmp_path):
    rep = _run(tmp_path, [
        {"class": "c.Cfg", "method": "api", "returns": "x.Api", "params": [],
         "annotations": [{"type": BEAN}, {"type": CONF}]},
        {"class": "s.S", "method": "use", "returns": "void", "params": ["x.Api"],
         "internal_calls": []},
        {"class": "s.T", "method": "go", "returns": "void", "params": [],
         "internal_calls": ["x.Api.ping"]},
    ])
    assert rep["counts"]["beans"] == 1
    cons = rep["beans"][0]["consumers"]
    assert {c["unit"] for c in cons} == {"s.S#use", "s.T#go"}
    assert rep["counts"]["beans_without_consumer"] == 0
    assert "c.Cfg" in rep["config_classes"]


def test_bean_without_consumer_is_reported_not_deleted(tmp_path):
    rep = _run(tmp_path, [
        {"class": "c.Cfg", "method": "lonely", "returns": "x.Lonely", "params": [],
         "annotations": [{"type": BEAN}]},
    ])
    assert rep["counts"]["beans_without_consumer"] == 1
    note = rep["beans"][0]["note"]
    assert "框架" in note and "运行期" in note
    assert "可删" not in json.dumps(rep, ensure_ascii=False)


def test_producer_does_not_count_as_its_own_consumer(tmp_path):
    rep = _run(tmp_path, [
        {"class": "c.Cfg", "method": "api", "returns": "x.Api", "params": [],
         "annotations": [{"type": BEAN}], "internal_calls": ["x.Api.self"]},
    ])
    assert rep["beans"][0]["consumers"] == []


def test_field_wiring_is_scanned_and_kinded(tmp_path):
    src = tmp_path / "src"
    (src / "d").mkdir(parents=True)
    (src / "d" / "OrderController.java").write_text(
        "package d;\npublic class OrderController {\n"
        "  private final OrderService orderService;\n  private String name;\n}\n",
        encoding="utf-8")
    (src / "d" / "OrderService.java").write_text(
        "package d;\npublic class OrderService { private final OrderRepository repo; }\n",
        encoding="utf-8")
    (tmp_path / "fn_declaration.json").write_text('{"functions": []}', encoding="utf-8")
    (tmp_path / "relation_net.json").write_text(json.dumps({"nodes": {
        "d.OrderService#a": {"type": "SVC_OP", "simple": "OrderService"},
        "d.OrderRepository#b": {"type": "REPO_OP", "simple": "OrderRepository"},
    }}), encoding="utf-8")

    out = tmp_path / "bv.json"
    r = subprocess.run([sys.executable, str(TOOL), "--pilot", str(tmp_path),
                        "--source-root", str(src), "--out-json", str(out),
                        "--out-md", str(tmp_path / "bv.md")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    rep = json.loads(out.read_text(encoding="utf-8"))
    wiring = {w["class"]: {f["type"]: f.get("kind") for f in w["fields"]} for w in rep["wiring"]}
    assert wiring["d.OrderController"]["OrderService"] == "SVC_OP"
    assert "String" not in wiring["d.OrderController"], "JDK 类型不该算依赖"
    assert wiring["d.OrderService"]["OrderRepository"] == "REPO_OP"


def test_constructor_injection_is_captured_from_source(tmp_path):
    # 有些写法不留字段（或用了 Lombok），只能从构造器参数看出来
    src = tmp_path / "src"
    (src / "d").mkdir(parents=True)
    (src / "d" / "Svc.java").write_text(
        "package d;\npublic class Svc {\n"
        "  public Svc(Repo repo, @Nullable Other other) { this.repo = repo; }\n}\n",
        encoding="utf-8")
    (tmp_path / "fn_declaration.json").write_text('{"functions": []}', encoding="utf-8")

    out = tmp_path / "bv.json"
    r = subprocess.run([sys.executable, str(TOOL), "--pilot", str(tmp_path),
                        "--source-root", str(src), "--out-json", str(out),
                        "--out-md", str(tmp_path / "bv.md")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    rep = json.loads(out.read_text(encoding="utf-8"))
    fields = {f["type"]: f["basis"] for f in rep["wiring"][0]["fields"]}
    assert fields == {"Repo": "构造器注入", "Other": "构造器注入"}, fields
