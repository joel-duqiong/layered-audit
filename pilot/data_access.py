#!/usr/bin/env python3
"""数据访问分类表与检测器 —— 不按「一个框架一套代码」写，按家族 + 公共底座归类。

家族的底层关系：

  SQL 数据库
    ├─ JDBC（公共底座）  Statement/PreparedStatement#executeUpdate
    ├─ Spring JDBC      JdbcTemplate#update
    ├─ JPA / Hibernate  EntityManager#persist、Repository#save
    ├─ MyBatis          SqlSession#insert、XML <insert>/<update>/<delete>
    ├─ MyBatis-Plus     BaseMapper#insert/updateById
    └─ jOOQ             DSLContext#insertInto

  NoSQL（没有统一底座，按驱动家族归）
    ├─ MongoDB          MongoTemplate#insert/save、MongoRepository#save
    ├─ Redis            ValueOperations#set、RedisTemplate#delete
    └─ Elasticsearch    RestHighLevelClient#index/update/delete

  数据外流（不是库，但同属「改了外部状态」）
    ├─ 文件             Files#write/writeString
    └─ 消息             KafkaTemplate#send、RabbitTemplate#convertAndSend

证据分级（与项目四态纪律一致）：
  framework_contract  框架契约语义确定（save=写）
  derived_name        Spring Data 派生查询名（deleteBy...=写）
  jdbc_substrate      命中公共底座（任何 executeUpdate 都是写，不管上层框架）
  ambiguous           名字模糊（execute 可能是查询），不判写
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

# (family, access, class_re, method_re, evidence)
RULES: list[tuple[str, str, str, str, str]] = [
    # ---- SQL：公共底座 ----
    ("jdbc", "write", r"(Statement|PreparedStatement|CallableStatement)$",
     r"^(execute|executeUpdate|executeLargeUpdate|addBatch|executeBatch|executeLargeBatch)$", "jdbc_substrate"),
    ("jdbc", "read", r"(Statement|PreparedStatement|CallableStatement)$", r"^executeQuery$", "jdbc_substrate"),
    ("jdbc", "write", r"^Connection$", r"^(prepareStatement|prepareCall|commit|setAutoCommit)$", "jdbc_substrate"),

    # ---- Spring JDBC ----
    ("spring_jdbc", "write", r"(JdbcTemplate|NamedParameterJdbcTemplate|JdbcOperations)$",
     r"^(update|batchUpdate|execute)$", "framework_contract"),
    ("spring_jdbc", "read", r"(JdbcTemplate|NamedParameterJdbcTemplate|JdbcOperations)$",
     r"^(query|queryForObject|queryForList|queryForMap|queryForRowSet)$", "framework_contract"),

    # ---- JPA / Hibernate ----
    ("jpa", "write", r"(EntityManager|Session)$", r"^(persist|merge|remove|flush|save|saveOrUpdate|update|delete)$",
     "framework_contract"),
    ("jpa", "read", r"(EntityManager|Session)$", r"^(find|getReference|createQuery|createNativeQuery|createNamedQuery|load|get)$",
     "framework_contract"),
    ("jpa", "write", r"(Query|NativeQuery)$", r"^executeUpdate$", "framework_contract"),
    ("spring_data", "write", r"Repository$",
     r"^(save|saveAll|saveAndFlush|saveAllAndFlush|delete|deleteById|deleteAll|deleteAllInBatch|deleteInBatch|deleteAllById)$",
     "framework_contract"),
    ("spring_data", "write", r"Repository$", r"^(delete|remove)By[A-Z]", "derived_name"),
    ("spring_data", "read", r"Repository$", r"^(find|read|get|query|search|stream|count|exists)[A-Z0-9_].*$",
     "derived_name"),

    # ---- MyBatis / MyBatis-Plus ----
    ("mybatis", "write", r"^SqlSession$", r"^(insert|update|delete|commit|flushStatements)$", "framework_contract"),
    ("mybatis", "read", r"^SqlSession$", r"^(selectOne|selectList|selectMap|selectCursor)$", "framework_contract"),
    ("mybatis_plus", "write", r"(BaseMapper|Mapper|IService|ServiceImpl)$",
     r"^(insert|insertBatch|save|saveBatch|saveOrUpdate|update|updateById|updateBatchById|delete|deleteById|deleteBatchIds|deleteByMap|remove|removeById)$",
     "framework_contract"),
    ("mybatis_plus", "read", r"(BaseMapper|Mapper|IService|ServiceImpl)$",
     r"^(selectById|selectOne|selectList|selectMaps|selectCount|selectPage|getById|list|page|count)$", "framework_contract"),

    # ---- jOOQ ----
    ("jooq", "write", r"^DSLContext$", r"^(insertInto|update|delete|merge|batch|execute)$", "framework_contract"),
    ("jooq", "read", r"^DSLContext$", r"^(select|selectFrom|selectOne|fetch|fetchOne|fetchInto)$", "framework_contract"),

    # ---- 其它常见 ORM/DB 工具 ----
    ("beetlsql", "write", r"(SQLManager|SQLManagerStyle)$",
     r"^(insert|insertBatch|updateById|update|deleteById|delete|executeUpdate)$", "framework_contract"),
    ("jfinal", "write", r"^Db$", r"^(save|update|delete|execute|batch|batchSave|batchUpdate)$", "framework_contract"),
    ("jfinal", "read", r"^Db$", r"^(query|find|findFirst|findById|paginate|count|queryLong|queryStr)$", "framework_contract"),
    # ActiveRecord 的实例方法继承自 Model；声明侧用 Model 兜底，接收者侧仍是具体实体
    ("jfinal", "write", r"^Model$", r"^(save|update|delete)$", "framework_contract"),
    ("nutz", "write", r"(^Dao$|NutDao|DaoExt)$", r"^(insert|fastInsert|update|delete)$", "framework_contract"),

    # ---- MongoDB ----
    ("mongo", "write", r"^MongoTemplate$",
     r"^(insert|save|upsert|updateFirst|updateMulti|remove|findAndModify|findAndReplace)$", "framework_contract"),
    ("mongo", "write", r"MongoRepository$", r"^(save|saveAll|delete|deleteById|deleteAll|insert)$", "framework_contract"),
    ("mongo", "read", r"(MongoTemplate|MongoRepository)$", r"^(find|findOne|findAll|count|exists|get)$", "framework_contract"),

    # ---- Redis ----
    ("redis", "write", r"(ValueOperations|HashOperations|ListOperations|SetOperations|ZSetOperations|StreamOperations)$",
     r"^(set|setIfAbsent|put|putAll|leftPush|rightPush|add|increment|expire)$", "framework_contract"),
    ("redis", "write", r"^RedisTemplate$", r"^(delete|expire|rename|convertAndSend)$", "framework_contract"),
    ("redis", "read", r"(ValueOperations|HashOperations|ListOperations|SetOperations|ZSetOperations|StreamOperations)$",
     r"^(get|entries|range|members|score|size)$", "framework_contract"),

    # ---- Elasticsearch ----
    ("elasticsearch", "write", r"^RestHighLevelClient$", r"^(index|update|delete|bulk)$", "framework_contract"),
    ("elasticsearch", "write", r"^(IndexRequest|UpdateRequest|DeleteRequest|BulkRequest)$", r"^.*$", "framework_contract"),
    ("elasticsearch", "read", r"^RestHighLevelClient$", r"^(get|search|exists|count)$", "framework_contract"),

    # ---- Cassandra ----
    ("cassandra", "write", r"^CqlSession$", r"^execute$", "framework_contract"),

    # ---- 数据外流：文件 ----
    ("file", "write", r"^Files$", r"^(write|writeString|copy|move|delete|deleteIfExists|newOutputStream)$",
     "framework_contract"),
    ("file", "read", r"^Files$", r"^(readAllBytes|readString|readAllLines|lines|newInputStream)$", "framework_contract"),

    # ---- 数据外流：消息 ----
    ("mq", "write", r"(KafkaTemplate|RabbitTemplate|JmsTemplate|RocketMQTemplate|AmqpTemplate)$",
     r"^(send|convertAndSend|syncSend|sendOneWay|convertAndSendAndReceive)$", "framework_contract"),
]

_COMPILED = [(f, a, re.compile(c), re.compile(m), e) for f, a, c, m, e in RULES]


def classify_call(call: str) -> list[dict]:
    """`a.b.C#m` / `a.b.C.m` → 命中的数据访问规则（可多条：家族不同、语义相同）。"""
    cls, sep, meth = call.partition("#")
    if not sep:
        cls, sep, meth = call.rpartition(".")
    if not cls or not meth:
        return []
    # 只按简单类名匹配：包名千变万化，类名是稳定契约
    simple = cls.rsplit(".", 1)[-1]
    hits = []
    for family, access, cre, mre, evidence in _COMPILED:
        if cre.search(simple) and mre.search(meth):
            hits.append({"family": family, "access": access,
                         "class": simple, "method": meth, "evidence": evidence})
    return hits


def scan(fn_decl: dict) -> dict:
    per_unit: dict[str, list[dict]] = defaultdict(list)
    for f in fn_decl.get("functions") or []:
        unit = f"{f.get('class')}#{f.get('method')}"
        calls = list(f.get("internal_calls") or []) + list(f.get("external_calls") or []) \
            + list(f.get("side_effects") or [])
        seen = set()
        for c in calls:
            for hit in classify_call(c):
                key = (hit["family"], hit["access"], hit["class"], hit["method"])
                if key in seen:
                    continue
                seen.add(key)
                per_unit[unit].append({**hit, "call": c})
    return dict(per_unit)


def main() -> int:
    ap = argparse.ArgumentParser(description="数据访问分类检测（家族 + 公共底座）")
    ap.add_argument("--fn", required=True, help="fn_declaration.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    fn = json.loads(Path(args.fn).read_text(encoding="utf-8"))
    per_unit = scan(fn)

    fam = Counter()
    acc = Counter()
    for events in per_unit.values():
        for e in events:
            fam[e["family"]] += 1
            acc[e["access"]] += 1
    out = {
        "schema": "data-access/1",
        "units_with_data_access": len(per_unit),
        "by_family": dict(fam.most_common()),
        "by_access": dict(acc),
        "units": per_unit,
        "limitations": [
            "只认调用目标（类名+方法名）与框架契约；不读 SQL 文本",
            "`execute` 归 write：JDBC 语义上多数是写；纯查询请以 executeQuery 区分",
            "MyBatis 注解 SQL（@Insert/@Update）与 XML 由 xml_extract 另行覆盖",
            "名字模糊的方法不判写（ambiguous 不产生事件）",
        ],
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.json:
        print(json.dumps(out["by_family"], ensure_ascii=False))
    else:
        print(f"单元 {len(per_unit)} 有数据访问 | 家族 {dict(fam.most_common())} | 读写 {dict(acc)}")
        print(f"已写 {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
