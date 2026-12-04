> **⚠️ 本文档已撤回,判定无效。见 [PHASE0_RETRACTION.md](PHASE0_RETRACTION.md)。**
> 撤回理由:①测试靶 jiuyan 零个 @Autowired,关键声称从未被测到 ②GitNexus 是 PolyForm-Noncommercial,禁止商用。

# 阶段 0 验证结论：GitNexus 可行性（实测，非推理）

**日期**: 2026-11-15 · **被测**: jiuyan · **工具**: GitNexus 1.6.12 · Node v22.23.0

## 判定：**通过（有条件）**

C1.2 的门槛问题已答:**GitNexus 能解析 Spring `@Autowired` 注入的依赖调用。**

---

## 实测证据

### 索引
```
gitnexus analyze   →  12.3 秒
1,433 节点 | 3,561 边 | 47 簇 | 120 流
```

**它主动报诚实截断警告**（与我们三态纪律同源）:
> 「108 个入口未追踪、50 个流被 maxProcesses 丢弃、574 个 callee 被 maxBranching 跳过 ——
> **流不存在不代表代码路径不存在**」
> 「跨语言字段查询返回空 **不代表 unused**，代表定义锚在另一种语言」

### 关键问题：`@Autowired` 注入的调用认不认？
`OrderService.apply` 的 CALLS 边（20 条，全部 confidence 0.85）:

| 目标 | reason |
|---|---|
| `findByIdAndIsDeletedFalse` | **import-resolved** ← **这是 `@Autowired packageRepository` 的方法，解析成功** |
| `setCustomerName` … `setRemark`（16 个实体 setter） | import-resolved |
| `resolveFinalPrice` / `buildPackageSnapshot` / `buildAddedItemsSnapshot` | **local-call** |

**它正确区分跨类调用与同类调用，并给出 confidence 与 resolution reason。**

### 节点内容
`Method` 节点存:
- `id`: `Method:<filePath>:OrderService.apply#17`
- `filePath` / `startLine` 118 / `endLine` 146
- **`content`: 完整方法体源码**（含中文业务常量「金额不能小于 0」）
- `parameterCount` 17 / `returnType` void

### 图 schema（实测，非文档）
- **所有边在一张 `CodeRelation` 表**，属性 `type` / `confidence` / `reason` / `step` / `staticGated`
- 节点类型含 `Method` `Class` `Route` `Protocol` `Destination` `BasicBlock` `Process` `Annotation` `Community`
- **不支持 `type(r)` 函数、不支持 `CALLS` 作为表名** —— 必须写 `[r:CodeRelation]` + `r.type='CALLS'`

---

## 条件与缺口（必须补，不能假装它有）

| 缺口 | 实测证据 | 谁补 |
|---|---|---|
| **注解不结构化** | `MATCH (n:Annotation) RETURN n` → **空** | **我们**（javap / tree-sitter 已能抽 `@Transactional`/`@Valid`/`@NotNull`） |
| **参数名不是属性** | 只有 `parameterCount`，名字在 `content` 里 | **我们**（tree-sitter 已抽出 237 方法参数名） |
| **无 PRD 概念** | schema 里没有需求/条款节点 | **我们**（`oracle_harvest` 341 条） |
| **无四态判定** | 只有 confidence，没有 implemented/violated/unverified/not_applicable | **我们** |
| **符号名不带类限定** | `OrderService.apply` 查不到，要用 `name='apply'` + `filePath CONTAINS` | 身份对齐层必须处理（**C1 阶段1 的关键风险**） |

---

## 分工定案

| 层 | 归属 |
|---|---|
| 符号解析、调用图、爆炸半径、路由、置信度 | **GitNexus** |
| 注解、参数名、业务常量、细胞使命 | **我们**（已有能力） |
| PRD 判据、业务意图层、四态判定、顺序异常 | **我们**（这是差异点） |

**不再自建图库。** GitNexus 用嵌入式 LadybugDB，我们的判断层产物用 JSON。
（已删除冗余的 Neo4j 容器 `audit-codegraph`。）

---

## 对 CAPABILITIES.md 的影响

- **C1.2 判定：可行**，但需补注解与参数名（我们已有）
- **C1.6 持久化：改为「GitNexus 图 + 我们的 JSON 判断层」**，不自建图库
- **阶段1 身份对齐的风险已具体化**：GitNexus 符号是 `name` + `filePath`，
  我们是 `FQCN#method`，DDL 是表名，JPA 是实体名 —— **四套命名，必须建映射表并加守卫**

## 下一步

阶段 1：身份对齐 + 细胞理解入库。**先建四套命名的映射，零歧义才往下走。**