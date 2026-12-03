"""技术栈真实运行矩阵：每个家族至少一个真实开源项目，跑通并断言被检出。

用法：
  python3 tools/stack_runs.py            # 跑全部条目并打印矩阵
  python3 tools/stack_runs.py dubbo      # 只跑名字匹配的条目
  python3 tools/stack_runs.py --list

判定：某个条目 FAIL 当且仅当「期望家族」没有出现在三份产物（data_access /
external_calls / triggers）的 by_family 里；项目没下载/导出失败也记 FAIL（缺证据）。
产物缺失不自动补跑审计以外的步骤，下载由人工/脚本保证 —— 这里是门禁，不是万能器。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "spoon-export"
AUDIT = ROOT / "pilot" / "engine" / "audit_entry.py"

# (名字, 仓库路径, 期望 data_access 家族, 期望 external 家族, 期望 triggers 家族)
# 空列表 = 该维度不作断言（项目本就不涉及）。
TARGETS: list[tuple[str, str, list[str], list[str], list[str]]] = [
    # ---- 已有生产项目（Spring 系）----
    ("spring-boot-jpa-jiuyan", "/Users/june/jiuyan", ["spring_data"], [], []),
    ("spring-boot-jpa-eladmin", "/tmp/eladmin", ["jpa", "spring_data", "redis"], [], []),
    ("spring-boot-mybatis-newbee", "/tmp/newbee", ["mybatis"], [], []),
    ("spring-boot-mybatis-ruoyi", "/tmp/ruoyi", ["mybatis"], [],
     ["quartz", "timer", "executor"]),
    # ---- 其他 Web 生态 ----
    ("jfinal-demo", "/tmp/stacks/jfinal-demo", ["jfinal"], [], []),
    ("quarkus-getting-started", "/tmp/qk/getting-started", [], [], []),
    ("nutz-mvc", "/tmp/nutzboot/nutzboot-demo/nutzboot-demo-simple/nutzboot-demo-simple-mvc",
     [], [], []),
    ("nutz-dao", "/tmp/nutzboot/nutzboot-demo/nutzboot-demo-simple/nutzboot-demo-simple-dao",
     ["nutz"], [], []),
    ("solon-auth", "/tmp/solon-ex/3.Solon-Web/demo3031-auth", [], [], []),
    # ---- 数据访问 ----
    ("spring-jdbc-guide", "/tmp/stacks/gs-relational-data-access/complete", ["spring_jdbc"], [], []),
    ("raw-jdbc-si-derby", "/tmp/stacks/si-samples/intermediate/stored-procedures-derby",
     ["jdbc"], [], []),
    ("mybatis-plus-quickstart",
     "/tmp/stacks/mybatis-plus-samples/mybatis-plus-sample-quickstart",
     ["mybatis_plus"], [], []),
    ("jooq-biking2", "/tmp/stacks/biking2", ["jooq", "file"], [], []),
    ("beetlsql", "/tmp/nutzboot/nutzboot-demo/nutzboot-demo-simple/nutzboot-demo-simple-beetlsql",
     ["beetlsql"], [], []),
    ("mongodb-template", "/tmp/stacks/spring-data-examples/mongodb/transactions",
     ["mongo"], [], []),
    ("redis-jedis-nutzboot",
     "/tmp/nutzboot/nutzboot-demo/nutzboot-demo-simple/nutzboot-demo-simple-redis",
     [], [], []),   # 该演示只做 info/ping 健康检查，不产生读写事件（不作为 redis 读写证据）
    ("elasticsearch-example",
     "/tmp/stacks/spring-data-examples/elasticsearch/example", ["elasticsearch"], [], []),
    ("cassandra-guide", "/tmp/stacks/gs-accessing-data-cassandra/complete", ["cassandra"], [], []),
    # ---- 跨系统 ----
    ("http-client-guide", "/tmp/stacks/gs-consuming-rest/complete", [], ["http"], []),
    ("feign-eureka", "/tmp/stacks/feign-eureka/client", [], ["http"], []),
    ("dubbo-samples-annotation",
     "/tmp/stacks/dubbo-samples/2-advanced/dubbo-samples-annotation", [], ["rpc"], []),
    ("kafka-sample", "/tmp/stacks/spring-kafka/samples/sample-01", ["mq"], ["mq"], ["listener"]),
    ("rabbitmq-guide", "/tmp/stacks/gs-messaging-rabbitmq/complete", [], ["mq"], ["listener"]),
    ("rabbitmq-native-channel",
     "/tmp/nutzboot/nutzboot-demo/nutzboot-demo-simple/nutzboot-demo-simple-rabbitmq",
     [], ["mq"], []),
    ("websocket-guide", "/tmp/stacks/gs-messaging-stomp-websocket/complete", [], ["websocket"], []),
    ("ftp-commons-net", "/tmp/stacks/commons-net", [], ["ftp"], []),
    ("mail-xxl-job-admin", "/tmp/stacks/xxl-job/xxl-job-admin", [], ["mail"], []),
    ("ssh-sshj", "/tmp/stacks/sshj/examples", [], ["ssh"], []),
    ("object-storage-minio", "/tmp/stacks/minio-aws3-storage-rest-api", [], ["object_storage"], []),
    ("socket-dnsjava", "/tmp/stacks/dnsjava", [], ["socket"], []),
    ("grpc-examples", "/tmp/stacks/grpc-java/examples", [], ["rpc"], []),
    ("thrift-nutzboot",
     "/tmp/nutzboot/nutzboot-demo/nutzboot-demo-simple/nutzboot-demo-simple-thrift-server",
     [], [], []),
    ("rocketmq-producer",
     "/tmp/stacks/rocketmq-spring/rocketmq-spring-boot-samples/rocketmq-produce-demo",
     ["mq"], ["mq"], []),
    ("jms-guide", "/tmp/stacks/gs-messaging-jms/complete", ["mq"], ["mq"], []),
    ("micronaut-sample", "/tmp/stacks/sample-micronaut-applications", [], [], []),
    ("struts-annotations", "/tmp/stacks/struts-examples/annotations", [], [], []),
    # ---- 调度 ----
    ("scheduled-guide", "/tmp/stacks/gs-scheduling-tasks-maven/complete", [], [],
     ["spring_scheduled"]),
    ("async-guide", "/tmp/stacks/gs-async-method/complete", [], [], ["async"]),
    ("xxl-job-executor",
     "/tmp/stacks/xxl-job/xxl-job-executor-samples/xxl-job-executor-sample-springboot",
     [], [], ["xxl_job"]),
    ("elasticjob-example",
     "/tmp/stacks/elasticjob/examples/elasticjob-example-springboot", [], [], ["elastic_job"]),
    ("powerjob-worker-samples", "/tmp/stacks/powerjob/powerjob-worker-samples", [], [],
     ["powerjob"]),
    ("shedlock-example", "/tmp/stacks/shedlock-example", [], [], ["shedlock"]),
    ("spring-batch-guide", "/tmp/stacks/gs-batch-processing/complete", [], [], ["spring_batch"]),
    # PRD 端到端样例：仓库自带字段级设计文档 + Flyway 迁移 + 多模块 Java 代码
    ("aituan-prd", "/tmp/stacks/aituan/services", ["spring_jdbc"], [], []),
    # 文档+代码同仓：题库后端（PRD + API + 库表设计 + schema.sql）
    ("question-bank-prd", "/tmp/stacks/question-bank-backend", ["mybatis_plus"], [], []),
    # 文档+代码同仓：活动平台（库表设计文档 + 单文件 DDL）
    ("activity-platform-doc", "/tmp/stacks/activity-platform", [], [], []),
    # API 文档（参数表）→ L2 规则：newbee-mall 的 docs/API.md
    ("newbee-api-prd", "/tmp/newbee", ["mybatis"], [], []),
]

# 额外输入（文档/迁移）——只有能证明「文档 → 判据」的条目才给
EXTRA_ARGS = {
    "aituan-prd": ["--docs", "/tmp/stacks/aituan/docs/stage1/数据库表设计.md",
                   "--migrations", "/tmp/stacks/aituan/database/migrations"],
    "question-bank-prd": [
        "--docs",
        "/tmp/stacks/question-bank-backend/docs/产品需求文档（PRD）.md",
        "/tmp/stacks/question-bank-backend/docs/数据库表设计.md",
        "/tmp/stacks/question-bank-backend/docs/API.md",
        "--migrations", "/tmp/stacks/question-bank-backend/docs/sql"],
    "activity-platform-doc": [
        "--docs",
        "/tmp/stacks/activity-platform/activity-platform-document/src/main/document/04库表设计.md",
        "--migrations",
        "/tmp/stacks/activity-platform/activity-platform-provider/src/main/resources/activity-platform.sql"],
    "newbee-api-prd": ["--docs", "/tmp/newbee/docs/API.md"],
}
# 文档业务判据下界（实测 158，取 100）
MIN_DOC_ORACLES = {"aituan-prd": 100, "question-bank-prd": 2, "newbee-api-prd": 30}

# 入口绑定下界：只对「有 HTTP 入口」的样本声明；数字取实测绑定数（宁低勿高）。
MIN_OPS = {
    "quarkus-getting-started": 2,
    "nutz-mvc": 2,
    "solon-auth": 23,
    "micronaut-sample": 1,
}


def _java() -> str:
    home = os.environ.get("JAVA_HOME")
    return str(Path(home) / "bin" / "java") if home else "java"


def _export_spoon(repo: Path, spoon: Path) -> tuple[bool, str]:
    cp = TOOLS / "target" / "classes"
    cp_txt = TOOLS / "cp.txt"
    if not cp_txt.exists():
        return False, "spoon-export cp.txt 缺失"
    classpath = f"{cp}:{cp_txt.read_text().strip()}"
    try:
        r = subprocess.run([_java(), "-cp", classpath, "Export", str(repo), str(spoon), "21"],
                           capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return False, "Spoon 导出超时"
    return spoon.exists(), (r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr) else ""


def _families(out: Path) -> dict[str, set[str]]:
    fam: dict[str, set[str]] = {"data": set(), "ext": set(), "trig": set()}
    up = out / "upstream"
    for key, name in (("data", "data_access"), ("ext", "external_calls"), ("trig", "triggers")):
        p = up / f"{name}.json"
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            fam[key] = set((d.get("by_family") or {}).keys())
    return fam


def run_target(name: str, repo_s: str, want_data, want_ext, want_trig) -> dict:
    repo = Path(repo_s)
    out = Path("/tmp/audits/stacks") / name
    spoon = Path("/tmp/spoon-stacks") / f"{name}.json"
    spoon.parent.mkdir(parents=True, exist_ok=True)
    if not repo.exists():
        return {"name": name, "status": "MISSING_REPO", "detail": repo_s}
    if not spoon.exists():
        ok, detail = _export_spoon(repo, spoon)
        if not ok:
            return {"name": name, "status": "EXPORT_FAIL", "detail": detail}
    r = subprocess.run([sys.executable, str(AUDIT), "--repo", str(repo), "--out", str(out),
                        "--spoon", str(spoon), *EXTRA_ARGS.get(name, [])],
                       capture_output=True, text=True, timeout=1800)
    fam = _families(out)
    missing = []
    for key, want in (("data", want_data), ("ext", want_ext), ("trig", want_trig)):
        miss = [w for w in want if w not in fam[key]]
        if miss:
            missing.append(f"{key}:{'/'.join(miss)}")
    net_p = out / "upstream" / "relation_net.json"
    ops = 0
    if net_p.exists():
        ops = len(json.loads(net_p.read_text(encoding="utf-8")).get("bindings") or {})
    fn_p = out / "upstream" / "fn_declaration.json"
    funcs = len(json.loads(fn_p.read_text(encoding="utf-8")).get("functions") or []) \
        if fn_p.exists() else 0
    if funcs == 0:
        missing.append("code:0")  # 没有可审计的 Java 代码 = 空跑，不算 PASS
    if name in MIN_OPS and ops < MIN_OPS[name]:
        missing.append(f"ops:{ops}<{MIN_OPS[name]}")
    doc_oracles = 0
    harv_p = out / "oracles_harvested.json"
    if harv_p.exists():
        doc_oracles = sum(1 for o in json.loads(harv_p.read_text(encoding="utf-8")).get("oracles") or []
                          if (o.get("source") or {}).get("kind") == "document")
    if name in MIN_DOC_ORACLES and doc_oracles < MIN_DOC_ORACLES[name]:
        missing.append(f"doc_oracles:{doc_oracles}<{MIN_DOC_ORACLES[name]}")
    status = "PASS" if not missing else "FAIL"
    return {"name": name, "status": status,
            "detail": "" if not missing else "; ".join(missing),
            "ops": ops, "funcs": funcs, "doc_oracles": doc_oracles,
            "detected": {k: sorted(v) for k, v in fam.items()}}


def main(argv: list[str]) -> int:
    if "--list" in argv:
        for t in TARGETS:
            print(t[0], t[1])
        return 0
    pattern = argv[0] if argv else ""
    rows = []
    for name, repo, wd, we, wt in TARGETS:
        if pattern and not re.search(pattern, name):
            continue
        row = run_target(name, repo, wd, we, wt)
        rows.append(row)
        print(f"{row['status']:<12} {row['name']:<32} {row['detail'][:100]}")
    bad = [r for r in rows if r["status"] != "PASS"]
    print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
    out = Path("/tmp/audits/stack_runs.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
