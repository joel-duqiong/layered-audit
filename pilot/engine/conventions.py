#!/usr/bin/env python3
"""生态约定表加载器 —— 分层命名从「写死在代码里」变成「可扩充的数据」。

为什么要有它：换一个项目就翻出几个命名假设（*ServiceImpl / *Mapper / *Dao），
每次都靠「坏了再补」。这一层把**已知的主流写法提前铺进去**，
原则是宁可多收（误判为某层）也不漏收（整层归零）——
误收由覆盖自检暴露，漏收则是静默失效。

约定文件：pilot/conventions/java_ecosystem.json（找不到时回退到内置表）。
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_DEFAULT = Path(__file__).resolve().parents[1] / "conventions" / "java_ecosystem.json"

# 约定文件缺失时的兜底：保持与历史行为一致，不让引擎因缺文件而崩。
_FALLBACK = {
    "layers": {
        "http_entry": ["Controller", "ControllerImpl"],
        "service": ["Service", "ServiceImpl"],
        "repository": ["Repository", "RepositoryImpl"],
        "component": ["Initializer", "Filter", "Interceptor", "Advice", "Handler", "Config",
                      "Configuration", "Listener", "Aspect", "Job", "Task", "Scheduler",
                      "Runner", "Validator", "Provider", "Factory", "Resolver", "Mapper",
                      "Application"],
    },
    "interface_only": ["Mapper", "Dao", "DAO"],
}


@lru_cache(maxsize=1)
def load(path: str | None = None) -> dict:
    p = Path(path) if path else _DEFAULT
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _FALLBACK
    if not isinstance(doc.get("layers"), dict):
        return _FALLBACK
    return doc


def layer_of(simple: str, kind: str | None = None, path: str | None = None) -> str | None:
    """类名 + 类型 → 层。`Mapper/Dao` 只对接口判为数据层（避开 MapStruct 之类的类转换器）。"""
    doc = load(path)
    layers = doc["layers"]
    interface_only = set(doc.get("interface_only") or [])
    if simple.endswith(tuple(layers.get("http_entry") or ())):
        return "HTTP_ENTRY"
    if simple.endswith(tuple(layers.get("service") or ())):
        return "SVC_OP"
    for suffix in layers.get("repository") or ():
        if not simple.endswith(suffix):
            continue
        if suffix in interface_only and kind != "interface":
            break
        return "REPO_OP"
    if simple.endswith(tuple(layers.get("component") or ())):
        return "COMPONENT"
    return None


def clear_cache() -> None:
    load.cache_clear()
