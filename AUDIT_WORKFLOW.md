# 项目审计工程流程（v1）

定位：**有 PRD 做对账，没 PRD 做推断**。目标不是“审所有代码”，而是稳定产出四样东西：
功能地图、主流程验证、规则对账、运行时证据。

## 四条铁律

1. **确定性打底，AI 只出候选**：判定（pass/fail/unknown）必须由脚本做；模型输出必须带引用并通过校验。
2. **每条结论可回指**：文档行号 / 代码文件行号 / 接口返回，三者至少其一。
3. **`no_evidence` ≠ 没实现**；`unknown` 不许变成“成立”。
4. **零残留**：容器、内存库、探针数据，用完即清。

## 七个阶段

| # | 阶段 | 输入 | 脚本 | AI 介入 | 产出 | 闸门 |
|---|---|---|---|---|---|---|
| P0 | 采集与发现 | 仓库、docs、迁移、OpenAPI | `tools/spoon-export`（Export）、`pilot/engine/audit_entry.py` | 无 | `upstream/*`（声明/数据/外部/触发/关系网） | 覆盖自检；0 函数 = FAIL |
| P1 | 结构地图 | P0 产物 | `tools/feature_map.py` | 可选：控制器→人话命名（只出候选） | 功能地图（接口/表/枚举） | 入口/表/枚举数量非零 |
| P2 | 判据 intake | DDL、注解、OpenAPI、散文文档 | `oracle_harvest`、`prd_structurer`、`prose_candidates` | **散文 → 规则候选**（必须带引用） | 可执行判据 + 未转录清单 | 引用行/字段校验；默认未确认 |
| P3 | 落实对账 | P2 判据 + 代码/DDL | `enforcement_report` | 无 | 落实/漂移/无证据逐条表 | 文档声明表为权威；不跨表扩散 |
| P4 | 运行时验证 | P3 靶子 + 服务 | `aituan_main_flow` 模式 → 项目探针 | **主流程/不变量假设**（只出候选） | 步骤证据 + 金额/库存/状态结论 | 每步状态合法；不变量成立 |
| P5 | 报告 | P1–P4 产物 | 手工/模板 | **事实→一页纸**（禁止新增事实） | 一页纸 / 自用说明 / 覆盖地图 / 交付清单 | 每条结论有证据；写明边界 |
| P6 | 回归 | 多项目语料 | `stack_runs`、`conformance`、`pytest` | 无 | 矩阵与门禁结果 | 47/47、4/4、测试全绿 |

### P0 采集（命令）

```bash
# 1) Spoon 模型
java -cp tools/spoon-export/target/classes:$(cat tools/spoon-export/cp.txt) \
  Export <repo> /tmp/spoon.json 21
# 2) 全管线（文档/迁移/实体按需显式给）
python3 pilot/engine/audit_entry.py --repo <repo> --out <out> --spoon /tmp/spoon.json \
  --docs <doc.md...> --migrations <dir-or-sql...>
```

### P1 结构地图

```bash
python3 tools/feature_map.py --audit <out> --repo <repo> --out FEATURE_MAP.md
```

### P2 判据 intake

```bash
# 自动：DDL 约束 / Bean Validation / OpenAPI（audit_entry 内部已跑）
# 散文：规则模板结构izer
python3 tools/prd_structurer.py --prd <doc.md> --out /tmp/prd_rules.md
# A1：模型抽取（先看提示词；有 key 才会真调）
python3 tools/llm_extract.py --repo <repo> --audit <out> --docs <doc.md> \
  --dry-run --out /tmp/prompt.txt
OPENAI_BASE_URL=... OPENAI_API_KEY=... OPENAI_MODEL=... \
  python3 tools/llm_extract.py --repo <repo> --audit <out> --docs <doc.md> \
  --out /tmp/candidates.json
# 候选 → 确定性校验（引用行/关键词/DDL 落点）
python3 tools/prose_candidates.py --repo <repo> --audit <out> \
  --candidates candidates.json --out PROSE_CANDIDATES.md
```

### P3 落实对账

```bash
python3 tools/enforcement_report.py --repo <repo> --audit <out> --out PRD_ENFORCEMENT.md
```

### P4 运行时验证

```bash
# A3：模型/人给出流程 spec（JSON），通用执行器跑
python3 tools/flow_runner.py --spec aituan_flow_spec.json \
  --out /tmp/flow-evidence.json
# 专用探针（带金额/库存不变量）仍可作为补充
python3 tools/aituan_main_flow.py --base http://127.0.0.1:PORT \
  --user <u> --merchant <m> --password <p> --store <id> --out /tmp/flow.json
```

spec 格式见 `tools/flow_runner.py` 头部：auth（登录+取 token）、steps（method/path/body/
expect/extract）、`{{var}}` 替换、每步独立 `{{uuid}}`。

## AI 介入点（只在这里用模型）

| ID | 阶段 | 上下文组装 | 模型输出 | 确定性校验 | 人只裁什么 |
|---|---|---|---|---|---|
| A1 | P2 散文→规则 | 文档片段 + 相关表列名 + 字段词典 | `[{rule, citation, assert, value, confidence, ambiguity}]` | 引用行存在且含关键词；字段/表存在；断言在封闭原语内 | 规则范围歧义（如“核心表”） |
| A2 | P1 功能命名 | 控制器名 + 代表路径 + 涉及表 | 功能名、一句话职责 | 名称必须对应存在的控制器/路径 | 命名是否贴业务 |
| A3 | P4 主流程 | 接口清单 + 状态枚举 + 角色前缀 | 有序步骤（端点、预期状态） | 端点存在；角色可达；步骤可执行 | 流程取舍（先测哪条） |
| A4 | P4 不变量 | 表结构 + 金额/库存/状态字段 | 可执行不变量（如 应付=商品+配送−优惠） | 字段存在；表达式可计算 | 业务口径（含不含税/券） |
| A5 | P5 报告 | P1–P4 的事实 JSON | 一页纸叙述 | 每个数字/结论都能在事实 JSON 找到 | 语气与受众 |

### 提示词骨架（A1 示例）

```
你是需求提取器，不是判定器。只输出 JSON 数组，每项：
{"rule": "...", "citation": "文件:行号", "assert": {"type": "...", "..."},
 "value": ..., "confidence": 0..1, "ambiguity": "..."}
规则来源必须是给出的文档片段；禁止推断未写的内容；引用行必须逐字包含规则关键词。
遇到范围不明确（如“核心表”），在 ambiguity 里写清，不要自行扩大范围。
上下文：<文档片段> + <相关表的列名清单> + <封闭原语列表>
```

校验器（`prose_candidates.py`）不通过 → 整条候选作废，不进入判定。
**没有外部模型 API 时，Agent 本身可以充当模型**：直接产出候选 JSON，再走同一套校验器（本会话即如此）。

## 防呆清单（都是踩过的坑）

- 空跑：0 个 Java 函数 = FAIL（struts-basic 实测）。
- 绑定扩散：文档声明的表是权威，禁止按同名列扩到别的表（158→16）。
- switch 串场：case 必须按花括号配对取，不能开窗口（会把下一个 switch 的 case 混进来）。
- 泛词误配：`status` 这类词必须让位于具体词（`fulfillment`）。
- 类型误报：`tinyint(1)` = `tinyint`；`package_fee_mode` 不是金额列。
- 模型编造：引用行校验不过直接 invalid。
- 残留：容器/内存库/探针数据，脚本负责清理并复查。

## 当前缺口

- 模型调用仍是“Agent 在场充当模型”；要产品化需接 LLM API + 结构化输出重试。
- 探针生成还是项目专用；下一版按 A3 输出自动生成 curl/python 探针。
- 异常层（并发、幂等、越权、超卖）尚未成体系。
- 召回率仍未知（没有同域基准）。
