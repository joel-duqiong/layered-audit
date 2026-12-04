"""跨系统调用守卫 —— 数据不在本机时，代码一定在跟某个对端说话。

方法同数据访问：先归类家族，再落到协议底座（TCP/UDP）。
实测 eladmin：用的是 SCP/SSH 与 S3 —— 只认 RestTemplate 的话会一个都看不到。
"""

from __future__ import annotations

import sys
from pathlib import Path

_PILOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_PILOT))

import external_calls as ec  # noqa: E402


def _hit(call: str) -> dict:
    hits = ec.classify_call(call)
    return hits[0] if hits else {}


def test_http_rpc_mq_families():
    assert _hit("org.springframework.web.client.RestTemplate#getForObject")["family"] == "http"
    assert _hit("org.springframework.web.client.RestClient#retrieve")["family"] == "http"
    assert _hit("okhttp3.OkHttpClient#newCall")["family"] == "http"
    assert _hit("org.apache.dubbo.config.ReferenceConfig#get")["family"] == "rpc"
    assert _hit("org.springframework.kafka.core.KafkaTemplate#send")["family"] == "mq"
    # AMQP 原生 Channel（实测 nutzboot rabbitmq：channel().basicPublish）
    assert _hit("com.rabbitmq.client.Channel#basicPublish")["family"] == "mq"
    assert _hit("io.netty.channel.Channel#write") == {}, "netty 的 Channel#write 不是 AMQP，不许误收"


def test_raw_sockets_hit_the_substrate():
    tcp = _hit("java.net.Socket#connect")
    assert tcp["protocol"] == "tcp" and tcp["evidence"] == "substrate"
    udp = _hit("java.net.DatagramSocket#send")
    assert udp["protocol"] == "udp"


def test_ssh_and_object_storage_are_families():
    """eladmin 实际用的就是这两个。"""
    assert _hit("me.zhengjie.modules.maint.util.ExecuteShellUtil#execute")["family"] == "ssh"
    assert _hit("software.amazon.awssdk.services.s3.S3Client#putObject")["family"] == "object_storage"


def test_destination_only_from_literal_urls():
    rep = ec.scan({"classes": [{"fqcn": "a.B", "methods": [{
        "name": "call",
        "calls": ["org.springframework.web.client.RestTemplate#exchange"],
        "urls": ["https://api.example.com/v1/pay"],
    }]}]})
    ev = rep["a.B#call"][0]
    assert ev["destination"] == "api.example.com"

    rep2 = ec.scan({"classes": [{"fqcn": "a.B", "methods": [{
        "name": "call",
        "calls": ["org.springframework.web.client.RestTemplate#exchange"],
    }]}]})
    assert "destination" not in rep2["a.B#call"][0], "没有字面量就不许编目的地"
