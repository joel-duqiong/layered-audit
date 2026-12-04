"""XML 提取器的守卫 —— 老项目靠它才有判据，错了等于静默丢规则。

覆盖四类配置 + 两个诚实性要求：未解析的 ref 必须报出来，
动态 SQL 必须单列（不能把并集当成确定的表访问）。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
TOOL = _PILOT / "xml_extract.py"

SPRING = """<?xml version="1.0"?>
<beans xmlns="http://www.springframework.org/schema/beans">
  <bean id="svc" class="com.o.Svc"><property name="dao" ref="dao"/></bean>
  <bean id="dao" class="com.o.Dao"><property name="ss" ref="missing"/></bean>
</beans>
"""

MAPPER = """<?xml version="1.0"?>
<mapper namespace="com.o.Dao">
  <select id="one">SELECT * FROM `orders` WHERE id=#{id}</select>
  <insert id="ins">INSERT INTO orders (id) VALUES (#{id})</insert>
  <update id="upd">update orders set s=#{s} where id=#{id}</update>
  <delete id="del">delete from order_items where id=#{id}</delete>
  <select id="dyn"><if test="a">select * from archive_orders</if></select>
</mapper>
"""

STRUTS = """<?xml version="1.0"?>
<struts><package name="p" namespace="/order">
  <action name="list" class="com.o.Act" method="list"/>
</package></struts>
"""

WEBXML = """<?xml version="1.0"?>
<web-app>
  <servlet><servlet-name>core</servlet-name><servlet-class>com.o.Core</servlet-class></servlet>
  <servlet-mapping><servlet-name>core</servlet-name><url-pattern>*.do</url-pattern></servlet-mapping>
</web-app>
"""

IGNORED = """<?xml version="1.0"?>
<logback><appender class="x"/></logback>
"""


def _run(tmp: Path, files: dict[str, str]) -> tuple[int, dict]:
    for rel, txt in files.items():
        p = tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
    out = tmp / "out.json"
    r = subprocess.run([sys.executable, str(TOOL), str(tmp), "--out", str(out)],
                       capture_output=True, text=True, timeout=60)
    return r.returncode, json.loads(out.read_text(encoding="utf-8"))


def test_spring_bean_refs_become_wires_and_report_unresolved(tmp_path):
    _, rep = _run(tmp_path, {"cfg/applicationContext.xml": SPRING})
    wires = {(e["from"], e["to"]) for e in rep["edges"] if e["type"] == "WIRES"}
    assert ("com.o.Svc", "com.o.Dao") in wires
    assert rep["counts"]["unresolved_refs"] == 1, "指向不存在的 ref 必须报出来"
    assert any("missing" in u for u in rep["unresolved_refs"])


def test_mybatis_statement_types_and_tables(tmp_path):
    _, rep = _run(tmp_path, {"m/OrderMapper.xml": MAPPER})
    by_id = {}
    for e in rep["edges"]:
        by_id.setdefault(e["from"], set()).add((e["type"], e["to"]))
    assert ("READS", "table:orders") in by_id["com.o.Dao#one"]
    assert ("WRITES", "table:orders") in by_id["com.o.Dao#ins"]
    assert ("WRITES", "table:orders") in by_id["com.o.Dao#upd"]
    assert ("WRITES", "table:order_items") in by_id["com.o.Dao#del"]


def test_dynamic_sql_is_flagged_not_silently_unioned(tmp_path):
    _, rep = _run(tmp_path, {"m/OrderMapper.xml": MAPPER})
    assert rep["counts"]["dynamic_sql_statements"] == 1
    assert any("dyn" in d for d in rep["dynamic_sql"])


def test_struts_and_webxml_become_http_entries(tmp_path):
    _, rep = _run(tmp_path, {"s/struts.xml": STRUTS, "w/WEB-INF/web.xml": WEBXML})
    entries = {(e["from"], e["to"]) for e in rep["edges"] if e["type"] == "HTTP_ENTRY"}
    assert ("com.o.Act#list", "url:/order/list") in entries
    assert ("com.o.Core", "url:*.do") in entries


def test_unrelated_xml_is_ignored(tmp_path):
    code, rep = _run(tmp_path, {"cfg/logback.xml": IGNORED})
    assert code == 2, "没有任何配置边应返回 2（未查到），不是 0"
    assert rep["edges"] == []


def test_no_xml_repo_reports_incomplete(tmp_path):
    (tmp_path / "A.java").write_text("class A {}\n", encoding="utf-8")
    code, rep = _run(tmp_path, {})
    assert code == 2
    assert rep["edges"] == []


TX_SPRING = """<?xml version="1.0"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:tx="http://www.springframework.org/schema/tx"
       xmlns:aop="http://www.springframework.org/schema/aop">
  <bean id="svc" class="com.o.service.OrderServiceImpl"/>
  <tx:advice id="txAdvice">
    <tx:attributes>
      <tx:method name="add*" propagation="REQUIRED"/>
      <tx:method name="update*" propagation="REQUIRES_NEW"/>
      <tx:method name="delete*" propagation="REQUIRED"/>
    </tx:attributes>
  </tx:advice>
  <aop:config>
    <aop:pointcut id="svcOps" expression="execution(* com.o.service.*.*(..))"/>
    <aop:advisor advice-ref="txAdvice" pointcut-ref="svcOps"/>
  </aop:config>
</beans>
"""

TX_JAVA = "package com.o.service;\npublic class OrderServiceImpl {\n" \
          "  public void addOrder() {}\n  public void updateOrder() {}\n  public void findOrder() {}\n}\n"


def test_tx_advice_expands_to_concrete_methods(tmp_path):
    _, rep = _run(tmp_path, {
        "cfg/applicationContext.xml": TX_SPRING,
        "src/main/java/com/o/service/OrderServiceImpl.java": TX_JAVA,
    })
    tx = {e["from"]: e["to"] for e in rep["edges"] if e["type"] == "TRANSACTIONAL"}
    assert tx["com.o.service.OrderServiceImpl#addOrder"] == "tx:REQUIRED"
    assert tx["com.o.service.OrderServiceImpl#updateOrder"] == "tx:REQUIRES_NEW"
    assert "com.o.service.OrderServiceImpl#findOrder" not in tx, "未被切点/规则命中的方法不能凭空带上事务"
    assert rep["counts"]["transactional_methods"] == 2


def test_tx_unmatched_pattern_is_reported(tmp_path):
    # delete* 没有任何方法匹配 —— 必须报出来，不能静默丢规则
    _, rep = _run(tmp_path, {
        "cfg/applicationContext.xml": TX_SPRING,
        "src/main/java/com/o/service/OrderServiceImpl.java": TX_JAVA,
    })
    assert rep["counts"]["tx_unmatched_patterns"] == 1
    assert any("delete*" in u for u in rep["tx_unmatched"]), rep["tx_unmatched"]


def test_webxml_filter_order_emits_chain(tmp_path):
    rep_src = """<?xml version="1.0"?>
<web-app>
  <filter><filter-name>a</filter-name><filter-class>com.o.A</filter-class></filter>
  <filter><filter-name>b</filter-name><filter-class>com.o.B</filter-class></filter>
  <filter-mapping><filter-name>a</filter-name><url-pattern>/*</url-pattern></filter-mapping>
  <filter-mapping><filter-name>b</filter-name><url-pattern>/*</url-pattern></filter-mapping>
</web-app>
"""
    _, rep = _run(tmp_path, {"WEB-INF/web.xml": rep_src})
    chain = [(e["from"], e["to"]) for e in rep["edges"] if e["type"] == "FILTER_BEFORE"]
    assert chain == [("filter:com.o.A", "filter:com.o.B")], chain
    assert rep["counts"]["filter_chain"] == 2


COL_MAPPER = """<?xml version="1.0"?>
<mapper namespace="com.o.GoodsMapper">
  <insert id="insert" parameterType="com.o.entity.Goods">
    insert into tb_goods (goods_id, goods_name, price) values (#{goodsId}, #{goodsName}, #{price})
  </insert>
  <update id="updateStock">
    update tb_goods set stock = #{stock}, update_time = now() where goods_id = #{id}
  </update>
  <select id="selectById" resultType="com.o.entity.Goods">
    select goods_id, goods_name from tb_goods where goods_id = #{id}
  </select>
</mapper>
"""


def test_mybatis_statements_emit_field_edges_and_entity_table(tmp_path):
    """字段级判据在 MyBatis 项目上要靠列名连到实现；实体↔表取 parameterType/resultType。"""
    _, rep = _run(tmp_path, {"mapper/GoodsMapper.xml": COL_MAPPER})
    fields = {(e["from"], e["to"], e["type"]) for e in rep["edges"] if e["to"].startswith("field:")}
    assert ("com.o.GoodsMapper#insert", "field:tb_goods.goods_name", "WRITES") in fields
    assert ("com.o.GoodsMapper#updateStock", "field:tb_goods.stock", "WRITES") in fields
    assert ("com.o.GoodsMapper#selectById", "field:tb_goods.goods_name", "READS") in fields
    assert rep["entity_tables"] == {"tb_goods": ["Goods"]}


def test_multi_table_statement_does_not_guess_columns(tmp_path):
    sql = """<?xml version="1.0"?>
<mapper namespace="com.o.M">
  <select id="join">select a.id, b.name from a join b on a.id = b.a_id</select>
</mapper>
"""
    _, rep = _run(tmp_path, {"m/M.xml": sql})
    assert not [e for e in rep["edges"] if e["to"].startswith("field:")], "多表语句不猜列归属"
