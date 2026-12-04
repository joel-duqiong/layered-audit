"""陌生项目暴露的三处硬编码 —— MySQL 反引号、MyBatis Mapper、SQL 位置。

newbee-mall（MyBatis + Spring Boot 2）实测：
  · `CREATE TABLE `tb_x`` 反引号让 DDL 解析整份归零 → oracle 0/0
  · DAO 叫 `*Mapper`（不是 *Repository）→ REPO_OP 0
  · schema 放在 src/main/resources 根，不在 migration/sql 目录 → 发现不到
"""

from __future__ import annotations

import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PILOT))
sys.path.insert(0, str(_PILOT / "engine"))

import audit_entry as ae  # noqa: E402
import oracle_harvest as oh  # noqa: E402
import relation_net as rn  # noqa: E402

MYSQL_DUMP = """
CREATE TABLE `tb_order` (
  `order_id` bigint(20) NOT NULL AUTO_INCREMENT,
  `user_id` bigint(20) NOT NULL,
  `remark` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`order_id`),
  KEY `idx_user` (`user_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""


def test_mysql_dump_yields_ddl_oracles(tmp_path):
    p = tmp_path / "schema.sql"
    p.write_text(MYSQL_DUMP, encoding="utf-8")
    oracles = oh.harvest_ddl([p])
    ids = {o["id"] for o in oracles}
    assert any("order_id" in i and "not_null" in i for i in ids), ids
    assert not any(i.endswith("KEY.not_null") for i in ids), "KEY 行不是列"


def test_mybatis_mapper_interface_is_a_repository():
    assert rn._classify("NewBeeMallOrderMapper", "interface") == "REPO_OP"
    assert rn._classify("AdminUserDao", "interface") == "REPO_OP"
    # MapStruct 之类的 DTO 转换器是类，不是数据访问层
    assert rn._classify("OrderMapper", "class") == "COMPONENT"


def test_sql_under_src_main_resources_is_discovered(tmp_path):
    repo = tmp_path / "repo"
    sql = repo / "src/main/resources/newbee_mall_schema.sql"
    sql.parent.mkdir(parents=True)
    sql.write_text(MYSQL_DUMP, encoding="utf-8")
    d = ae.discover(repo)
    assert sql in d["migrations"], d["migrations"]
