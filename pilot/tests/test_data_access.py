"""数据访问分类守卫 —— 只认 Repository 会在陌生项目上瞎掉。

实测（eladmin）：旧检测只看见 spring_data，Redis 的 30 处写读、EntityManager
的 3 处写全部不可见。分类表要把「家族 + 公共底座」都覆盖住。
"""

from __future__ import annotations

import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PILOT))

import data_access as da  # noqa: E402


def _one(call: str):
    hits = da.classify_call(call)
    return hits[0] if hits else None


def test_sql_families_all_covered():
    assert _one("org.springframework.data.jpa.repository.JpaRepository#save")["family"] == "spring_data"
    assert _one("com.x.UserRepository#save")["family"] == "spring_data"
    assert _one("org.springframework.jdbc.core.JdbcTemplate#update")["family"] == "spring_jdbc"
    assert _one("javax.persistence.EntityManager#persist")["family"] == "jpa"
    assert _one("org.apache.ibatis.session.SqlSession#insert")["family"] == "mybatis"
    assert _one("com.baomidou.mybatisplus.core.mapper.BaseMapper#updateById")["family"] == "mybatis_plus"
    # 普通 MyBatis 的 *Mapper 不是 MyBatis-Plus（实测 newbee 的 NewBeeMallOrderItemMapper）
    assert _one("com.x.NewBeeMallOrderItemMapper#insertBatch") is None
    assert _one("org.jooq.DSLContext#insertInto")["family"] == "jooq"


def test_jdbc_is_the_substrate():
    """任何框架最终都落到 JDBC；命中底座时证据类型必须是 jdbc_substrate。"""
    hit = _one("java.sql.PreparedStatement#executeUpdate")
    assert hit["access"] == "write" and hit["evidence"] == "jdbc_substrate"


def test_nosql_and_egress():
    assert _one("org.springframework.data.redis.core.ValueOperations#set")["access"] == "write"
    assert _one("org.springframework.data.mongodb.core.MongoTemplate#insert")["access"] == "write"
    assert _one("org.elasticsearch.client.RestHighLevelClient#index")["access"] == "write"
    assert _one("java.nio.file.Files#writeString")["access"] == "write"
    assert _one("org.springframework.kafka.core.KafkaTemplate#send")["access"] == "write"


def test_derived_delete_is_write_but_plain_query_names_are_not():
    hit = _one("com.x.OrderRepository#deleteByStatus")
    assert hit["access"] == "write" and hit["evidence"] == "derived_name"
    read = _one("com.x.OrderRepository#findByIdAndIsDeletedFalse")
    assert read["access"] == "read", "findBy 里的 Deleted 是属性路径，不是删除"
    assert _one("com.x.Whatever#doSomething") is None
    assert _one("com.x.Util#map") is None


def test_es_new_client_and_jedis_are_covered():
    """实测：spring-data-examples 用 ElasticsearchOperations，nutzboot 用 Jedis。"""
    assert _one("org.springframework.data.elasticsearch.core.ElasticsearchOperations#save")["family"] == "elasticsearch"
    assert _one("org.springframework.data.elasticsearch.core.ElasticsearchOperations#search")["access"] == "read"
    assert _one("co.elastic.clients.elasticsearch.ElasticsearchClient#index")["family"] == "elasticsearch"
    assert _one("redis.clients.jedis.Jedis#set")["family"] == "redis"
    assert _one("redis.clients.jedis.Jedis#get")["access"] == "read"


def test_declared_storage_is_evidence_but_direction_unknown():
    """实体/仓储上的注解与接口继承只能证明「用了哪个存储」，不能冒充读写方向。"""
    model = {"classes": [
        {"fqcn": "com.x.Vet", "annotations": [
            {"type": "org.springframework.data.cassandra.core.mapping.Table", "values": {}}]},
        {"fqcn": "com.x.SysUserMapper", "interfaces": [
            "com.baomidou.mybatisplus.core.mapper.BaseMapper"]},
        {"fqcn": "com.x.Application", "annotations": [
            {"type": "org.apache.ibatis.annotations.MapperScan", "values": {}}]},
    ]}
    sc = da.scan_declared(model)
    assert sc["com.x.Vet"][0]["family"] == "cassandra"
    assert sc["com.x.Vet"][0]["evidence"] == "annotation"
    assert sc["com.x.Vet"][0]["access"] == "unknown"
    assert sc["com.x.SysUserMapper"][0]["family"] == "mybatis_plus"
    assert sc["com.x.SysUserMapper"][0]["evidence"] == "interface"
    # 实测 newbee/ruoyi：Mapper 接口无注解，MyBatis 只体现在 @MapperScan
    assert sc["com.x.Application"][0]["family"] == "mybatis"
