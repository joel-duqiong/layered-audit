"""技术栈支持矩阵 —— 每个常见栈都要有可执行的识别断言。

这不是「我们声称支持」,而是「给一条该栈的典型调用/类名,分类器必须认得」。
矩阵覆盖：RPC(Dubbo/Feign)、JAX-RS、各 ORM、缓存/搜索/对象存储、
消息、定时任务、以及分层命名的各家写法。

任何一条红了，说明「支持」是假的。
"""

from __future__ import annotations

import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PILOT))
sys.path.insert(0, str(_PILOT / "engine"))

import data_access as da  # noqa: E402
import external_calls as ec  # noqa: E402
import triggers as tg  # noqa: E402
from engine import conventions as cv  # noqa: E402


def _da(call: str) -> dict:
    hits = da.classify_call(call)
    return hits[0] if hits else {}


def _ec(call: str) -> dict:
    hits = ec.classify_call(call)
    return hits[0] if hits else {}


def _trig(model: dict) -> dict:
    return tg.scan(model).get("by_family") or {}


def _cls(**kw) -> dict:
    base = {"fqcn": "x.Y", "annotations": [], "interfaces": [], "superclass": None, "methods": []}
    base.update(kw)
    return {"classes": [base]}


# ---------------------------------------------------------------- 数据访问
def test_orm_families_are_all_recognized():
    cases = {
        "org.springframework.data.jpa.repository.JpaRepository#save": "spring_data",
        "javax.persistence.EntityManager#persist": "jpa",
        "org.hibernate.Session#save": "jpa",
        "org.springframework.jdbc.core.JdbcTemplate#update": "spring_jdbc",
        "java.sql.PreparedStatement#executeUpdate": "jdbc",
        "org.apache.ibatis.session.SqlSession#insert": "mybatis",
        "com.baomidou.mybatisplus.core.mapper.BaseMapper#insert": "mybatis_plus",
        "org.jooq.DSLContext#insertInto": "jooq",
        "org.beetl.sql.core.SQLManager#insert": "beetlsql",
        "com.jfinal.plugin.activerecord.Db#save": "jfinal",
        "org.nutz.dao.Dao#insert": "nutz",
        "com.jfinal.plugin.activerecord.Db#query": "jfinal",
        "com.jfinal.plugin.activerecord.Model#save": "jfinal",
        "org.springframework.data.mongodb.core.MongoTemplate#insert": "mongo",
        "org.springframework.data.redis.core.ValueOperations#set": "redis",
        "org.elasticsearch.client.RestHighLevelClient#index": "elasticsearch",
    }
    for call, family in cases.items():
        assert _da(call).get("family") == family, (call, _da(call))


def test_derived_query_and_delete_names():
    assert _da("com.baomidou.mybatisplus.core.mapper.BaseMapper#deleteById")["access"] == "write"
    assert _da("com.baomidou.mybatisplus.core.mapper.BaseMapper#selectById")["access"] == "read"
    # 普通 *Mapper 的框架归属未知（可能是经典 MyBatis），不冒充 MyBatis-Plus
    assert _da("x.OrderMapper#deleteById") == {}


# ---------------------------------------------------------------- 跨系统
def test_rpc_and_http_clients_are_recognized():
    cases = {
        "org.apache.dubbo.config.ReferenceConfig#get": "rpc",
        "org.apache.dubbo.config.spring.context.annotation.DubboBootstrap#start": "rpc",
        "org.springframework.web.client.RestTemplate#exchange": "http",
        "javax.ws.rs.client.WebTarget#request": "http",
        "okhttp3.OkHttpClient#newCall": "http",
        "org.springframework.kafka.core.KafkaTemplate#send": "mq",
        "org.springframework.amqp.rabbit.core.RabbitTemplate#convertAndSend": "mq",
        "software.amazon.awssdk.services.s3.S3Client#putObject": "object_storage",
        "com.jcraft.jsch.ChannelSftp#put": "ftp",
        "java.net.DatagramSocket#send": "socket",
    }
    for call, family in cases.items():
        assert _ec(call).get("family") == family, (call, _ec(call))
    assert _ec("java.net.DatagramSocket#send")["protocol"] == "udp"


def test_declarative_clients_are_recognized():
    """Feign 与 Dubbo 的客户端是**声明**出来的，方法名任意 —— 只能按注解认。"""
    model = {"classes": [
        {"fqcn": "a.PayClient", "methods": [], "fields": [],
         "annotations": [{"type": "org.springframework.cloud.openfeign.FeignClient",
                          "values": {"name": "pay-svc", "url": "https://pay.example.com"}}]},
        {"fqcn": "a.OrderSvc", "annotations": [], "methods": [],
         "fields": [{"name": "payApi", "type": "a.PayApi",
                     "annotations": [{"type": "org.apache.dubbo.config.annotation.DubboReference"}]}]},
    ]}
    rep = ec.scan(model)
    assert rep["a.PayClient"][0]["family"] == "http"
    assert rep["a.PayClient"][0]["destination"] == "pay.example.com"
    assert rep["a.OrderSvc"][0]["family"] == "rpc"


# ---------------------------------------------------------------- 自运行任务
def test_scheduler_families_are_recognized():
    assert _trig(_cls(methods=[{"name": "x", "annotations": [
        {"type": "org.springframework.scheduling.annotation.Scheduled"}]}])) == {"spring_scheduled": 1}
    assert _trig(_cls(methods=[{"name": "x", "annotations": [{"type": "com.xxl.job.core.handler.annotation.XxlJob"}]}])) == {"xxl_job": 1}
    assert _trig(_cls(methods=[{"name": "x", "annotations": [{"type": "net.javacrumbs.shedlock.spring.annotation.SchedulerLock"}]}])) == {"shedlock": 1}
    assert _trig(_cls(interfaces=["org.quartz.Job"])) == {"quartz": 1}
    assert _trig(_cls(superclass="org.springframework.scheduling.quartz.QuartzJobBean")) == {"quartz": 1}
    assert _trig(_cls(interfaces=["com.dangdang.ddframe.job.api.simple.SimpleJob"])) == {"elastic_job": 1}
    assert _trig(_cls(interfaces=[
        "org.apache.shardingsphere.elasticjob.simple.job.SimpleJob"])) == {"elastic_job": 1}
    assert _trig(_cls(interfaces=["tech.powerjob.worker.core.processor.BasicProcessor"])) == {"powerjob": 1}
    # 匿名 new TimerTask(){}（实测 RuoYi AsyncFactory）没有具名子类，只能靠实例化证据
    assert _trig(_cls(methods=[{"name": "make", "calls": ["java.util.TimerTask#<new>"]}])) == {"timer": 1}
    assert _trig(_cls(methods=[{"name": "go", "calls": ["java.util.Timer#schedule"]}])) == {"timer": 1}
    assert _trig(_cls(interfaces=["org.springframework.batch.core.step.tasklet.Tasklet"])) == {"spring_batch": 1}
    # 2.7 指南只写 JobBuilder/StepBuilder，没有 Tasklet 实现（实测 gs-batch-processing）
    assert _trig(_cls(methods=[{"name": "job", "calls": [
        "org.springframework.batch.core.job.builder.JobBuilder#build"]}])) == {"spring_batch": 1}
    # Quartz 也有 JobBuilder（实测 RuoYi 曾误判）；批处理只认 springframework.batch 包
    assert _trig(_cls(methods=[{"name": "quartz", "calls": [
        "org.quartz.JobBuilder#newJob"]}])) == {}
    assert _trig(_cls(methods=[{"name": "on", "annotations": [
        {"type": "org.springframework.kafka.annotation.KafkaListener"}]}])) == {"listener": 1}
    # 编程式接线：new SimpleMessageListenerContainer + setMessageListener（实测 gs rabbitmq）
    assert _trig(_cls(methods=[{"name": "wire", "calls": [
        "org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer#setMessageListener"]}])) \
        == {"listener": 1}


def test_websocket_declared_config_is_evidence():
    """STOMP 端点只在配置类里接线，方法体没有 sendMessage（实测 gs STOMP 指南）。"""
    model = _cls(
        interfaces=["org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer"],
        annotations=[{"type": "org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker"}])
    rep = ec.scan(model)
    fams = {e["family"] for e in rep["x.Y"]}
    assert fams == {"websocket"}


# ---------------------------------------------------------------- 分层命名
def test_layer_naming_covers_enterprise_variants():
    cases = {
        "OrderController": "HTTP_ENTRY",
        "OrderResource": "HTTP_ENTRY",       # JAX-RS
        "OrderAction": "HTTP_ENTRY",         # Struts
        "OrderServiceImpl": "SVC_OP",
        "OrderManager": "SVC_OP",            # 阿里系
        "OrderFacade": "SVC_OP",
        "OrderBiz": "SVC_OP",
        "OrderRepositoryImpl": "REPO_OP",
        "OrderMapper": "REPO_OP",            # MyBatis（接口）
        "OrderDao": "REPO_OP",
        "OrderGateway": "REPO_OP",
        "OrderStore": "REPO_OP",
    }
    for name, layer in cases.items():
        kind = "interface" if name.endswith(("Mapper", "Dao")) else "class"
        assert cv.layer_of(name, kind) == layer, (name, cv.layer_of(name, kind))
