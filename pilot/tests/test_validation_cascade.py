"""校验级联守卫 —— @Validated 与 @Valid 等价，只认一个会整类漏掉。

实测 eladmin：控制器全用 @Validated，validation_entry_cells 因此为 0，
capability 卡在 17/99。接受 @Validated 后升到 53/99。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

import capability_map as cm  # noqa: E402

DTO = """package d;
public class Dto {
    @NotBlank
    private String name;
}
"""

CONTROLLER = """package d;
public class C {
    public void create(%MARKER% @RequestBody Dto d) { }
}
"""


def _index(tmp_path: Path, marker: str) -> list[dict]:
    (tmp_path / "Dto.java").write_text(DTO, encoding="utf-8")
    (tmp_path / "C.java").write_text(CONTROLLER.replace("%MARKER%", marker), encoding="utf-8")
    scans = [cm.scan_java(p, p.name) for p in sorted(tmp_path.glob("*.java"))]
    return cm.validation_index(scans)


def test_valid_is_accepted(tmp_path):
    idx = _index(tmp_path, "@Valid")
    assert idx, "经典 @Valid 入口必须能级联"
    assert idx[0]["param"] == "d"


def test_validated_is_accepted_too(tmp_path):
    idx = _index(tmp_path, "@Validated")
    assert idx, "@Validated 是 Spring 变体，必须与 @Valid 同等看待"


def test_plain_param_is_not_a_validation_entry(tmp_path):
    idx = _index(tmp_path, "")
    assert idx == [], "没有校验注解就不许凭空造级联入口"
