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
