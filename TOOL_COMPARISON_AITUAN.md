# 三方工具对比实验：Graphify / Understand-Anything vs 我们（aituan）

> 目的：先看别人的东西有没有值得继承的，再决定要不要接。
> 实验对象：`/tmp/stacks/aituan/services`（341 个 Java 文件）
> 结论先说：**调用图不能继承（实测有假边）；可借的是产品层思路，不是判定层数据。**

## 一、Graphify：跑出来的数字

- 确定性 AST 抽取（无 LLM）：**3059 节点 / 8125 边**
  - 边类型：calls 5272、method 2439、contains 344、implements 38、imports 28、extends 4
- 与我们的关系网（3263 节点 / 4467 边）合并：
  - 重合 **1590** 条
  - Graphify 独有 **2588** 条（CALLS 2547、IMPLEMENTS 37、EXTENDS 4）
  - 其中 **EXTRACTED 382 条 / INFERRED 2165 条**
  - 反向冲突 3 条（按字节码为准丢弃）

## 二、关键反证：它的 CALLS 不能信（即使标了 EXTRACTED）

抽样核对 `identity-asset-service` 的 `AdminRepository#countUsers`：

- Graphify 边：`identity.AdminRepository#countUsers → admin.AdminRepository#count`（标 EXTRACTED）
- 源码实际：`countUsers` 里只有 `jdbcTemplate.queryForObject(...)` 和一个**局部变量** `Long count`，
  根本没有调用另一个类的 `count()`。
- 同类问题在 INFERRED 里更多（如 `GatewayRequestIdFilter#filter → MerchantCatalogService#empty`）。

**结论：Graphify 的调用解析会按方法名/变量名误连；不能并入判定层，只能当线索。**

## 三、Understand-Anything：确定性部分的价值

- 域上下文抽取（无 LLM）：341 文件、200 入口点、40 个文件签名、metadata；
- 入口点把 Spring `@RequestMapping` 标成 “Flask/FastAPI/NestJS”，**框架识别错误**；
- 真正的价值在它的**多 Agent 产品层**：每文件语义摘要、neighborMap、graph-reviewer、增量、dashboard；
- 这些我们已有等价物：功能地图、证据包上下文、独立验证 Agent、报告；缺的是 dashboard/增量（非判定层）。

## 四、借 / 不借

| 候选 | 决定 | 原因 |
|---|---|---|
| Graphify CALLS / INFERRED 边 | **不借** | 实测假边；并入会污染可达性与死代码判断 |
| Graphify 的 `EXTENDS/IMPLEMENTS` 边 | **可借思路** | 但应从我方 Spoon 类型模型确定性生成，不搬它的解析结果 |
| Graphify 的 `query/path/explain` | 可选借 | 对“新人探索”有用，不影响审计判定 |
| Graphify 的增量/watch/HTML/wiki/community | 暂不借 | 产品化功能，当前自用阶段不解决正确性 |
| UA 的入口点检测 | **不借** | Spring 框架都标错，覆盖面也不如我们的绑定层 |
| UA 的 per-file 摘要/neighborMap | 已有等价物 | 功能地图 + 证据包；再引入只会增加成本 |
| UA 的独立 reviewer | **已借** | 我们的 `independent-verifier` 已在用 |
| OCR 的 PRD 背景输入 | **已借** | `--docs` / PRD 对账流程已在用 |

## 五、我们比它们强在哪（这次实验再次确认）

- **判定层**：HTTP 绑定、读写汇、触发器、金额/库存/状态不变量——它们都没有。
- **可复现**：每条结论回指文档行/代码行/接口返回；Graphify 的边只有置信标签，没有判定。
- **运行时**：Graphify 与 UA 都停在静态理解；我们已用真实接口抓到越权、重复核销、退款绕过。

## 六、如果只做一件事

**已实现**：用 Spoon 类型模型补类型层级，关系网新增
`TYPE / EXTENDS / IMPLEMENTS / DECLARES` 边，并支持“调用落在子类、方法声明在父类/接口”时
沿项目内层级解析（`via=inherited`）。aituan 实测：796 个 TYPE 节点、37 条 IMPLEMENTS、2498 条 DECLARES；
继承调用解析在 aituan 上无命中（无此形态），由合成测试覆盖。其它 Graphify 能力不动。
