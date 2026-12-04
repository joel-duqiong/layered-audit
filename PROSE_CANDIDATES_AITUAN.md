# 散文规则候选：模型提取 + 确定性校验

- 候选 14 条；校验通过引用 14 条
- `diff` 表示文档与实现存在差异（需人工确认哪边权威），`pass` 表示一致。

| 候选 | 引用 | 校验 | 结果 |
|---|---|---|---|
| core-logical-delete | docs/stage1/数据库表设计.md:54 | diff | 17/60 张表没有 `is_deleted` |
| created-updated-datetime | docs/stage1/数据库表设计.md:23 | pass | 0 处类型不是 datetime |
| money-decimal-10-2 | docs/stage1/数据库表设计.md:24 | pass | 0 处金额列不是 decimal(10,2) |
| pk-id | docs/stage1/数据库表设计.md:29 | pass | 0/60 张表没有 `id` |
| is-deleted-tinyint1 | docs/stage1/数据库表设计.md:50 | pass | 0 处类型不是 tinyint(1) |
| table-name-lowercase | docs/stage1/数据库表设计.md:28 | pass | 0/60 张表名不符合 ^[a-z][a-z0-9_]*$ |
| boolean-is-tinyint | docs/stage1/数据库表设计.md:37 | pass | 0 个匹配列类型不是 tinyint(1) |
| order-no-exists | docs/stage1/数据库表设计.md:30 | pass | 存在 |
| api-app-role | docs/stage1/API 分组设计.md:120 | pass | 命中 4 处（需 ≥1） |
| api-merchant-role | docs/stage1/API 分组设计.md:121 | pass | 命中 4 处（需 ≥1） |
| api-admin-role | docs/stage1/API 分组设计.md:122 | pass | 命中 5 处（需 ≥1） |
| api-open-anonymous | docs/stage1/API 分组设计.md:123 | pass | 命中 3 处（需 ≥1） |
| api-common-per-interface | docs/stage1/API 分组设计.md:124 | diff | 发现 3 处文档不允许的写法 |
| core-action-idempotency | docs/stage1/API 分组设计.md:18 | needs_review | 命中 135 处（需 ≥1） |

## 差异明细

### core-logical-delete（docs/stage1/数据库表设计.md:54）
- 缺列：iam_verification_code、iam_role、iam_permission、iam_account_role、iam_role_permission、catalog_item_tag、catalog_item_tag_rel、ops_banner_config、member_recommend_config、order_state_log、sys_config、sys_dict、sys_request_log、sys_audit_log、merchant_audit_log
- 原文：1. 用户、商家、商品、订单、评价、审核等核心表默认采用逻辑删除。

### api-common-per-interface（docs/stage1/API 分组设计.md:124）
- 命中（文档不允许的写法）：/tmp/stacks/aituan/services/trade-fulfillment-service/src/main/java/com/aituan/tradefulfillment/config/SecurityConfig.java:52、/tmp/stacks/aituan/services/engagement-platform-service/src/main/java/com/aituan/engagementplatform/config/SecurityConfig.java:42、/tmp/stacks/aituan/services/backend/src/main/java/com/aituan/common/config/SecurityConfig.java:50
- 原文：- `/api/common/**`：按接口具体权限判定

## 需要人裁的歧义

- `core-action-idempotency`：只证明下单有幂等键；支付回调/接单/审核需逐接口确认
