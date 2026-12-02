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
