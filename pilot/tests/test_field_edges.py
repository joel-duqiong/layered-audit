"""字段级 SQL 边的索引守卫 —— MyBatis 的列必须能进 writes/reads 索引。

否则 DDL 判据（tb_goods.goods_name 非空）永远连不到 GoodsMapper#insert。
实测 newbee-mall：补上后 capability 0/152 → 148/152。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

import capability_map as cm  # noqa: E402


def _net(etype: str) -> dict:
    return {
        "nodes": {"field:tb_goods.goods_name": {
            "type": "ENTITY_FIELD", "entity": "Goods", "field": "goods_name",
            "table": "tb_goods"}},
        "edges": [{"from": "com.o.GoodsMapper#op", "to": "field:tb_goods.goods_name",
                   "type": etype}],
    }


def test_field_write_edge_lands_in_writes():
    idx = cm._access_index(_net("WRITES"))
    assert "com.o.GoodsMapper#op" in idx["writes"][("Goods", "goodsName")]


def test_field_read_edge_lands_in_reads():
    idx = cm._access_index(_net("READS"))
    assert "com.o.GoodsMapper#op" in idx["reads"][("Goods", "goodsName")]


def test_entity_name_comes_from_node_not_id_prefix():
    """节点 id 的前缀是表名，实体名必须取节点属性（XML 的 parameterType 已回填）。"""
    idx = cm._access_index(_net("WRITES"))
    assert ("tb_goods", "goodsName") not in idx["writes"]
