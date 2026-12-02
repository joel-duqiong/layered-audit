#!/usr/bin/env python3
"""自运行任务识别 —— 没人调用它们，它们自己会跑。

与「被 HTTP 入口调」不同，这类代码的入口是**调度器**：定时器、消息监听、异步执行器。
漏掉它们，「这段代码永远不跑」的判断就是错的。

家族（按调度器归，不按业务命名）：
  spring_scheduled   @Scheduled
  async              @Async
  quartz             implements org.quartz.Job（execute(JobExecutionContext)）
  xxl_job            @XxlJob
  elastic_job        implements SimpleJob / DataflowJob / ScriptJob
  listener           @KafkaListener / @RabbitListener / @JmsListener / @EventListener / @StreamListener
  timer              extends java.util.TimerTask
  executor           调用 ScheduledExecutorService#schedule*
  spring_batch       注解 @JobScope / @StepScope（批处理作用域）

证据分级：annotation（注解声明）/ interface（实现的调度接口）/ superclass（继承定时器基类）
         / call（运行时才注册的调度调用）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ANNOTATION_FAMILIES = {
    "Scheduled": "spring_scheduled",
    "Async": "async",
    "SchedulerLock": "shedlock",
    "XxlJob": "xxl_job",
    "PowerJobHandler": "powerjob",
    "JobScope": "spring_batch",
    "StepScope": "spring_batch",
    "KafkaListener": "listener",
    "RabbitListener": "listener",
    "JmsListener": "listener",
    "EventListener": "listener",
    "StreamListener": "listener",
    "RocketMQMessageListener": "listener",
}

INTERFACE_FAMILIES = {
    "org.quartz.Job": "quartz",
    "org.quartz.StatefulJob": "quartz",
    "com.dangdang.ddframe.job.api.simple.SimpleJob": "elastic_job",
    "com.dangdang.ddframe.job.api.dataflow.DataflowJob": "elastic_job",
    "com.dangdang.ddframe.job.api.script.ScriptJob": "elastic_job",
    "org.springframework.batch.core.step.tasklet.Tasklet": "spring_batch",
    "tech.powerjob.worker.core.processor.BasicProcessor": "powerjob",
    "com.github.kfcfans.powerjob.worker.core.processor.BasicProcessor": "powerjob",
}

SUPERCLASS_FAMILIES = {
    "java.util.TimerTask": "timer",
    # Spring 封装的 Quartz 基类：eladmin 等大量项目用继承而不是 implements Job
    "org.springframework.scheduling.quartz.QuartzJobBean": "quartz",
}

RE_SCHEDULER = re.compile(r"ScheduledExecutorService$")
RE_SCHEDULE_METHOD = re.compile(r"^(schedule|scheduleAtFixedRate|scheduleWithFixedDelay)$")


def _simple(name: str) -> str:
    return str(name or "").rsplit(".", 1)[-1]


def scan(model: dict) -> dict:
    units: list[dict] = []
    for c in model.get("classes") or []:
        fq = c.get("fqcn", "")
        ifaces = [str(i) for i in c.get("interfaces") or []]
        superclass = str(c.get("superclass") or "")

        for iface, family in INTERFACE_FAMILIES.items():
            if iface in ifaces:
                units.append({"unit": fq, "family": family, "evidence": "interface",
                              "detail": iface})
        for base, family in SUPERCLASS_FAMILIES.items():
            if superclass == base:
                units.append({"unit": fq, "family": family, "evidence": "superclass",
                              "detail": base})

        for a in c.get("annotations") or []:
            fam = ANNOTATION_FAMILIES.get(_simple(a.get("type")))
            if fam:
                units.append({"unit": fq, "family": fam, "evidence": "annotation",
                              "detail": _simple(a.get("type"))})

        for m in c.get("methods") or []:
            for a in m.get("annotations") or []:
                fam = ANNOTATION_FAMILIES.get(_simple(a.get("type")))
                if fam:
                    units.append({"unit": f"{fq}#{m.get('name')}", "family": fam,
                                  "evidence": "annotation", "detail": _simple(a.get("type"))})
            for call in m.get("calls") or []:
                cls, _, meth = call.partition("#")
                if RE_SCHEDULER.search(_simple(cls)) and RE_SCHEDULE_METHOD.search(meth or ""):
                    units.append({"unit": f"{fq}#{m.get('name')}", "family": "executor",
                                  "evidence": "call", "detail": f"{_simple(cls)}#{meth}"})
    # 去重（一个方法可能同时被注解与继承命中）
    seen, out = set(), []
    for u in units:
        key = (u["unit"], u["family"])
        if key in seen:
            continue
        seen.add(key)
        out.append(u)
    return {"units": out, "by_family": dict(Counter(u["family"] for u in out).most_common())}


def main() -> int:
    ap = argparse.ArgumentParser(description="自运行任务识别")
    ap.add_argument("--spoon", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    model = json.loads(Path(args.spoon).read_text(encoding="utf-8"))
    rep = scan(model)
    out = {
        "schema": "triggers/1",
        "units": rep["units"],
        "by_family": rep["by_family"],
        "limitations": [
            "只认注解/接口/基类/调度调用四类证据；运行时动态注册（如自研调度器）会漏",
            "cron 表达式与执行频率不从注解取值里解析",
            "Spring Batch 的 Job/Step 只认作用域注解，不追 Job 定义",
        ],
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"自运行任务 {len(rep['units'])} 个 | {rep['by_family']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
