# 散文规则候选：模型提取 + 确定性校验

- 候选 5 条；校验通过引用 5 条
- `diff` 表示文档与实现存在差异（需人工确认哪边权威），`pass` 表示一致。

| 候选 | 引用 | 校验 | 结果 |
|---|---|---|---|
| core-logical-delete | docs/stage1/数据库表设计.md:54 | diff | 17/60 张表没有 `is_deleted` |
| created-updated-datetime | docs/stage1/数据库表设计.md:23 | pass | 0 处类型不是 datetime |
| money-decimal-10-2 | docs/stage1/数据库表设计.md:24 | pass | 0 处金额列不是 decimal(10,2) |
| pk-id | docs/stage1/数据库表设计.md:29 | pass | 0/60 张表没有 `id` |
| is-deleted-tinyint1 | docs/stage1/数据库表设计.md:50 | pass | 0 处类型不是 tinyint(1) |

## 差异明细

### core-logical-delete（docs/stage1/数据库表设计.md:54）
- 缺列：iam_verification_code、iam_role、iam_permission、iam_account_role、iam_role_permission、catalog_item_tag、catalog_item_tag_rel、ops_banner_config、member_recommend_config、order_state_log、sys_config、sys_dict、sys_request_log、sys_audit_log、merchant_audit_log
- 原文：1. 用户、商家、商品、订单、评价、审核等核心表默认采用逻辑删除。

## 需要人裁的歧义

- `core-logical-delete`：「核心表」的范围是唯一需要产品确认的点；日志/关系表是否豁免不猜。
