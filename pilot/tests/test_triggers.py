"""自运行任务守卫 —— 没人调用 ≠ 不会跑。

实测两件事：
  1. eladmin 没有任何 @Scheduled，用的是 `extends QuartzJobBean`（继承，不是实现接口）。
  2. 实际任务由数据库配置在运行时注册（QuartzJob 记录），静态拿不到 —— 只做诚实标注。
"""

from __future__ import annotations

import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PILOT))

import triggers as tg  # noqa: E402


def _model(**cls) -> dict:
    base = {"fqcn": "a.X", "annotations": [], "interfaces": [], "superclass": None, "methods": []}
    base.update(cls)
    return {"classes": [base]}


def test_annotation_families():
    rep = tg.scan(_model(methods=[{"name": "run", "annotations": [{"type": "org.springframework.scheduling.annotation.Scheduled"}]}]))
    assert rep["by_family"] == {"spring_scheduled": 1}
    rep = tg.scan(_model(methods=[{"name": "on", "annotations": [{"type": "org.springframework.kafka.annotation.KafkaListener"}]}]))
    assert rep["by_family"] == {"listener": 1}


def test_quartz_via_inheritance_and_interface():
    rep = tg.scan(_model(superclass="org.springframework.scheduling.quartz.QuartzJobBean"))
    assert rep["by_family"] == {"quartz": 1}
    rep = tg.scan(_model(interfaces=["org.quartz.Job"]))
    assert rep["by_family"] == {"quartz": 1}


def test_executor_scheduling_calls():
    rep = tg.scan(_model(methods=[{"name": "start", "annotations": [],
                                   "calls": ["java.util.concurrent.ScheduledExecutorService#scheduleAtFixedRate"]}]))
    assert rep["by_family"] == {"executor": 1}


def test_plain_method_is_not_a_trigger():
    rep = tg.scan(_model(methods=[{"name": "helper", "annotations": [], "calls": []}]))
    assert rep["units"] == []
