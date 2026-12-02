"""实体列解析守卫 —— 这一处错了，表结构就是残缺的，而且不会报错。

实测缺陷（2026-12-02）：
  · 带初始化值的字段（`private Boolean useFinalPrice = false;`）被丢
  · 裸 `@Column`（无括号）被丢
  · 父类 @MappedSuperclass 的列不合并（created_at / updated_at 丢失）
修复前 24/59 列，修复后 51/59 —— 丢的正是软删列与金额列。
"""

from __future__ import annotations

import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PILOT))

import class_static as cs  # noqa: E402


def _write(root: Path, rel: str, txt: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(txt, encoding="utf-8")


def test_columns_with_initializers_and_bare_column_are_kept(tmp_path, monkeypatch):
    ent = tmp_path / "entity"
    _write(ent, "Order.java", """
package e;
@Entity
@Table(name = "orders")
public class Order {
    @Column(name = "use_final_price", nullable = false)
    private Boolean useFinalPrice = false;
    @Column(name = "deposit_cent", nullable = false)
    private Long depositCent = 0L;
    @Column
    private String remark;
    @Column(name = "status")
    public String status;
}
""")
    monkeypatch.setattr(cs, "ENT", str(ent))
    monkeypatch.setattr(cs, "MIG", str(tmp_path / "nomig"))
    out = cs.parse_entities()
    cols = {c["column"] for c in out["Order"]["columns"]}
    assert {"use_final_price", "deposit_cent", "remark", "status"} <= cols, cols


def test_mapped_superclass_columns_are_merged(tmp_path, monkeypatch):
    ent = tmp_path / "entity"
    _write(ent, "BaseEntity.java", """
package e;
@MappedSuperclass
public abstract class BaseEntity {
    @Column(name = "created_at", nullable = false)
    private java.time.OffsetDateTime createdAt;
    @Column(name = "updated_at", nullable = false)
    private java.time.OffsetDateTime updatedAt;
}
""")
    _write(ent, "Order.java", """
package e;
@Entity
@Table(name = "orders")
public class Order extends BaseEntity {
    @Column(name = "status")
    private String status;
}
""")
    monkeypatch.setattr(cs, "ENT", str(ent))
    monkeypatch.setattr(cs, "MIG", str(tmp_path / "nomig"))
    out = cs.parse_entities()
    cols = [c["column"] for c in out["Order"]["columns"]]
    assert "created_at" in cols and "updated_at" in cols, cols
    assert out["Order"].get("columns_from_parent") == ["created_at", "updated_at"]
    assert out["Order"]["extends_mapped_superclass"] is True
    # 父类本身不是表，但允许作为实体条目存在（下游按 mapped_superclass 过滤）
    assert out["BaseEntity"]["mapped_superclass"] is True


def test_plain_annotation_with_similar_name_is_not_mistaken(tmp_path, monkeypatch):
    # @ColumnDefault 不能被当成 @Column
    ent = tmp_path / "entity"
    _write(ent, "T.java", """
package e;
@Entity
@Table(name = "t")
public class T {
    @ColumnDefault("0")
    private Integer x;
    @Column(name = "y")
    private Integer y;
}
""")
    monkeypatch.setattr(cs, "ENT", str(ent))
    monkeypatch.setattr(cs, "MIG", str(tmp_path / "nomig"))
    out = cs.parse_entities()
    cols = {c["column"] for c in out["T"]["columns"]}
    assert cols == {"y"}, cols


def test_mysql_dump_with_backticks_and_table_options(tmp_path, monkeypatch):
    mig = tmp_path / "sql"
    _write(mig, "dump.sql", """
CREATE TABLE `user` (
  `id` bigint(20) NOT NULL AUTO_INCREMENT,
  `name` varchar(64) NOT NULL,
  `email` varchar(128) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_user_name` (`name`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COMMENT='用户';
""")
    monkeypatch.setattr(cs, "MIG", str(mig))
    tables, _indexes = cs.parse_ddl()
    assert "user" in tables, tables
    cols = tables["user"]["columns"]
    assert {"id", "name", "email"} <= set(cols), cols
    assert cols["name"]["not_null"] is True
    assert "PRIMARY" not in cols, "独立的 PRIMARY KEY 行不该被当成列"


def test_quartz_style_create_table(tmp_path, monkeypatch):
    """Quartz 的建表以 `...))` + 换行 + `engine=innodb;` 结尾 ——
    结束括号和 PRIMARY KEY 同行，正则切不动，整份 quartz.sql 曾归零。"""
    mig = tmp_path / "sql"
    _write(mig, "quartz.sql", """
create table qrtz_job_details(
sched_name varchar(120) not null,
job_name varchar(200) not null,
primary key (sched_name, job_name))
engine=innodb;
""")
    monkeypatch.setattr(cs, "MIG", str(mig))
    tables, _ = cs.parse_ddl()
    assert "qrtz_job_details" in tables, tables
    cols = tables["qrtz_job_details"]["columns"]
    assert cols["sched_name"]["not_null"] is True
    assert "PRIMARY" not in cols
