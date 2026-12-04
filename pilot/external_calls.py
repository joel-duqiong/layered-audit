#!/usr/bin/env python3
"""跨系统调用分类 —— 数据不在本机时，代码一定在跟某个「对端」说话。

与数据访问同一套方法：**先归纳家族，再找协议底座**，不是一个框架试一次。

  应用层       HTTP / RPC(Dubbo/gRPC/Thrift) / MQ(Kafka/Rabbit/Rocket/Pulsar) /
               WebSocket / FTP
  传输层底座   TCP（HTTP、RPC、MQ、WS、FTP 全部）、UDP（Datagram*）
  裸套接字     Socket / SocketChannel / DatagramSocket —— 底座本身就在代码里

输出两类事实：
  · family + protocol      谁在跨系统说话、走什么协议
  · destination            能从字面量里读到的目的地（URL 的 host）；读不到就留空，不猜
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

# (family, protocol, class_re, method_re, evidence)
RULES: list[tuple[str, str, str, str, str]] = [
    # ---- HTTP 客户端 ----
    ("http", "tcp", r"(RestTemplate|RestClient|WebClient|OkHttpClient|HttpClient|HttpURLConnection|FeignClient|Retrofit|CloseableHttpClient)$",
     r"^(execute|exchange|retrieve|uri|get|post|getForObject|getForEntity|postForObject|postForEntity|put|patch|delete|send|sendAsync|newCall|openConnection|url)$",
     "framework_contract"),
    # ---- RPC ----
    ("rpc", "tcp", r"(ReferenceConfig|ManagedChannel|ThriftClient|HessianProxyFactory|DubboBootstrap)$",
     r"^.*$", "framework_contract"),
    # ---- JAX-RS 客户端（Jersey / RESTEasy / CXF 通用）----
    ("http", "tcp", r"(WebTarget|Invocation\.Builder|InvocationBuilder)$",
     r"^(request|get|post|put|delete|invoke|build)$", "framework_contract"),
    # ---- MQ：家族不同，底座同是 TCP ----
    ("mq", "tcp", r"(KafkaTemplate|RabbitTemplate|JmsTemplate|RocketMQTemplate|PulsarTemplate|AmqpTemplate|StreamBridge)$",
     r"^(send|convertAndSend|syncSend|sendAsync|sendOneWay|sendAndReceive|convertSendAndReceive)$",
     "framework_contract"),
    # AMQP 原生 Channel：实测 nutzboot rabbitmq 用 channel().basicPublish 直发。
    # 类名 Channel 很泛，但方法名是 AMQP 专有，按方法收紧不误收 netty。
    ("mq", "tcp", r"^Channel$", r"^(basicPublish|basicConsume|basicAck|basicNack|basicReject|basicQos)$",
     "framework_contract"),
    # ---- WebSocket ----
    ("websocket", "tcp", r"(WebSocketClient|WebSocketSession|StandardWebSocketClient)$",
     r"^(execute|sendMessage|send|doHandshake)$", "framework_contract"),
    # ---- FTP / SFTP ----
    ("ftp", "tcp", r"(FTPClient|SFTPClient|ChannelSftp|JSch)$",
     r"^(store|storeFile|put|retrieve|upload|download|get)$", "framework_contract"),
    # ---- SSH / SCP：远程执行命令或传文件 ----
    ("ssh", "tcp", r"(ScpClientUtil|ShellUtil|ExecuteShellUtil|SshClient|Session|ChannelExec|ChannelShell)$",
     r"^(execute|exec|scp|put|get|connect|open)$", "framework_contract"),
    # ---- 对象存储（S3 / MinIO / OSS / COS）----
    ("object_storage", "tcp", r"(S3Client|AmazonS3|MinioClient|OssClient|CosClient|BlobServiceClient)$",
     r"^(putObject|getObject|deleteObject|removeObject|upload|download|copyObject)$", "framework_contract"),
    # ---- 邮件 ----
    ("mail", "tcp", r"(JavaMailSender|JavaMailSenderImpl|MailSender|MimeMessage)$",
     r"^(send|sendMessage)$", "framework_contract"),
    # ---- 裸套接字：底座本身 ----
    ("socket", "tcp", r"(Socket|SocketChannel|ServerSocket|AsynchronousSocketChannel)$",
     r"^(connect|write|read|getOutputStream|getInputStream|send)$", "substrate"),
    ("socket", "udp", r"(DatagramSocket|DatagramChannel|DatagramPacket|MulticastSocket)$",
     r"^(send|receive|write|read)$", "substrate"),
]

_COMPILED = [(f, p, re.compile(c), re.compile(m), e) for f, p, c, m, e in RULES]

# WebSocket 的「声明证据」：STOMP/原生端点用配置接口接线，没有可抓的客户端调用
WEBSOCKET_IFACES = {
    "org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer",
    "org.springframework.web.socket.config.annotation.WebSocketConfigurer",
    "org.springframework.web.socket.WebSocketHandler",
}
WEBSOCKET_ANNOTATIONS = {"EnableWebSocket", "EnableWebSocketMessageBroker"}


def _split(call: str) -> tuple[str, str]:
    cls, sep, meth = call.partition("#")
    if not sep:
        cls, sep, meth = call.rpartition(".")
    return (cls.rsplit(".", 1)[-1], meth) if cls and meth else ("", "")


def classify_call(call: str) -> list[dict]:
    simple, meth = _split(call)
    if not simple:
        return []
    hits = []
    for family, protocol, cre, mre, evidence in _COMPILED:
        if cre.search(simple) and mre.search(meth):
            proto = "udp" if simple.startswith(("Datagram", "Multicast")) else protocol
            hits.append({"family": family, "protocol": proto,
                         "class": simple, "method": meth, "evidence": evidence})
    return hits


def _hosts(urls: list[str]) -> list[str]:
    out = []
    for u in urls or []:
        try:
            h = urlparse(u).hostname
        except ValueError:
            h = None
        if h and h not in out:
            out.append(h)
    return out


def scan(model: dict) -> dict:
    units: dict[str, list[dict]] = {}
    for c in model.get("classes") or []:
        fq = c.get("fqcn", "")
        # 声明式 WebSocket：STOMP 端点靠实现 WebSocketMessageBrokerConfigurer /
        # @EnableWebSocketMessageBroker 接线，方法体里没有 sendMessage 可抓。
        ifaces = {str(i) for i in c.get("interfaces") or []}
        ws_ifaces = {i for i in ifaces if i in WEBSOCKET_IFACES}
        for i in sorted(ws_ifaces):
            units.setdefault(fq, []).append({
                "family": "websocket", "protocol": "tcp", "class": i.rsplit(".", 1)[-1],
                "method": "<declared>", "evidence": "interface"})
        for a in c.get("annotations") or []:
            simple = str(a.get("type", "")).rsplit(".", 1)[-1]
            if simple in WEBSOCKET_ANNOTATIONS:
                units.setdefault(fq, []).append({
                    "family": "websocket", "protocol": "tcp", "class": simple,
                    "method": "<declared>", "evidence": "annotation"})
        # 声明式客户端：Feign 的方法是任意命名的，只能靠类上的 @FeignClient 认
        for a in c.get("annotations") or []:
            simple = str(a.get("type", "")).rsplit(".", 1)[-1]
            if simple == "FeignClient":
                vals = a.get("values") or {}
                url = str(vals.get("url") or "").strip('"')
                dest = urlparse(url).hostname if url.startswith(("http://", "https://")) else \
                    str(vals.get("name") or "").strip('"')
                units.setdefault(fq, []).append({
                    "family": "http", "protocol": "tcp", "class": "FeignClient",
                    "method": "<client>", "evidence": "annotation",
                    **({"destination": dest} if dest else {})})
        # 声明式 RPC 引用：字段上的 @DubboReference / @Reference(dubbo)
        for f in c.get("fields") or []:
            for a in f.get("annotations") or []:
                typ = str(a.get("type", ""))
                simple = typ.rsplit(".", 1)[-1]
                if simple == "DubboReference" or (simple == "Reference" and "dubbo" in typ):
                    units.setdefault(fq, []).append({
                        "family": "rpc", "protocol": "tcp", "class": "DubboReference",
                        "method": f.get("name", "<field>"), "evidence": "annotation"})
        for m in c.get("methods") or []:
            unit = f"{c['fqcn']}#{m.get('name')}"
            events = []
            seen = set()
            for call in m.get("calls") or []:
                for hit in classify_call(call):
                    key = (hit["family"], hit["protocol"], hit["class"], hit["method"])
                    if key in seen:
                        continue
                    seen.add(key)
                    events.append({**hit, "call": call})
            if events:
                hosts = _hosts(m.get("urls") or [])
                if hosts:
                    for e in events:
                        e["destination"] = hosts[0] if len(hosts) == 1 else hosts
                units[unit] = events
    return units


def main() -> int:
    ap = argparse.ArgumentParser(description="跨系统调用分类（家族 + 协议底座）")
    ap.add_argument("--spoon", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    model = json.loads(Path(args.spoon).read_text(encoding="utf-8"))
    units = scan(model)
    fam = Counter(e["family"] for evs in units.values() for e in evs)
    proto = Counter(e["protocol"] for evs in units.values() for e in evs)
    hosts = sorted({str(e["destination"]) for evs in units.values() for e in evs if e.get("destination")})
    out = {
        "schema": "external-calls/1",
        "units_with_external_calls": len(units),
        "by_family": dict(fam.most_common()),
        "by_protocol": dict(proto.most_common()),
        "destinations": hosts,
        "units": units,
        "limitations": [
            "只认框架客户端类与协议底座；自定义封装会落空",
            "目的地只从字面量 URL 取 host；拼接出来的地址留空，不猜",
            "MQ 的 topic/queue 未提取（通常来自配置或拼接）",
        ],
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"单元 {len(units)} | 家族 {dict(fam.most_common())} | 协议 {dict(proto.most_common())}"
          f" | 目的地 {len(hosts)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
