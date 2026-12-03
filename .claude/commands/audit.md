---
description: 对真实项目跑「功能地图 → 主流程 → 规则对账 → 运行时证据」审计
argument-hint: "[repo-path] [--docs path] [--migrations path]"
---
使用 `project-audit` skill，对目标项目做完整审计。目标参数：$ARGUMENTS

硬性要求：
1. 不修改被测仓库；所有产物写到 /tmp/audit-<name>。
2. 先做 P0 采集（Spoon + audit_entry），再做 P1 功能地图；
   有文档再做 P2/P3；能起服务再做 P4 运行时；最后出报告。
3. AI 只出候选（规则/流程/不变量），判定由脚本做；每条结论必须能回指
   文档行号 / 代码文件行号 / 接口返回。
4. 报告必须写明覆盖范围与「没审什么」。
5. 遇到不确定的标 unknown，不要猜。

先给我：实际用到的文档与迁移、功能地图摘要、最确定的 5 条发现。
