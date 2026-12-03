---
name: project-audit
description: 对一个真实项目做「功能地图 → 主流程 → 规则对账 → 运行时证据」的工程化审计。有 PRD 做对账；没有 PRD 就靠代码反推功能地图与不变量。适用于“这系统是干啥的、主流程能不能用、文档承诺有没有实现、哪里做错了”。不是安全/性能审计。
---

> 本文件与 `.qoder/skills/project-audit/SKILL.md` 同源；修改需同步。

# 项目审计（project-audit）

## 什么时候用

- 接手一个陌生项目，要知道“它有哪些功能、主流程是什么”；
- 有 PRD/设计文档，要核对“写的规则系统到底做没做”；
- 没有 PRD，只有项目背景，要反推功能并验证主流程/异常；
- 要给非技术读者一页纸结论，且每条结论都要能复现。

## 铁律

1. 判定由脚本做（pass/fail/unknown）；模型只出候选，输出必须带引用。
2. 每条结论回指：文档行号 / 代码文件行号 / 接口返回，至少其一。
3. `no_evidence` 不判“没实现”；`unknown` 不当“成立”。
4. 运行时用完即清（容器/内存库/探针数据）。

## 步骤

### 1. 采集（确定性）

```bash
java -cp tools/spoon-export/target/classes:$(cat tools/spoon-export/cp.txt) \
  Export <repo> /tmp/spoon.json 21
python3 pilot/engine/audit_entry.py --repo <repo> --out <out> --spoon /tmp/spoon.json \
  --docs <doc.md...> --migrations <dir-or-sql...>
```

闸门：0 个 Java 函数 = 空跑，直接失败。

### 2. 功能地图（无 PRD 也能做）

```bash
python3 tools/feature_map.py --audit <out> --repo <repo> --out FEATURE_MAP.md
```

产出：接口（按控制器）/ 表（按域）/ 状态枚举 / 外部依赖 / 触发器。
AI 可选：只做“控制器→人话功能名”，名称必须对应真实控制器。

### 3. 判据 intake

```bash
python3 tools/prd_structurer.py --prd <doc.md> --out /tmp/prd_rules.md
# A1：模型抽取（dry-run 看提示词；有 API key 才真调）
python3 tools/llm_extract.py --repo <repo> --audit <out> --docs <doc.md> \
  --dry-run --out /tmp/prompt.txt
python3 tools/prose_candidates.py --repo <repo> --audit <out> \
  --candidates candidates.json --out PROSE_CANDIDATES.md
```

AI 提示词要点：只输出 JSON（rule / citation / assert / value / confidence / ambiguity），
禁止推断文档没写的内容；范围不明确写进 ambiguity。
校验：引用行存在且含关键词；字段/表存在；断言在封闭原语内。不过即作废。

### 4. 落实对账

```bash
python3 tools/enforcement_report.py --repo <repo> --audit <out> --out PRD_ENFORCEMENT.md
```

判定：db_enforced / enforced_enum(_extra) / enforced_switch / value_drift / doc_drift / no_evidence。
文档声明的表是权威，禁止按同名列扩散到别的表。

### 5. 运行时验证

A3：模型/人给出流程 spec，通用执行器执行：

```bash
python3 tools/flow_runner.py --spec <flow.json> --out /tmp/flow-evidence.json
```

需要金额/库存不变量时，再用专用探针（以 `tools/aituan_main_flow.py` 为模板）。

覆盖：主流程状态推进、金额勾稽、库存增减、退款；失败即记录证据。
AI 只负责提出“主流程步骤/不变量候选”，执行与判定由脚本做。

### 6. 报告

- 给非技术读者：一页纸（结论 + 发现 + 复现命令 + 不包含什么）；
- 给开发：逐条落实报告；
- 给工程：运行时证据 JSON。
报告里的每个数字必须能在产物里找到，禁止新增事实。

## 输出物

`FEATURE_MAP.md`、`PROSE_CANDIDATES.md`、`PRD_ENFORCEMENT.md`、主流程报告与探针、一页纸。

## 常见坑（必须防）

空跑、同名列跨表扩散、switch 窗口串场、泛词误配、`tinyint(1)` 类型误报、模型编造引用、探针数据残留。
