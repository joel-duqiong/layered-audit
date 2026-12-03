# 可复用资产清单与流程整合

> 结论先说：**工程骨架 100% 复用；业务部分是“配置”，不是重写；具体缺陷不可搬，但根因模式可搬。**
> 复用证据：技术栈检测 47/47；文档+代码 5 个项目；运行时 4 个项目（aituan/litemall/ZFile/question-bank）；并发 1 个项目。

## 一、三级复用

### L1 完全复用（换项目零改动）

| 资产 | 作用 | 复用什么 |
|---|---|---|
| `tools/spoon-export` + `pilot/engine/audit_entry.py` | 采集：声明/数据/外部/触发/关系网 | 任意 Java/Maven 仓库 |
| `tools/feature_map.py` | 代码反推功能地图（接口/表/枚举） | 任意被审计项目 |
| `tools/enforcement_report.py` | 规则落实对账（DDL/枚举/switch/字面量） | 有文档规则的任意项目 |
| `tools/prd_structurer.py` | 散文→结构化规则模板 | 任意 Markdown 文档 |
| `tools/llm_extract.py` | 模型抽取适配器（证据包/引用校验/离线校验） | 任意文档，接任意 OpenAI 兼容模型 |
| `tools/prose_candidates.py` | 候选规则确定性校验（引用/DDL/代码/grep） | 任意候选 JSON |
| `tools/flow_runner.py` | 声明式流程执行器（登录/变量/断言/提取） | 任意 HTTP 服务，spec 另写 |
| `tools/stack_runs.py` | 多项目回归矩阵（0 函数/文档判据闸门） | 任意项目列表 |
| `pilot/tests/*`、`conformance.py` | 回归门禁 | 本工具自身，长期复用 |
| `.qoder/skills/project-audit` | 流程固化（7 阶段、AI 介入点） | 任意项目 |
| **不变量目录** | 库存≥0、支付幂等、券核销≤1、金额守恒、状态合法 | 任意交易类系统 |
| **报告模板** | 一页纸 / 自用说明 / 覆盖地图 / 交付清单 | 任意项目 |
| **防呆清单** | 空跑、跨表扩散、switch 串场、泛词、类型误报、引用编造 | 任意项目 |

### L2 模板复用（每项目 1–2 小时适配）

| 资产 | 每项目要改什么 |
|---|---|
| 流程 spec（如 `aituan_flow_spec.json`） | 账号、端点、业务类型、地址/商品 ID |
| 模型候选（如 `prose_candidates_aituan_v2.json`） | 文档行号、关键词、检查类型 |
| 专用探针（如 `aituan_main_flow.py`） | 认证方式、金额/库存字段、状态枚举 |
| 并发脚本（`/tmp/race_verify.py`） | 低库存商品、券码接口、幂等键位置（**尚未抽象成通用工具**） |
| 启停环境 | jar/命令、DB 档（H2/MySQL）、种子账号 |

### L3 不可复用（只对项目成立）

| 内容 | 为什么不可搬 |
|---|---|
| 具体缺陷（如“商家可退已核销券”） | 绑定该项目的接口、代码行、金额 |
| 文档/DDL 漂移（如 `iam_sms_code`） | 只对该仓库成立 |
| 种子数据问题（地址缺坐标） | 只对该 demo |

**但**：缺陷的**根因模式**可复用为检查项——
check-then-act 核销、退款资格只查支付状态、发起方不同导致库存回补不一致、
一笔订单缺少唯一约束、文档声明表/字段与 DDL 漂移。

## 二、复用证据（不是自说自话）

| 层 | 证据 |
|---|---|
| 采集/功能地图 | `STACK_RUNS.md`：**47/47** 真实项目（Spring/Quarkus/Nutz/Solon/Micronaut/JFinal/Dubbo/gRPC/…） |
| 文档判据 | aituan、question-bank、activity-platform、newbee、litemall（5 个） |
| 运行时 | aituan（主流程/券/退款/并发四轮）、litemall（分页/排序正例 1 轮）、ZFile（安装/登录/存储/上传/分享/下载全通）、question-bank（PRD 可见性/每日一题 25 项） |
| 并发 | **仅 aituan**；脚本未抽象，复用性未验证（诚实缺口） |
| 跨域复用 | ZFile（网盘域）：spoon/audit_entry/feature_map 零改动；运行时 spec 适配约 15 分钟 |

## 三、换一个新项目怎么跑（runbook，约 1–2 天）

| 步骤 | 动作 | 时间 |
|---|---|---|
| 0 | 拿仓库、docs、迁移、启动方式、测试账号 | 30 min |
| 1 | Spoon 导出 + `audit_entry` | 10 min |
| 2 | `feature_map.py` 出功能地图 | 5 min |
| 3 | A1：模型抽散文候选 + `prose_candidates` 校验 | 30–60 min |
| 4 | `enforcement_report` 出落实对账 | 30 min |
| 5 | 写 flow spec（主流程）→ `flow_runner` | 1 h |
| 6 | 不变量/并发（可选深挖） | 1–2 h |
| 7 | 一页纸 + 逐条报告 | 1–2 h |

## 四、复用边界（别吹）

- 只覆盖 **Java/Maven**（Spoon）；非 Java 需另做采集层。
- 文档必须能在仓库内拿到（或显式 `--docs`）；外部 wiki/PDF 未适配。
- 运行时需要可启动的服务与测试账号；生产数据不可用。
- 并发脚本尚未抽象；跨项目复用要先把 spec/harness 通用化。
- 「无 PRD」模式只能反推功能与不变量，不能反推业务意图；意图仍需人一句话确认。

## 五、整合后的流程

见 `AUDIT_WORKFLOW.md` 的 7 阶段；本清单是其“资产视图”——
**换项目时：L1 直接带走，L2 按模板改，L3 只带根因模式。**
