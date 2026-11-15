# 删除执行方案（已量依赖，待执行）

> 依据 `PRODUCT_PLAN.md` v2 与 `REVIEW_FINDINGS.md`。
> 回滚点：`pre-deletion-v2`（commit `aa7aa2b`）、`pre-product-plan`。
> **本文档记录已核实的依赖事实，删除必须按此顺序，不得盲删。**

---

## 一、已量清的依赖事实

### 涌现装置文件与行数
| 文件 | 行数 |
|---|---|
| `pilot/engine/frame_check.py` | 1412 |
| `pilot/engine/emergence.py` | 628 |
| `pilot/engine/emergence_candidates.py` | 729 |
| `pilot/engine/emergence_gate.py` | 708 |
| `pilot/engine/emergence_materialize.py` | 240 |
| `pilot/engine/cell_graph.py` | 117 |
| **合计** | **3834** |

（审核 C 报 5584 行，含相关测试与夹具；引擎本体 3834 行。）

### 谁依赖它们（grep 实测）
**import 依赖**：仅 13 个文件，全部是
- 测试：`test_higher_order` / `test_section_value_polarity` / `test_satisfaction_channel` /
  `test_satisfaction_premises` / `test_relation_net_getter_reads` / `test_frame_check` /
  `test_frame_check_domain` / `test_relation_net_writes` / `test_emergence_materialize` /
  `test_emergence_unknown_status` / `test_cell_graph`
- 引擎内部互引：`emergence_materialize.py`、`emergence_gate.py`

**子进程依赖（关键）**：
- **`audit_entry.py:344` → `run_engine("frame_check.py", ...)`**，供 `pillar_emergence`（:326）
- `audit_entry.py:837-838` 把 emergence 列入四支柱

**⇒ 删 `frame_check.py` 必须同时改 `audit_entry.py`，否则产品入口断。**

---

## 二、删除顺序（必须按此，每步跑全量）

### 步骤 1：先改产品入口，去掉涌现支柱
- `audit_entry.py`：移除 `pillar_emergence` 与 `pillars["emergence"]`
- 四支柱 → **三支柱**（oracle / capability / architecture）
- 相关测试 `test_audit_entry.py` 中断言四支柱的地方同步改
- **验收**：`audit_entry --repo jiuyan --out <tmp>` 仍 rc=2，三支柱真评估，无 KeyError

### 步骤 2：删涌现引擎与测试
- 删 6 个引擎文件（3834 行）
- 删 11 个相关测试文件
- **保留**：朴素「共写冲突候选」若需保留，另写 ≤100 行的独立小工具，**不继承同调装置**
- **验收**：全量绿，`grep -r frame_check pilot/` 零命中

### 步骤 3：删出处可移植化装置
- `oracle_harvest.py` 中 `resolve_inputs` / `_provenance_root` / `--ast` 相关（W24 那几轮）
- 对应测试与 `pilot/baselines/w22_satisfaction_snapshot.json`
- **保留**：`inputs` 记绝对路径即可（内部工具够用，跨机器分发不是当前目标）
- **验收**：全量绿，采集仍产出 341 条

### 步骤 4：修自身缺陷（审核查出，不删但要修）
- `cell_mission.py:96`：parts 非空即判 derived → **注解回声被当理解**（93 条）。
  改为：**只有写/读/业务常量证据才算 derived，纯注解归 `annotation_only` 档**
- `capability_chain.py:30`：使命为空**静默退化成裸方法名** → 改为显式标 `unknown`
- `duplicates()`：5 组中 4 组是平凡 lambda（误报 80%）→ **排除无写/读/常量证据的组**
- **判据通道补「不许从答案取值」守卫**：`业务校验对照.md` 是人写好的答案表，
  13 个 oracle id 直接来自它。`emergence_materialize` 有该守卫，判据通道没有
- **验收**：每项配双向变异，指名红名

### 步骤 5：撤回 D6 的 confirmed
- `CLAUDE.md:254-272` 记录的 D6：先有结论 → 建实现让结论成立 → 升 confirmed
- **撤回该 confirmed，降为 unconfirmed，并记录「造证据凑结论」这一违规**
- 注意：`CLAUDE.md` 属另一会话，**需协调，不可擅自改**

---

## 三、删除后保留什么

| 保留 | 理由 |
|---|---|
| 探针层 7 个 probe（1693 行） | **产出全部 63 条真根因** |
| 台账 + 四态诚实 | 唯一真买点的骨架 |
| 证据回链纪律 | 可回原文，是信任基础 |
| `oracle_harvest` 采集（341 条） | 判据来源，但需补答案册守卫 |
| `capability_map` / `arch_rules` | 有真实产出（218 implemented_by 边、8 条架构规则） |
| LESSONS.md | **方法论资产，可迁移** |

## 四、删除后唯一优先的事

**不是再建引擎，是去拿那份证据：**

找一个**不是我们自己的、有公开事故/缺陷清单的 Java 生产仓库**，
用保留的探针层 + 台账跑一遍，同时跑 **阿里 ocr + SonarQube** 作对照，报：

> **历史 P1/P2 我们提前抓到几条、误报几条、对照组合抓到几条。**

**数字难看也报。若显著劣于对照 → 停掉产品化，定位为内部工具 + 方法论资产。**

---

## 五、为什么现在不执行

剩 1 轮，**步骤 1 是有依赖的重构（改产品入口 + 同步测试），无法在本轮内验证完成**。
按纪律「不启动无法在剩余轮次内完成的工作」，先固化方案与依赖事实，安全停靠。

**恢复后从步骤 1 开始，每步跑全量、每步可回滚。**