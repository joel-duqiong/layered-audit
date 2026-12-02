#!/usr/bin/env python3
"""老项目的 XML 提取器（第一层）。

只处理结构明确、收益最高的四类配置，不做完整 Spring 语义：

  1. Spring `<beans>`    <bean id class> + <property ref> → WIRES（依赖边）
  2. MyBatis `<mapper>`  <select|insert|update|delete> 里的 SQL → READS/WRITES（表访问）
  3. Struts              <action class method> → HTTP_ENTRY
  4. web.xml`<web-app>`  <servlet> + <servlet-mapping> → HTTP_ENTRY

为什么必须做：老工程用 XML 而不是注解，我们的注解采集在上面会采到 0 条。
MyBatis 那条尤其值钱 —— `INSERT INTO orders` 是**源码明写**的表访问。

安全：ElementTree 不解析外部实体（无 XXE）。只读，不修改被测仓库。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

SKIP_DIRS = {"target", "build", ".git", "node_modules", "out", ".idea", "dist"}
_RE_TABLE = re.compile(
    r"(?is)\b(?:from|join|into)\s+([`\"\[]?[A-Za-z_][\w.]*[`\"\]]?)"
    r"|\bupdate\s+([`\"\[]?[A-Za-z_][\w.]*[`\"\]]?)\s+set\b"
)
_MYBATIS_WRITE = {"insert", "update", "delete"}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _parse(path: Path) -> ET.Element | None:
    try:
        return ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return None


def _clean(name: str) -> str:
    name = name.strip("`\"[]")
    return name.split(".")[-1].lower()


def _tables(sql: str) -> set[str]:
    out = set()
    for m in _RE_TABLE.finditer(sql):
        raw = m.group(1) or m.group(2)
        if raw and raw[0] not in "(":
            out.add(_clean(raw))
    return out


def _xml_files(root: Path) -> list[Path]:
    return [p for p in root.rglob("*.xml")
            if p.is_file() and not any(part in SKIP_DIRS for part in p.parts)]


def scan(root: Path) -> dict:
    beans: dict[str, str] = {}
    bean_props: list[tuple[str, str, str]] = []  # (owner_class, ref_id, property)
    edges: list[dict] = []
    kinds: Counter[str] = Counter()
    unresolved: list[str] = []
    approximate: list[str] = []

    for path in _xml_files(root):
        root_el = _parse(path)
        if root_el is None:
            continue
        rt = _local(root_el.tag)
        rel = str(path.relative_to(root))

        if rt == "beans":  # ---- Spring ----
            kinds["spring"] += 1
            for el in root_el.iter():
                t = _local(el.tag)
                if t == "bean":
                    cid = el.get("id") or el.get("name") or el.get("class") or ""
                    ccls = el.get("class") or ""
                    if cid and ccls:
                        beans[cid] = ccls
                    for sub in el:
                        st = _local(sub.tag)
                        if st == "property":
                            ref = sub.get("ref")
                            if ref and ccls:
                                bean_props.append((ccls, ref, sub.get("name", "")))
                        elif st == "constructor-arg":
                            ref = sub.get("ref")
                            if ref and ccls:
                                bean_props.append((ccls, ref, "<ctor>"))

        elif rt == "mapper":  # ---- MyBatis ----
            kinds["mybatis"] += 1
            ns = root_el.get("namespace", "")
            for el in root_el.iter():
                t = _local(el.tag)
                if t not in ("select", "insert", "update", "delete"):
                    continue
                sid = el.get("id")
                if not sid:
                    continue
                sql = " ".join(el.itertext())
                dynamic = any(_local(x.tag) in ("if", "choose", "foreach", "where", "when")
                              for x in el.iter())
                for tbl in _tables(sql):
                    edges.append({
                        "from": f"{ns}#{sid}" if ns else sid,
                        "to": f"table:{tbl}",
                        "type": "WRITES" if t in _MYBATIS_WRITE else "READS",
                        "confidence": "EXTRACTED",
                        "evidence": "mybatis-xml",
                        "source_file": rel,
                    })
                if dynamic:
                    approximate.append(f"{rel}:{sid}")

        elif rt in ("struts", "struts-config"):  # ---- Struts ----
            kinds["struts"] += 1
            ns = ""
            for el in root_el.iter():
                t = _local(el.tag)
                if t == "package":
                    ns = el.get("namespace", "") or ""
                elif t == "action":
                    cls = el.get("class") or el.get("type") or ""
                    method = el.get("method", "")
                    url = el.get("path") or ""
                    if not url:
                        name = el.get("name", "")
                        url = f"{ns.rstrip('/')}/{name}" if name else ""
                    if cls and url:
                        edges.append({
                            "from": f"{cls}#{method}" if method else cls,
                            "to": f"url:{url}",
                            "type": "HTTP_ENTRY",
                            "confidence": "EXTRACTED",
                            "evidence": "struts-xml",
                            "source_file": rel,
                        })

        elif rt == "web-app":  # ---- web.xml ----
            kinds["web.xml"] += 1
            names: dict[str, str] = {}
            for el in root_el.iter():
                t = _local(el.tag)
                if t == "servlet":
                    n = next((c.text for c in el if _local(c.tag) == "servlet-name"), None)
                    c = next((c.text for c in el if _local(c.tag) == "servlet-class"), None)
                    if n and c:
                        names[n.strip()] = c.strip()
            for el in root_el.iter():
                if _local(el.tag) != "servlet-mapping":
                    continue
                n = next((c.text for c in el if _local(c.tag) == "servlet-name"), None)
                u = next((c.text for c in el if _local(c.tag) == "url-pattern"), None)
                if n and u and n.strip() in names:
                    edges.append({
                        "from": names[n.strip()], "to": f"url:{u.strip()}",
                        "type": "HTTP_ENTRY", "confidence": "EXTRACTED",
                        "evidence": "web.xml", "source_file": rel,
                    })

    # 二遍：把 bean 依赖解析成类名（跨文件）
    for owner, ref, prop in bean_props:
        target = beans.get(ref)
        if not target:
            unresolved.append(f"{owner} -> ref:{ref}")
            continue
        edges.append({"from": owner, "to": target, "type": "WIRES",
                      "confidence": "EXTRACTED", "evidence": "spring-xml",
                      "property": prop})

    return {
        "schema": "xml-edges/1",
        "source_root": str(root),
        "files_by_kind": dict(kinds),
        "beans": len(beans),
        "edges": edges,
        "counts": {
            "edges": len(edges),
            "by_type": dict(Counter(e["type"] for e in edges)),
            "tables": len({e["to"] for e in edges if e["to"].startswith("table:")}),
            "unresolved_refs": len(unresolved),
            "dynamic_sql_statements": len(approximate),
        },
        "unresolved_refs": unresolved[:50],
        "dynamic_sql": approximate[:50],
        "notes": [
            "只覆盖第一层：Spring bean 依赖 / MyBatis 表访问 / Struts 与 web.xml 入口",
            "未做：事务边界(<tx:advice>)、AOP 切点、filter 顺序、完整 Spring 命名空间语义",
            "动态 SQL(<if>/<choose>/<foreach>) 的表名按全部分支取并集，可能过近似 —— 已单列计数",
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="XML 配置提取器（第一层）")
    ap.add_argument("repo")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    root = Path(args.repo).expanduser().resolve()
    if not root.is_dir():
        print(f"不是目录: {root}", file=sys.stderr)
        return 1
    rep = scan(root)
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")

    c = rep["counts"]
    print(f"XML 文件分布: {rep['files_by_kind'] or '未检出'}")
    print(f"边 {c['edges']}  按类型 {c['by_type']}  涉及表 {c['tables']} 张")
    print(f"未解析 ref {c['unresolved_refs']}  动态 SQL 语句 {c['dynamic_sql_statements']}")
    return 0 if rep["edges"] else 2


if __name__ == "__main__":
    sys.exit(main())
