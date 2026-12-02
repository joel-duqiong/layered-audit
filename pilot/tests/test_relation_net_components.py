"""组件分类守卫 —— config 包曾经整体消失，启动任务与过滤器完全看不见。

按类名后缀认角色是**有意为之的近似**：它不完美，但比「只认 Controller/Service/Repository、
其余全丢」安全得多。丢掉的代价是盲区，多收的代价是 `component_unresolved`（不可判定）。
两害相权，后者可接受。
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))

import relation_net as rn  # noqa: E402


def test_component_roles_are_not_dropped():
    for name in ("SeedAssetInitializer", "TraceIdFilter", "ApiResponseAdvice",
                 "GlobalExceptionHandler", "OpenApiConfig", "WebConfig",
                 "PackageMapper", "BanquetApplication", "OrderJob", "SmsListener"):
        assert rn._classify(name) == "COMPONENT", name


def test_three_core_roles_still_win():
    assert rn._classify("CategoryController") == "HTTP_ENTRY"
    assert rn._classify("OrderService") == "SVC_OP"
    assert rn._classify("OrderRepository") == "REPO_OP"


def test_impl_suffix_is_not_dropped():
    """`*ServiceImpl` 是主流写法；只认裸后缀会把整个实现层丢掉。
    eladmin 实测：Service 全叫 *ServiceImpl，写库链因此全断（WRITES 0）。"""
    assert rn._classify("GenConfigServiceImpl") == "SVC_OP"
    assert rn._classify("UserRepositoryImpl") == "REPO_OP"
    assert rn._classify("OrderControllerImpl") == "HTTP_ENTRY"


def test_data_carriers_are_not_classified():
    # 实体与 DTO 不是执行单元，不能被当成组件收进来
    for name in ("BanquetOrder", "CreateOrderRequest", "ApiResponse", "PageResponse"):
        assert rn._classify(name) is None, name
