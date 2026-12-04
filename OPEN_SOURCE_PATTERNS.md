# 开源做法对照：Understand-Anything / Graphify / open-code-review / superpowers

> 目的：不重复造轮子；把别人验证过的工程手法借过来，差异点守住。

## 1. Understand-Anything（本地装的是 2.9.8）

**它怎么串流程**（从插件源码看到的）：

- 9 个 skill：`understand`、`understand-domain`、`understand-diff`、`understand-explain`、`understand-onboard`、`understand-chat`、`understand-knowledge`、`understand-dashboard`、`understand-figma`；
- 12 个 agent 提示词：project-scanner、file-analyzer、domain-analyzer、architecture-analyzer、graph-reviewer、tour-builder 等；
- **7 个阶段**：SCAN → BATCH → ANALYZE → ASSEMBLE REVIEW → ARCHITECTURE → TOUR → REVIEW → SAVE；
- 每个文件**两段式**：先跑 tree-sitter 结构抽取脚本（确定性），再让 LLM 在结构结果上写摘要/标签/语义边；
- 跨批上下文用 `neighborMap`（其他批次里的导入/被导入符号）提升跨文件边置信度；
- 合并脚本会丢弃悬空边；`--review` 时跑独立 graph-reviewer；
- 产出 `knowledge-graph.json`，有 dashboard、增量更新（git hooks）、按语言生成文案。

**值得抄的**：阶段闸门、批处理、邻居上下文、独立 reviewer、结构化 JSON + 确定性抽取打底。
**不抄的**：它不做“判定”，只做理解；没有 PRD 对账、没有运行时验证。

## 2. Graphify

- tree-sitter 建代码图，边分 `EXTRACTED` / `INFERRED` 两种来源，不做向量库。
- **值得抄的**：边的来源标注。我们的每条结论也必须能标“文档 / 代码 / 运行时”。

## 3. open-code-review（ocr）

- 确定性流水线 + LLM agent 审查；支持 `delegate` 离线模式；`--background-file` 可以喂 PRD。
- **值得抄的**：把背景资料（PRD）作为审查输入，而不是让模型自由发挥。

## 4. superpowers

- 不是分析工具，是一套 agent 方法论/skill 包装方式。
- **值得抄的**：把流程写成 skill，让每次执行走同一套步骤，而不是靠人记。

## 我们的差异（为什么不是重复造轮子）

| 维度 | Understand-Anything | 我们 |
|---|---|---|
| 目标 | 看懂代码 | **验证“文档承诺 vs 系统行为”** |
| 输出 | 知识图谱/讲解 | 功能地图 + 主流程证据 + 规则对账 |
| 判定 | 无 | **三态 pass/fail/unknown，确定性** |
| AI 角色 | 语义分析主体 | **只出候选，引用必须可校验** |
| 运行时 | 无 | 真实接口探针 + 不变量 |
| 无 PRD | 支持 | 支持：代码反推功能地图 + 不变量 |

## 结论

- 工程骨架（阶段/批处理/邻居上下文/复核 agent）直接借 Understand-Anything 的思路；
- 差异化守住：**引用可校验、判定确定性、运行时证据、PRD 对账**。
- 不引入向量库：我们的检索靠结构化产物（接口/表/枚举/文档行），可复现优先。
