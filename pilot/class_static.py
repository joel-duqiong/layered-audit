"""类层静态声明：从 Flyway DDL 抽「表级契约」，从 JPA 实体抽「Java 级契约」。
两份声明互为参照 —— 它们的差分本身就是一类缺陷。
"""
import project
import argparse
import json, os, re, glob, datetime

D = str(project.artifact_dir())

MIG = str(project.migration_dir())
ENT = str(project.entity_dir())
OUT = os.path.join(D, "class_declaration.json")

CREATE = re.compile(r"CREATE TABLE\s+(?:IF NOT EXISTS\s+)?[`\"\[]?(\w+)[`\"\]]?\s*\(", re.S | re.I)


def iter_create_tables(sql: str) -> list[tuple[str, str]]:
    """按括号配对切出 (表名, 表体)。

    正则切不动真实导出：Quartz 的建表以 `...job_group))` + 换行 + `engine=innodb;` 结尾，
    结束括号和 PRIMARY KEY 在同一行，「换行后紧跟 )」的写法匹配不到，整份 quartz.sql 归零。
    """
    out: list[tuple[str, str]] = []
    for m in CREATE.finditer(sql):
        i = m.end() - 1  # 指向 '('
        depth = 0
        start = i
        while i < len(sql):
            ch = sql[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        if depth == 0:
            out.append((m.group(1), sql[start + 1:i]))
    return out
CONSTRAINT = re.compile(r"CONSTRAINT\s+(\w+)\s+(UNIQUE|CHECK|FOREIGN KEY|PRIMARY KEY)\s*(\([^)]*\)|[^,]*)", re.I)
COLUMN = re.compile(r"^\s*[`\"\[]?(\w+)[`\"\]]?\s+([A-Za-z]+(?:\([^)]*\))?)(.*)$", re.I | re.M)
# MySQL 导出的表内约束/索引行：不是列定义，跳过（PRIMARY KEY (`id`)、KEY `idx` (...) 等）
_NOT_A_COLUMN = ("CONSTRAINT", "PRIMARY KEY", "UNIQUE KEY", "KEY ", "INDEX ", "FULLTEXT")
CREATE_INDEX = re.compile(r"CREATE INDEX\s+(\w+)\s+ON\s+(\w+)\s*\(([^)]*)\)", re.I)
ALTER_ADD = re.compile(r"ALTER TABLE\s+(\w+)\s+ADD COLUMN\s+(\w+)\s+([A-Z]+(?:\([^)]*\))?)((?:\s+NOT NULL|\s+DEFAULT [^,\n]+)*)", re.I)

def parse_ddl():
    tables, indexes = {}, []
    if not MIG:
        return tables, indexes
    for f in sorted(glob.glob(os.path.join(MIG, "*.sql"))):
        sql = open(f).read()
        for name, body in iter_create_tables(sql):
            t = {"columns": {}, "constraints": {}}
            for line in body.splitlines():
                line = line.strip().rstrip(",")
                if not line or line.upper().startswith(_NOT_A_COLUMN):
                    continue
                cm = COLUMN.match(line)
                if cm:
                    col, typ, mods = cm.group(1), cm.group(2), (cm.group(3) or "").upper()
                    t["columns"][col] = {"type": typ,
                                         "not_null": "NOT NULL" in mods,
                                         "unique": "UNIQUE" in mods,
                                         "primary_key": "PRIMARY KEY" in mods,
                                         "default": (re.search(r"DEFAULT\s+([^,\s]+)", mods).group(1)
                                                     if "DEFAULT" in mods else None)}
            for cm in CONSTRAINT.finditer(body):
                t["constraints"][cm.group(1)] = {"kind": cm.group(2).upper(),
                                                "expr": (cm.group(3) or "").strip()}
            tables[name] = t
        for m in ALTER_ADD.finditer(sql):
            tbl, col, typ, mods = m.group(1), m.group(2), m.group(3), (m.group(4) or "").upper()
            tables.setdefault(tbl, {"columns": {}, "constraints": {}})
            tables[tbl]["columns"][col] = {"type": typ, "not_null": "NOT NULL" in mods,
                                           "unique": "UNIQUE" in mods,
                                           "primary_key": "PRIMARY KEY" in mods,
                                         "primary_key": "PRIMARY KEY" in mods,
                                           "default": (re.search(r"DEFAULT\s+([^,\s]+)", mods).group(1)
                                                       if "DEFAULT" in mods else None)}
        for m in CREATE_INDEX.finditer(sql):
            indexes.append({"name": m.group(1), "table": m.group(2), "cols": m.group(3).strip()})
    return tables, indexes

def default_table_name(cls: str) -> str:
    """Spring Boot 默认命名策略：CamelCase → snake_case。

    没写 @Table(name=...) 的实体（多数项目如此）表名是推出来的，
    只认显式 @Table 会把这类实体的表映射整个丢掉。
    """
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", cls).lower()


def default_column_name(field: str) -> str:
    """列名的默认推导 —— 与 Spring Boot 默认命名策略一致（CamelCase -> snake_case）。

    没写 @Column(name=...) 的字段，Hibernate 按默认命名策略映射成 snake_case 列。
    解析时必须用同一套规则，否则 JPA<->DDL 差分会把「没写 name」误判成「列不存在」。
    """
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", field).lower()


def mapped_superclasses() -> set:
    """项目里被声明为 @MappedSuperclass 的类。

    「这个实体继承自某个映射超类」是语言级事实 —— 不该写死某个项目的基类名
    （写死了就等于把项目名刻进了通用层）。
    """
    found = set()
    for f in sorted(glob.glob(os.path.join(ENT, "*.java"))):
        src = open(f).read()
        for m in re.finditer(r"@MappedSuperclass\b", src):
            cm = re.search(r"class\s+(\w+)", src[m.end():])
            if cm:
                found.add(cm.group(1))
    return found


def parse_entities():
    out = {}
    if not ENT:
        return out
    superclasses = mapped_superclasses()
    for f in sorted(glob.glob(os.path.join(ENT, "*.java"))):
        src = open(f).read()
        cls = re.search(r"public (?:abstract )?class (\w+)", src)
        if not cls:
            continue
        tbl = re.search(r'@Table\(name\s*=\s*"(\w+)"\)', src)
        cols = []
        for cm in re.finditer(
                r'@Column\b(?:\s*\(([^)]*)\))?\s*'
                r'(?:(?:public|protected|private|static|final|transient|volatile)\s+)*'
                r'([\w<>\[\].]+)\s+(\w+)\s*(?:=[^;]*)?;', src):
            args, jtype, field = cm.group(1) or "", cm.group(2), cm.group(3)
            nm = re.search(r'name\s*=\s*"(\w+)"', args)
            cols.append({"field": field,
                         "column": nm.group(1) if nm else default_column_name(field),
                         "java_type": jtype,
                         "nullable": "nullable = false" not in args,
                         "unique": "unique = true" in args,
                         "length": (re.search(r"length\s*=\s*(\d+)", args).group(1)
                                    if re.search(r"length\s*=\s*(\d+)", args) else None),
                         "enum": "Enumerated" in src.split(field)[0].split("@Column")[0][-120:]})
        ext = re.search(r"class\s+\w+\s+extends\s+(\w+)", src)
        base = bool(ext and ext.group(1) in superclasses)
        out[cls.group(1)] = {"file": os.path.basename(f),
                             "table": tbl.group(1) if tbl else default_table_name(cls.group(1)),
                             "table_explicit": bool(tbl),
                             "columns": cols, "extends_mapped_superclass": base,
                             "superclass": ext.group(1) if ext else None,
                             "mapped_superclass": "@MappedSuperclass" in src}

    # 合并父类（@MappedSuperclass）的列：不合并的话 orders/products 会缺 created_at/updated_at，
    # 「这张表有哪些列」就不完整。判定用父类自身的注解，不依赖迁移文件。
    for info in out.values():
        parent = info.get("superclass")
        if parent and parent in out and out[parent].get("mapped_superclass"):
            have = {c["column"] for c in info["columns"]}
            inherited = [c for c in out[parent]["columns"] if c["column"] not in have]
            if inherited:
                info["columns"] = inherited + info["columns"]
                info["columns_from_parent"] = [c["column"] for c in inherited]
                info["extends_mapped_superclass"] = True
    return out

def main():
    global MIG, ENT, OUT
    ap = argparse.ArgumentParser(description="类层静态声明：DDL 表级契约 + JPA 实体契约（纯正则，无需编译）")
    ap.add_argument("--out", help="输出路径（默认 <产物目录>/class_declaration.json）")
    ap.add_argument("--migration-dir", help="Flyway 迁移目录（覆盖项目绑定）")
    ap.add_argument("--entity-dir", help="JPA 实体目录（覆盖项目绑定）")
    args = ap.parse_args()
    # parse_ddl / parse_entities 在调用时读模块级 MIG/ENT，改绑定点即可，不动解析逻辑。
    # 传空串 = 显式关闭该类输入；不能退回模块自带的项目默认目录（会读错库）。
    if args.migration_dir is not None:
        MIG = args.migration_dir
    if args.entity_dir is not None:
        ENT = args.entity_dir
    if args.out:
        OUT = args.out
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    tables, indexes = parse_ddl()
    entities = parse_entities()
    decl = {"generated_at": datetime.datetime.now().isoformat(),
            "ddl": {"tables": tables, "indexes": indexes},
            "jpa": entities}
    json.dump(decl, open(OUT, "w"), ensure_ascii=False, indent=2)
    print(f"类层声明 -> {OUT}")
    for t, spec in tables.items():
        nn = sum(1 for c in spec["columns"].values() if c["not_null"])
        chk = [k for k, v in spec["constraints"].items() if v["kind"] == "CHECK"]
        print(f"  表 {t:14} 列 {len(spec['columns']):2}  NOT NULL {nn:2}  CHECK {len(chk)}  实体映射 "
              f"{'有' if any(e['table'] == t for e in entities.values()) else '无'}")
    print(f"  索引 {len(indexes)} 个 | JPA 实体 {len(entities)} 个")

if __name__ == "__main__":
    main()
