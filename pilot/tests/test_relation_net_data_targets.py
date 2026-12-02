"""数据目标守卫 —— SQL 落到表、非 SQL 落到存储。

两个实测教训：
  1. 只把「分层匹配的类」当节点，RedisUtils 这类工具类的写会被静默丢掉
     → 有数据访问事件的单元必须进图（补为 COMPONENT）。
  2. 非 SQL 家族没有「表」，硬塞 table: 是造假 → 单独用 store:<family> + MUTATES。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

import relation_net as rn  # noqa: E402


def _net() -> dict:
    return {
        "nodes": {"a.Svc#do": {"id": "a.Svc#do", "type": "SVC_OP"},
                  "table:orders": {"id": "table:orders", "type": "TABLE"}},
        "edges": [],
        "counts": {},
    }


def _write(base: Path, name: str, doc: dict) -> None:
    (base / name).write_text(json.dumps(doc), encoding="utf-8")


def test_sql_text_links_units_to_tables(tmp_path):
    net = _net()
    _write(tmp_path, "sql_usage.json", {"units": {
        "a.Svc#do": [{"access": "write", "tables": ["orders"], "text": "update orders set x=1"}],
    }})
    rn._enrich_data_targets(net, tmp_path)
    edge = [e for e in net["edges"] if e["type"] == "WRITES"][0]
    assert (edge["from"], edge["to"]) == ("a.Svc#do", "table:orders")
    assert edge["evidence"] == "sql-text"


def test_unknown_table_is_not_invented(tmp_path):
    net = _net()
    _write(tmp_path, "sql_usage.json", {"units": {
        "a.Svc#do": [{"access": "write", "tables": ["ghost"], "text": "update ghost set x=1"}],
    }})
    rn._enrich_data_targets(net, tmp_path)
    assert not [e for e in net["edges"] if e["type"] == "WRITES"], "表不在图里就不许造边"


def test_non_sql_store_node_and_mutates_edge(tmp_path):
    net = _net()
    _write(tmp_path, "data_access.json", {"units": {
        "a.Svc#do": [{"family": "redis", "access": "write", "class": "RedisTemplate", "method": "delete"}],
    }})
    rn._enrich_data_targets(net, tmp_path)
    assert net["nodes"]["store:redis"]["type"] == "STORE"
    e = [x for x in net["edges"] if x["type"] == "MUTATES"][0]
    assert (e["from"], e["to"]) == ("a.Svc#do", "store:redis")


def test_unit_with_data_access_is_added_even_if_unclassified(tmp_path):
    """RedisUtils 这类工具类不匹配任何分层后缀，但确实在改 Redis。"""
    net = _net()
    _write(tmp_path, "data_access.json", {"units": {
        "a.RedisUtils#del": [{"family": "redis", "access": "write", "class": "RedisTemplate", "method": "delete"}],
    }})
    rn._enrich_data_targets(net, tmp_path)
    assert net["nodes"]["a.RedisUtils#del"]["type"] == "COMPONENT"
    assert net["data_targets"]["added_nodes"] == 1


def test_external_peer_nodes_and_calls_out(tmp_path):
    net = _net()
    _write(tmp_path, "external_calls.json", {"units": {
        "a.Svc#do": [{"family": "ssh", "protocol": "tcp", "class": "ExecuteShellUtil",
                      "method": "execute", "evidence": "framework_contract"}],
        "a.Svc#pay": [{"family": "http", "protocol": "tcp", "class": "RestTemplate",
                       "method": "exchange", "evidence": "framework_contract",
                       "destination": "api.example.com"}],
    }})
    rn._enrich_external_peers(net, tmp_path)
    assert net["nodes"]["peer:ssh:*"]["type"] == "PEER"
    assert net["nodes"]["peer:http:api.example.com"]["protocol"] == "tcp"
    edges = {(e["from"], e["to"]) for e in net["edges"] if e["type"] == "CALLS_OUT"}
    assert ("a.Svc#do", "peer:ssh:*") in edges
    assert ("a.Svc#pay", "peer:http:api.example.com") in edges
