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
_RE_METHOD = re.compile(
    r"(?:public|protected|private)\s+"
    r"(?:static\s+|final\s+|synchronized\s+|abstract\s+|native\s+)*"
    r"[\w<>\[\],.?\s]+\s+(\w+)\s*\("
)
_RE_EXEC = re.compile(r"execution\s*\(\s*(.*?)\s*\)\s*$")
# ---- MyBatis 语句里的列与实体（字段级判据靠它才能连到实现）----
_RE_INSERT_COLS = re.compile(
    r"(?is)\binsert\s+into\s+[`\"\[]?(\w+)[`\"\]]?\s*\(([^)]*)\)")
_RE_UPDATE_COLS = re.compile(
    r"(?is)\bupdate\s+[`\"\[]?(\w+)[`\"\]]?\s+set\s+(.*?)(?:\bwhere\b|$)")
_RE_SELECT_COLS = re.compile(
    r"(?is)\bselect\s+(.*?)\s+from\s+[`\"\[]?(\w+)[`\"\]]?")
_RE_ASSIGN = re.compile(r"(\w+)\s*=")


def _statement_columns(sql: str, tables: set[str]) -> dict[str, list[str]]:
    """单表语句 → {表: [列]}。多表或含 `*` 的语句不猜。"""
    if len(tables) != 1:
        return {}
    m = _RE_INSERT_COLS.search(sql)
    if m:
        return {m.group(1): [c.strip().strip("`\"[]") for c in m.group(2).split(",") if c.strip()]}
    m = _RE_UPDATE_COLS.search(sql)
    if m:
        return {m.group(1): [a for a in _RE_ASSIGN.findall(m.group(2))]}
    m = _RE_SELECT_COLS.search(sql)
    if m:
        cols = [c.strip().strip("`\"[]") for c in m.group(1).split(",")]
        cols = [c for c in cols if c and c != "*" and re.fullmatch(r"\w+", c)]
        return {m.group(2): cols} if cols else {}
    return {}


def _entity_of(attrs: dict[str, str]) -> str | None:
    """parameterType/resultType 指向项目实体时，取简单类名。"""
    for key in ("parameterType", "resultType", "ofType"):
        v = attrs.get(key)
        if not v:
            continue
        if any(seg in v for seg in (".entity.", ".domain.", ".model.", ".po.")):
            return v.rsplit(".", 1)[-1]
    return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _class_re(pattern: str) -> re.Pattern:
    """Spring AOP 类名模式 → 正则。`*` 段内通配，`..` 跨包，`.` 是分隔符。"""
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("..", i):
            out.append(r".*")
            i += 2
        elif pattern[i] == "*":
            out.append(r"[^.]*")
            i += 1
        elif pattern[i] == ".":
            out.append(r"\.")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def java_method_index(root: Path) -> tuple[dict[str, set[str]], list[str]]:
    """FQCN -> 方法名集合，用于把 AOP 切点展开成具体方法。

    局限：一个文件里有多个类型（内部类）时，方法会归到该文件的所有类型上。
    这类文件会被记进 ambiguous_files，不静默当成准确。
    """
    idx: dict[str, set[str]] = {}
    ambiguous: list[str] = []
    for p in root.rglob("*.java"):
        if not p.is_file() or any(part in SKIP_DIRS for part in p.parts):
            continue
        txt = _read_text(p)
        pkg = m.group(1) if (m := re.search(r"(?m)^\s*package\s+([\w.]+)\s*;", txt)) else ""
        types = re.findall(r"(?:^|\s)(?:class|interface|enum|record)\s+(\w+)", txt)
        methods = set(_RE_METHOD.findall(txt))
        if len(types) > 1:
            ambiguous.append(str(p.relative_to(root)))
        for t in types:
            idx.setdefault(f"{pkg}.{t}" if pkg else t, set()).update(methods)
    return idx, ambiguous


def _parse_execution(expr: str) -> tuple[str, str] | None:
    """`execution(* com.a.service.*.add*(..))` → ("com.a.service.*", "add*")。

    只认 execution，其他切点表达式（@annotation 等）无法静态展开，返回 None 并登记。
    """
    m = _RE_EXEC.search(expr.strip())
    if not m:
        return None
    parts = m.group(1).split()
    sig = parts[-1] if parts else ""
    sig = sig.split("(", 1)[0]
    if "." not in sig:
        return None
    cls, meth = sig.rsplit(".", 1)
    return cls, (meth or "*")


def _expand_tx(class_pat: str, rules: list[tuple[str, str]],
               java_idx: dict[str, set[str]],
               method_constraint: str = "*") -> tuple[list[tuple[str, str]], list[str]]:
    """(类模式, [(方法模式, 传播行为)]) → [(FQCN#method, 传播行为)]，并回报未匹配的模式。"""
    cre = _class_re(class_pat)
    classes = [c for c in java_idx if cre.match(c)]
    hits, unmatched = [], []
    if not classes:
        unmatched.append(f"class:{class_pat}")
        return hits, unmatched
    cre_m = re.compile(method_constraint.replace("*", ".*") + r"\Z")
    for pat, prop in rules:
        mre = re.compile(pat.replace("*", ".*") + r"\Z")
        matched = False
        for c in classes:
            for meth in java_idx[c]:
                if mre.match(meth) and cre_m.match(meth):
                    hits.append((f"{c}#{meth}", prop))
                    matched = True
        if not matched:
            unmatched.append(f"method:{class_pat}::{pat}")
    return hits, unmatched


def _read_text(path: Path, limit: int = 1_000_000) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")[:limit]
    except OSError:
        return ""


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
    advices: dict[str, list[tuple[str, str]]] = {}
    pointcuts: dict[str, tuple[str, str]] = {}
    advisors: list[tuple[str, str]] = []
    proxy_tx: list[tuple[str, list[tuple[str, str]], str]] = []
    tx_annotation_driven: list[str] = []
    filters: dict[str, str] = {}
    filter_order: list[str] = []
    entity_tables: dict[str, set[str]] = {}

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
                    if ccls.endswith("TransactionProxyFactoryBean"):
                        target = next((s.get("ref") for s in el
                                       if _local(s.tag) == "property" and s.get("name") == "target"), None)
                        rules = []
                        for pr in el.iter():
                            if _local(pr.tag) == "prop" and pr.get("key"):
                                prop = (pr.text or "").strip().replace("PROPAGATION_", "") or "REQUIRED"
                                rules.append((pr.get("key"), prop))
                        if target and rules:
                            proxy_tx.append((target, rules, rel))
                elif t == "advice":
                    aid = el.get("id")
                    if not aid:
                        continue
                    rules = []
                    for me in el.iter():
                        if _local(me.tag) == "method" and me.get("name"):
                            prop = (me.get("propagation") or "REQUIRED").replace("PROPAGATION_", "")
                            rules.append((me.get("name"), prop))
                    if rules:
                        advices[aid] = rules
                elif t == "pointcut":
                    pid = el.get("id")
                    expr = el.get("expression") or ""
                    if pid and expr:
                        parsed = _parse_execution(expr)
                        if parsed:
                            pointcuts[pid] = parsed
                        else:
                            approximate.append(f"{rel}:pointcut {pid} 非 execution 表达式，未展开")
                elif t == "advisor":
                    a, p = el.get("advice-ref"), el.get("pointcut-ref")
                    if a and p:
                        advisors.append((a, p))
                elif t == "annotation-driven":
                    tx_annotation_driven.append(rel)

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
                tables_here = _tables(sql)
                for tbl in tables_here:
                    edges.append({
                        "from": f"{ns}#{sid}" if ns else sid,
                        "to": f"table:{tbl}",
                        "type": "WRITES" if t in _MYBATIS_WRITE else "READS",
                        "confidence": "EXTRACTED",
                        "evidence": "mybatis-xml",
                        "source_file": rel,
                    })
                # 字段级：没有它，DDL 的 NOT NULL/UNIQUE 判据在 MyBatis 项目上永远连不上实现
                cols = _statement_columns(sql, tables_here)
                for tbl, cs in cols.items():
                    for col in cs:
                        edges.append({
                            "from": f"{ns}#{sid}" if ns else sid,
                            "to": f"field:{tbl}.{col}",
                            "type": "WRITES" if t in _MYBATIS_WRITE else "READS",
                            "confidence": "EXTRACTED",
                            "evidence": "mybatis-xml",
                            "source_file": rel,
                            "level": "field",
                        })
                ent = _entity_of(el.attrib)
                if ent and len(tables_here) == 1:
                    entity_tables.setdefault(next(iter(tables_here)), set()).add(ent)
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
                elif t == "filter":
                    n = next((c.text for c in el if _local(c.tag) == "filter-name"), None)
                    c = next((c.text for c in el if _local(c.tag) == "filter-class"), None)
                    if n and c:
                        filters[n.strip()] = c.strip()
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
            for el in root_el.iter():
                if _local(el.tag) != "filter-mapping":
                    continue
                n = next((c.text for c in el if _local(c.tag) == "filter-name"), None)
                if n and n.strip() in filters:
                    filter_order.append(n.strip())

    # 二遍：把 bean 依赖解析成类名（跨文件）
    for owner, ref, prop in bean_props:
        target = beans.get(ref)
        if not target:
            unresolved.append(f"{owner} -> ref:{ref}")
            continue
        edges.append({"from": owner, "to": target, "type": "WIRES",
                      "confidence": "EXTRACTED", "evidence": "spring-xml",
                      "property": prop})

    # 三遍：把 AOP 切点展开成具体方法（切点是模式，不落到方法名就没法判定）
    java_idx, ambiguous_files = java_method_index(root)
    tx_unmatched: list[str] = []
    tx_edges: dict[tuple[str, str], dict] = {}
    for advice_id, rules in advices.items():
        pcs = [pointcuts[p] for a, p in advisors if a == advice_id and p in pointcuts]
        if not pcs:
            tx_unmatched.append(f"advice:{advice_id} 无可用 pointcut")
            continue
        for cls_pat, meth_pat in pcs:
            hits, miss = _expand_tx(cls_pat, rules, java_idx, meth_pat)
            tx_unmatched.extend(miss)
            for member, prop in hits:
                tx_edges[(member, prop)] = {
                    "from": member, "to": f"tx:{prop}", "type": "TRANSACTIONAL",
                    "confidence": "EXTRACTED", "evidence": "spring-tx-xml"}
    for target_ref, rules, rel in proxy_tx:
        cls = beans.get(target_ref)
        if not cls:
            tx_unmatched.append(f"proxy-target:{target_ref}")
            continue
        hits, miss = _expand_tx(cls, rules, java_idx)
        tx_unmatched.extend(miss)
        for member, prop in hits:
            tx_edges[(member, prop)] = {
                "from": member, "to": f"tx:{prop}", "type": "TRANSACTIONAL",
                "confidence": "EXTRACTED", "evidence": "spring-tx-proxy", "source_file": rel}
    edges.extend(tx_edges.values())

    for a, b in zip(filter_order, filter_order[1:]):
        edges.append({"from": f"filter:{filters[a]}", "to": f"filter:{filters[b]}",
                      "type": "FILTER_BEFORE", "confidence": "EXTRACTED", "evidence": "web.xml"})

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
            "transactional_methods": len(tx_edges),
            "tx_unmatched_patterns": len(tx_unmatched),
            "filter_chain": len(filter_order),
        },
        "unresolved_refs": unresolved[:50],
        "dynamic_sql": approximate[:50],
        "tx_unmatched": tx_unmatched[:50],
        "ambiguous_java_files": ambiguous_files[:20],
        "tx_annotation_driven": tx_annotation_driven,
        "entity_tables": {t: sorted(v) for t, v in entity_tables.items()},
        "notes": [
            "只覆盖：Spring bean 依赖 / MyBatis 表访问 / Struts 与 web.xml 入口 / 事务边界 / filter 顺序",
            "事务边界来自 <tx:advice>+<aop:pointcut> 与 TransactionProxyFactoryBean，已展开到具体方法；"
            "非 execution 切点（如 @annotation）无法静态展开，登记在 tx_unmatched",
            "<tx:annotation-driven> 存在时事务由 @Transactional 决定，此处不重复展开",
            "同文件多类型时方法归属可能跨类，已计入 ambiguous_java_files，不当作精确",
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
    print(f"事务方法 {c['transactional_methods']}  未匹配切点 {c['tx_unmatched_patterns']}"
          f"  filter 链 {c['filter_chain']}")
    print(f"未解析 ref {c['unresolved_refs']}  动态 SQL 语句 {c['dynamic_sql_statements']}"
          f"  多类型文件 {len(rep['ambiguous_java_files'])}")
    return 0 if rep["edges"] else 2


if __name__ == "__main__":
    sys.exit(main())
