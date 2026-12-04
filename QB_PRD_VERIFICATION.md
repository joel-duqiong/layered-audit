# question-bank-backend：PRD × 运行时验证

> 项目：`midreamsheep/question-bank-backend`（真实 PRD 389 行 + Java 21 + MySQL/Redis）
> 验证者：独立干净上下文 Agent；主会话**逐条复核**了 PRD 原文、代码与证据
> 结果：**21 PASS / 4 FAIL / 0 UNKNOWN**
> 证据：`/tmp/agent-qb-verification.json`

## 一、我亲自核对过的内容（不是只看 Agent 总结）

| 结论 | 我核对的对象 |
|---|---|
| 每日一题仅管理员可推送（PRD L88） | `docs/产品需求文档（PRD）.md` L84–92 表格 |
| 历史可按日期回看（L294）、同日只允许一条（L295） | PRD L288–306 |
| 私有题仅作者与管理员可访问（L303） | PRD 6.6 可见性策略 |
| 权限漏洞根因 | `DailyProblemController.java:113` 用 `requireCurrentUserId()`；撤回接口 `:132/:145` 用 `requireAdminUserId()` |
| 管理员读私有题 403 根因 | `ProblemDomainService.java:107-119` 只放行作者，未对 admin 特判 |
| 同日多条根因 | `schema.sql:209` 唯一键是 `(day, problem_id)`，只约束同日同题 |
| 历史整日 404 根因 | `DailyProblemDomainService.getByDay:47-55` + `buildView:142-147`：任一条非 PUBLIC+PUBLISHED 就整日抛 404 |
| 未授权写入确实落库 | 证据 JSON 的 `db_evidence`：`operator_id=90001`（普通用户 demo） |

## 二、4 个 FAIL（均为 PRD 明确写了但实现不符）

1. **普通用户可发布每日一题（越权，高危）**
   - PRD L88：推送每日一题仅管理员 ✅，登录用户 ❌
   - 实测：`demo` 调 `POST /api/v1/admin/daily-problems` → HTTP 200，落库 `operator_id=90001`
   - 根因：Controller 用 `requireCurrentUserId()`，只校验登录，不校验 ADMIN。

2. **同一天可存在多条已发布每日一题**
   - PRD L295：「同一天不允许出现两条已发布内容」
   - 实测：`/daily-problem/today` 返回 **3 条**（含越权写入那条）
   - 根因：唯一键 `(day, problem_id)`，允许同日不同题；发布逻辑没有“同日已存在则替换”的约束。

3. **管理员无法访问 PRIVATE 题目**
   - PRD L303：「私有：仅作者与管理员可访问」
   - 实测：admin 读 demo 的私有题 → **403**
   - 根因：`ProblemDomainService.getDetail` 只认作者，没有管理员旁路。

4. **历史每日一题整日 404**
   - PRD L294：历史每日一题可按日期回看
   - 实测：种子日 `2026-01-28` → 404；原因是一条记录引用了 PRIVATE+DRAFT 题目 20002，
     `buildView` 对任一条抛错，导致同日合法条目也看不到。

## 三、21 个 PASS（PRD 行为符合）

- 账号状态：`disabled_user` 登录被拒；`demo`/`admin` 正常。
- 可见性（普通用户视角）：PRIVATE 列表/搜索不可见且按 id 访问被拒；UNLISTED 列表不可见、share_key 可读；PUBLIC 可见。
- 主流程：注册 → 登录 → 创建题目 → 发布 → 列表/搜索 → 详情。
- 游客可浏览公开内容与每日一题。
- 未发现“自动推送每日一题”的定时任务（符合 PRD 非目标）。

## 四、复用评估

- 静态采集/功能地图/接口清单：零改动（此前已跑）。
- 运行时：需要 MySQL + Redis + 种子数据，约 10 分钟环境搭建；PRD 条款作为 oracle 直接可测。
- **PRD 项目最适合本流程**：每条失败都能回指 PRD 行号 + 代码行号 + 接口返回。

## 五、清理

仓库未改、未提交；MySQL/Redis 容器已删除；临时脚本与进程已清理。
