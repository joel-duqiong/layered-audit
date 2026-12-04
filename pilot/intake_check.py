#!/usr/bin/env python3
"""入库体检 —— 先判断一个 Java 仓库能跑通哪几层，再决定投不投入。

四层各有各的门槛，不能混成一个结论：
  结构层  只要有源码就能跑（Graphify / tree-sitter）
  字节码层 写库链的唯一入口，要 .class
  判据层  业务规则的来源：注解 / DDL / OpenAPI —— 三个来源里至少有一个
  实测层  探针要一个能跑起来的服务：Dockerfile / compose / application.yml

产品可用性：
  可做业务实现验证  = 判据层有来源 且 实测层有启动入口
  只能做结构分析    = 结构层 OK，但判据或实测缺
  不建议投入        = 连源码都没有

不知道就说不知道：有构建文件但没编译产物 = 「待编译」，不是「不行」。
退出码：0 可做业务验证 / 2 只能结构分析 / 1 不建议投入
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

SKIP_DIRS = {"target", "build", ".git", "node_modules", "out", ".idea", "generated", "dist"}

ANNOTATIONS = (
    "RestController", "Controller", "Service", "Repository", "Component",
    "RequestMapping", "GetMapping", "PostMapping", "PutMapping", "DeleteMapping",
    "Transactional", "Autowired", "Configuration",
    "Entity", "Table", "Column", "Id",
    "NotNull", "NotBlank", "Valid", "Size", "Min", "Max",
)

RUNTIME_MARKERS = ("docker-compose.yml", "docker-compose.yaml", "compose.yml", "compose.yaml", "Dockerfile")


def _walk(root: Path, suffixes: tuple[str, ...], skip: bool = True):
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix not in suffixes:
            continue
        if skip and any(part in SKIP_DIRS for part in p.parts):
            continue
        yield p


def _read(p: Path, limit: int = 1_000_000) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""


def _declared_java_version(pom: str, gradle: str) -> str | None:
    for pat in (
        r"<java\.version>\s*([\d.]+)\s*</java\.version>",
        r"<maven\.compiler\.(?:source|release)>\s*([\d.]+)",
        r"maven\.compiler\.(?:source|target)>\s*([\d.]+)",
        r"<(?:source|target|release)>\s*([\d.]+)",
    ):
        m = re.search(pat, pom)
        if m:
            return m.group(1)
    m = re.search(r"sourceCompatibility\s*=?\s*(?:JavaVersion\.VERSION_)?['\"]?([\d.]+)", gradle)
    return m.group(1) if m else None


def _spring_generation(pom: str, gradle: str, names: set[str], xml_cfg: int) -> str:
    blob = pom + "\n" + gradle
    m = re.search(r"spring-boot-starter-parent.{0,400}?<version>\s*([\d.]+)", pom, re.S) \
        or re.search(r"spring-boot.{0,300}?<version>\s*([\d.]+)", blob, re.S) \
        or re.search(r"org\.springframework\.boot.{0,200}?version\s*['\"]?([\d.]+)", blob, re.S)
    if m:
        v = m.group(1)
        return f"Spring Boot {v} ({'jakarta' if v.split('.')[0] == '3' else 'javax'})"
    if {"struts.xml", "spring-mvc.xml", "applicationContext.xml", "mybatis-config.xml"} & names or xml_cfg >= 5:
        return "SSM / XML 配置（无 Boot）"
    return "未检出 Spring Boot"


def main() -> int:
    ap = argparse.ArgumentParser(description="入库体检：判断 Java 仓库能跑通哪几层")
    ap.add_argument("repo", help="仓库根目录")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    root = Path(args.repo).expanduser().resolve()
    if not root.is_dir():
        print(f"不是目录: {root}", file=sys.stderr)
        return 1

    pom = next((_read(p) for p in _walk(root, (".xml",)) if p.name == "pom.xml"), "")
    gradle = "\n".join(_read(p) for p in _walk(root, (".gradle", ".kts")) if p.name.startswith("build"))
    build_tool = "Maven" if pom else ("Gradle" if gradle else "未检出")

    java_files = list(_walk(root, (".java",)))
    xml_files = list(_walk(root, (".xml",)))
    xml_cfg = sum(1 for p in xml_files if "<bean" in _read(p, 300_000))
    xml_kinds = Counter()
    for p in xml_files:
        t = _read(p, 300_000)
        if "<mapper " in t and "namespace" in t:
            xml_kinds["mybatis"] += 1
        if "<struts" in t:
            xml_kinds["struts"] += 1
        if "<web-app" in t:
            xml_kinds["web.xml"] += 1
        if "<bean" in t:
            xml_kinds["spring"] += 1
    has_xml_config = sum(xml_kinds.values()) > 0
    names = {p.name for p in root.rglob("*") if p.is_file()}

    ann: Counter[str] = Counter()
    servlet: Counter[str] = Counter()
    for p in java_files:
        t = _read(p)
        for a in ANNOTATIONS:
            c = t.count("@" + a)
            if c:
                ann[a] += c
        if "javax.servlet" in t:
            servlet["javax"] += 1
        if "jakarta.servlet" in t:
            servlet["jakarta"] += 1
    ann_total = sum(ann.values())

    n_class = sum(1 for _ in _walk(root, (".class",), skip=False))
    class_dirs = sorted({str(p.parent.relative_to(root)) for p in _walk(root, (".class",), skip=False)})[:3]

    ddl_files = [p for p in _walk(root, (".sql",))]
    ddl_stmts = 0
    for p in ddl_files:
        ddl_stmts += len(re.findall(r"(?i)\b(create\s+table|alter\s+table|add\s+constraint)\b", _read(p, 400_000)))

    openapi_files = []
    for p in _walk(root, (".yaml", ".yml", ".json")):
        t = _read(p, 200_000)
        if re.search(r"(?m)^\s*(openapi|swagger)\s*:", t) or '"openapi"' in t[:2000]:
            openapi_files.append(p)

    runtime_entry = [n for n in RUNTIME_MARKERS if n in names]
    app_yml = [p for p in _walk(root, (".yml", ".yaml")) if p.name.startswith("application")
               and re.search(r"(?m)^\s*server\s*:", _read(p, 100_000))]
    if app_yml:
        runtime_entry.append(app_yml[0].name)

    # ---- 逐层判定 ----
    layers: dict[str, tuple[str, str]] = {}
    layers["结构层"] = ("OK", f"{len(java_files)} 个 .java") if java_files else ("BLOCKED", "无源码")

    if n_class:
        layers["字节码层"] = ("OK", f"{n_class} 个 .class")
    elif build_tool != "未检出":
        layers["字节码层"] = ("待编译", f"有 {build_tool} 构建文件，尚无 .class")
    else:
        layers["字节码层"] = ("BLOCKED", "无构建文件且无 .class")

    sources = []
    if ann_total:
        sources.append(f"注解 {ann_total}")
    if ddl_stmts:
        sources.append(f"DDL {ddl_stmts}")
    if openapi_files:
        sources.append(f"OpenAPI {len(openapi_files)}")
    if has_xml_config:
        sources.append("XML 配置 " + "/".join(sorted(xml_kinds)))
    if len(sources) >= 2:
        layers["判据层"] = ("OK", " / ".join(sources))
    elif len(sources) == 1:
        layers["判据层"] = ("缩水", sources[0] + "（只剩单一来源）")
    else:
        layers["判据层"] = ("BLOCKED", "注解 / DDL / OpenAPI 三源皆无")

    if runtime_entry:
        layers["实测层"] = ("待启动", " / ".join(sorted(set(runtime_entry))[:3]))
    else:
        layers["实测层"] = ("BLOCKED", "无 Dockerfile / compose / application.yml")

    oracle_ok = layers["判据层"][0] == "OK"
    oracle_partial = layers["判据层"][0] == "缩水"
    runtime_ok = layers["实测层"][0] in ("OK", "待启动")
    if java_files and oracle_ok and runtime_ok:
        product = "可做业务实现验证"
        code = 0
    elif java_files and oracle_partial and runtime_ok:
        product = "只能做部分验证（判据来源单一）"
        code = 2
    elif java_files:
        product = "只能做结构分析"
        code = 2
    else:
        product = "不建议投入"
        code = 1

    notes = []
    if has_xml_config and ann_total == 0:
        notes.append(
            f"该工程以 XML 配置为主（{dict(xml_kinds)}）；已由 xml_extract 第一层覆盖"
            "（bean 依赖 / MyBatis 表访问 / Struts 与 web.xml 入口）；"
            "事务边界 <tx:advice>、AOP 切点、filter 顺序尚未覆盖"
        )
    if ann_total and servlet.get("javax") and servlet.get("jakarta"):
        notes.append("javax 与 jakarta 并存，注解全名需分别匹配")

    report = {
        "repo": str(root),
        "product": product,
        "layers": {k: {"status": v[0], "evidence": v[1]} for k, v in layers.items()},
        "java_version_declared": _declared_java_version(pom, gradle),
        "build_tool": build_tool,
        "spring_generation": _spring_generation(pom, gradle, names, xml_cfg),
        "servlet_namespace": dict(servlet),
        "xml_with_beans": xml_cfg,
        "annotations_top": ann.most_common(6),
        "ddl_files": len(ddl_files),
        "openapi_files": len(openapi_files),
        "class_dirs": class_dirs,
        "notes": notes,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print(f"仓库: {report['repo']}")
        print(f"产品可用性: {product}")
        print()
        print(f"  {'层':<8}{'状态':<8}依据")
        for k, (s, ev) in layers.items():
            print(f"  {k:<8}{s:<8}{ev}")
        print()
        print(f"  Java 版本(声明): {report['java_version_declared'] or '未声明'}")
        print(f"  构建工具: {build_tool}")
        print(f"  Spring: {report['spring_generation']}")
        print(f"  servlet 命名空间: {dict(servlet) or '无'}")
        print(f"  含 <bean> 的 XML: {xml_cfg}    DDL 文件: {len(ddl_files)}    OpenAPI: {len(openapi_files)}")
        if ann:
            print(f"  注解最常见: {', '.join(f'{k}×{v}' for k, v in ann.most_common(6))}")
        for n in notes:
            print(f"  [说明] {n}")

    return code


if __name__ == "__main__":
    sys.exit(main())
