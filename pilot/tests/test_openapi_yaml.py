"""OpenAPI 契约格式守卫 —— YAML 契约曾让整条图支柱崩掉。

实测故障链（2026-12-02）：
  audit_entry 把仓库里的 openapi.yaml **原样复制**成 upstream/openapi.json
  → relation_net 按 JSON 读 → JSONDecodeError → 图支柱 rc=1
  → capability / architecture / emergence 全部 INCOMPLETE

三处都要守：采集器读原件、入口归一化、下游读归一化产物。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PILOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PILOT / "engine"))

import audit_entry as ae  # noqa: E402
import oracle_harvest as oh  # noqa: E402

YAML_SPEC = """openapi: 3.0.3
info:
  title: Demo
paths:
  /api/orders:
    get:
      parameters:
        - name: page
          in: query
components:
  schemas:
    CreateOrderRequest:
      required: [customerName]
      properties:
        customerName:
          type: string
"""


def test_json_spec_is_passthrough():
    doc, fmt, err = ae.normalize_openapi('{"openapi": "3.0.0", "paths": {}}')
    assert err is None and fmt == "json"
    assert doc["openapi"] == "3.0.0"


def test_yaml_spec_is_normalized_to_dict():
    pytest.importorskip("yaml")
    doc, fmt, err = ae.normalize_openapi(YAML_SPEC)
    assert err is None, err
    assert fmt == "yaml"
    assert "/api/orders" in doc["paths"]
    assert doc["components"]["schemas"]["CreateOrderRequest"]["required"] == ["customerName"]


def test_unparsable_spec_reports_error_not_crash():
    doc, fmt, err = ae.normalize_openapi("<<<not a spec>>>")
    assert doc == {}
    assert err, "无法解析必须给出明确错误，不能静默当空"


def test_harvester_reads_yaml_spec(tmp_path):
    pytest.importorskip("yaml")
    p = tmp_path / "openapi.yaml"
    p.write_text(YAML_SPEC, encoding="utf-8")
    oracles = oh.harvest_openapi(p)
    ids = {o["id"] for o in oracles}
    assert any("customerName" in i for i in ids), ids
    # 路径参数也要能被读到（openapi_parameter_names 走同一加载器）
    assert "page" in oh.openapi_parameter_names(p)


def test_harvester_reports_clear_error_for_broken_yaml(tmp_path):
    p = tmp_path / "openapi.yaml"
    p.write_text("openapi: [unclosed", encoding="utf-8")
    with pytest.raises(ValueError):
        oh.harvest_openapi(p)
    assert oh.openapi_parameter_names(p) == set(), "参数名读取失败应返回空集，不再二次崩溃"
