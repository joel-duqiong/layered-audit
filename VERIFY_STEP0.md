# 第 0 步验证结果：Graphify 与 open-code-review 能不能用

日期 2026-12-02。目标仓库：jiuyan/backend 的**副本**（`/tmp/g0/jiuyan-backend`，63 个 Java 文件，未改动原仓库）。

---

## 一、Graphify（Apache-2.0，graphifyy 0.4.31）

### 能做什么（实测）

```
graphify update .   →  0.32 秒
364 节点 / 583 边 / 47 社区
树: 63 文件节点 + 254 方法节点 + 类节点
```

| 能力 | 结果 |
|---|---|
| Java 解析器 | ✅ `tree_sitter_java` 0.23.5 |
| 方法覆盖 | ✅ 源码 218 个声明方法，它建了 **254 个方法节点** |
| 边带来源标注 | ✅ `confidence: EXTRACTED 371 / INFERRED 212` |
| 可回溯 | ✅ 每条边带 `source_file` + `source_location`（L248） |
| 继承 / 实现 | ✅ `extends` 8 / `implements` 2，均 EXTRACTED |
| 类内调用 | ✅ EXTRACTED，方向正确（`create → apply → resolveFinalPrice`） |
| Spring Data 派生查询 | ✅ 能连（`findByIdAndIsDeletedFalse`、`existsByOrderNo`、`existsNonDeletedPackageReferenceByProductId`） |
| 实体 getter/setter 使用 | ✅ 能与调用方连边 |

### 两个必须处理的缺陷

**缺陷 1：INFERRED 调用边的 `source`/`target` 系统性反向**

```
EXTRACTED calls: 59 正常 / 3 反向      (95% 一致)
INFERRED  calls: 13 正常 / 199 反向    (94% 反向)
```

证据（`OrderService.java:248` 调 `existsByOrderNo`）：

```json
{"relation":"calls","confidence":"INFERRED","source_location":"L248",
 "_src":"orderservice_orderservice_generateorderno",   ← 调用方（正确）
 "_tgt":"orderrepository_orderrepository_existsbyorderno", ← 被调方（正确）
 "source":"orderrepository_orderrepository_existsbyorderno", ← 反了
 "target":"orderservice_orderservice_generateorderno"}      ← 反了
```

**处理**：一律读 `_src`/`_tgt`，或写 10 行归一化。**不能直接用 `source/target` 做影响面分析。**

**缺陷 2：继承自 `JpaRepository` 的写库边仍然为零**

全文搜 `save` 边 → **0 条**。与 GitNexus 同一个缺口。
所以「谁改了哪张表」这类审计，Graphify 给不了。

**缺陷 3（次要）：跨类调用是名字匹配**（`confidence_score 0.8`），会连错，必须当成「待验证线索」而非事实。

---

## 二、open-code-review（Apache-2.0）

| 能力 | 结果 |
|---|---|
| Java 规则 | ✅ 系统内置规则匹配 `**/*.java` |
| 规则内容 | ✅ 拼写 / 死代码 / 逻辑错误 / N+1 与循环内查库 / 线程安全 等 |
| 离线可用 | ✅ `delegate rule <file>` **完全离线，不调模型，不外传代码** |
| 可接需求文档 | ✅ `delegate rule --background-file ./docs/requirements.md <files>` |
| 出正式意见 | ⚠️ 需要模型（自带 provider，或 delegate 给宿主 Agent 判） |

**关键用法：`delegate` 模式可以把它当「确定性前端」** —— 它负责选文件、配规则、出规格，判定交给我们。
**不需要把源码发给第三方。**

---

## 三、决定性对比：我们的 relation_net 有它们都没有的东西

`pilot/relation_net.json` 实测：198 条边 = CALLS 110 / DERIVES 25 / EXPOSES 24 / READS 24 / WRITES 15。

**完整的写库链，FQCN 无歧义：**

```
15 条 CALLS: Service → Repository#save
  例: com.jiuyan.banquet.service.OrderService#create
      → com.jiuyan.banquet.repository.OrderRepository#save

15 条 WRITES: Repository#save → table
  例: com.jiuyan.banquet.repository.OrderRepository#save → table:orders
```

**Graphify：0 条。GitNexus：0 条（22/39 条 repository 边缺失）。**

---

## 四、结论

> **Graphify 能当前面的结构层，但替不了我们的写库链。两层互补，不是替代。**

| 层 | 谁提供 | 提供什么 |
|---|---|---|
| 结构 A | **Graphify** | 文件/类/方法清单、类内调用、继承、实体使用、社区划分、来源双标 |
| 结构 B | **我们（已有）** | **完整写库链** Service→Repository#save→table（Graphify/GitNexus 都没有） |
| 规则 | **ocr（delegate 离线）** | Java 规则集、文件选择、定位/反思、可接需求文档 |
| 语义 | 我们（要修） | 每个函数是干啥的，带 file:line |
| 判定 | 我们（已有） | 三态/四态、实测探针、台账 |

## 五、由此产生的三项具体工作（下一步）

1. **写 Graphify 适配器**（约半天）
   - 只读 `_src`/`_tgt`，忽略 `source`/`target`
   - 用边的 `source_file` 把 `class_method` 映射到 FQCN#method
   - 把 INFERRED 边一律标成「线索」，不进判定

2. **合并两张图**（约 1 天）
   - 按 (caller FQCN#method, callee FQCN#method) 去重
   - 冲突时以 relation_net 为准（字节码比名字匹配可靠）
   - 产出带来源标注的统一图

3. **接 ocr delegate**（约半天）
   - `ocr delegate rule --background-file <PRD> <files>` 拿规格
   - 判定仍走我们的三态层，不外传源码

## 六、附带确认

- 全部操作在 `/tmp/g0` 副本上完成，**原仓库未改动**
- 未配置任何模型 provider，**未把源码发给任何第三方**
