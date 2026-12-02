"""生态约定表守卫 —— 常见栈要提前铺进去，而不是坏了再补。

原则：宁可多收（误判为某层），不可漏收（整层归零）。
误收由覆盖自检暴露；漏收是静默失效。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

import conventions as cv  # noqa: E402


def test_registry_loads_and_covers_mainstream_naming():
    for name in ("OrderController", "OrderResource", "OrderEndpoint",
                 "OrderServiceImpl", "OrderManager", "OrderFacade", "OrderBiz",
                 "OrderRepositoryImpl", "OrderStore", "OrderGateway"):
        assert cv.layer_of(name) is not None, name


def test_mybatis_mapper_only_counts_as_interface():
    assert cv.layer_of("OrderMapper", "interface") == "REPO_OP"
    assert cv.layer_of("OrderDao", "interface") == "REPO_OP"
    # MapStruct 之类的类转换器不能被当成数据层
    assert cv.layer_of("OrderMapper", "class") != "REPO_OP"


def test_unknown_name_is_none_not_guessed():
    assert cv.layer_of("Foo", "class") is None
    assert cv.layer_of("Order", "class") is None


def test_missing_registry_falls_back_instead_of_crashing(tmp_path):
    missing = tmp_path / "nope.json"
    assert cv.load(str(missing))["layers"]["service"]
    assert cv.layer_of("OrderServiceImpl", None, str(missing)) == "SVC_OP"
