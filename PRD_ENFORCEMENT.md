# PRD 规则落实报告（自动生成）

- 仓库：`/tmp/stacks/aituan/services`
- 文档规则（L0 / in 集合）：16 条
- 判定分布：{'enforced_enum': 1, 'enforced_enum_extra': 1, 'enforced_switch': 2, 'value_drift': 2, 'value_drift_switch': 2, 'literal_check': 2, 'db_enforced': 0, 'no_evidence': 1, 'doc_drift': 5}

> 证据口径：DDL ENUM/CHECK > 代码枚举值集合 > 无证据。
> `no_evidence` 只表示「没找到确定性证据」，**不判「没实现」**。

| # | 规则（表.字段 ∈ 取值域） | 文档出处 | 判定 | 证据 |
|---|---|---|---|---|
| 1 | `iam_account.account_type` ∈ {admin, merchant, user} | 数据库表设计.md:106 | **enforced_enum** | 枚举 `AccountType` @ /tmp/stacks/aituan/services/common-contract/src/main/java/com/aituan/common/enums/AccountType.java:3（被引用 105 次，首次 /tmp/stacks/aituan/services/trade-fulfillment-service/src/main/java/com/aituan/tradefulfillment/trade/TradeService.java:4） |
| 2 | `iam_account.status` ∈ {disabled, locked, normal} | 数据库表设计.md:111 | **enforced_switch** | switch case @ /tmp/stacks/aituan/services/identity-asset-service/src/main/java/com/aituan/identity/admin/AdminService.java:82 |
| 3 | `iam_sms_code.scene` ∈ {bind, login, register, sensitive_verify} | 数据库表设计.md:123 | **doc_drift** | DDL 中无此表/列 |
| 4 | `iam_sms_code.status` ∈ {expired, unused, used} | 数据库表设计.md:127 | **doc_drift** | DDL 中无此表/列 |
| 5 | `iam_sms_code.send_channel` ∈ {email, mock_console, sms} | 数据库表设计.md:128 | **doc_drift** | DDL 中无此表/列 |
| 6 | `user_profile.register_source` ∈ {app, invite, mock} | 数据库表设计.md:168 | **no_evidence** | DDL 为 VARCHAR(40)，未找到枚举/switch/字面量判断 |
| 7 | `user_profile.status` ∈ {disabled, normal} | 数据库表设计.md:171 | **enforced_switch** | switch case @ /tmp/stacks/aituan/services/backend/src/main/java/com/aituan/admin/AdminService.java:352；多出：blocked |
| 8 | `merchant_store.status` ∈ {closed, offline, open, paused} | 数据库表设计.md:216 | **value_drift_switch** | switch case @ /tmp/stacks/aituan/services/backend/src/main/java/com/aituan/admin/AdminService.java:360；缺少：offline, paused |
| 9 | `catalog_item.item_type` ∈ {beauty, entertainment, group_buy, hotel, massage, takeaway, ticket} | 数据库表设计.md:247 | **doc_drift** | DDL 中无此表/列；但代码枚举 BusinessType 覆盖该值域（/tmp/stacks/aituan/services/common-contract/src/main/java/com/aituan/common/enums/BusinessType.java:3），可能是字段改名/文档陈旧 |
| 10 | `catalog_item.status` ∈ {draft, off_sale, on_sale, sold_out} | 数据库表设计.md:255 | **value_drift_switch** | switch case @ /tmp/stacks/aituan/services/backend/src/main/java/com/aituan/catalog/CatalogService.java:265；缺少：draft, sold_out；多出：offline, online, 上架, 下架, 停售, 售卖 |
| 11 | `order_main.order_type` ∈ {booking, group_buy, hotel, takeaway, ticket} | 数据库表设计.md:314 | **value_drift** | 枚举 `BusinessType` @ /tmp/stacks/aituan/services/common-contract/src/main/java/com/aituan/common/enums/BusinessType.java:3（被引用 22 次，首次 /tmp/stacks/aituan/services/backend/src/main/java/com/aituan/trade/TradeRepository.java:3）；多出：beauty, entertainment, massage, movie；缺少：booking |
| 12 | `order_main.payment_status` ∈ {failed, paid, paying, timeout, unpaid} | 数据库表设计.md:327 | **enforced_enum_extra** | 枚举 `PaymentStatus` @ /tmp/stacks/aituan/services/common-contract/src/main/java/com/aituan/common/enums/PaymentStatus.java:3（被引用 14 次，首次 /tmp/stacks/aituan/services/backend/src/main/java/com/aituan/trade/TradeService.java:6）；多出：refunded |
| 13 | `order_main.payment_method` ∈ {mock} | 数据库表设计.md:328 | **literal_check** | 字面量比较 @ /tmp/stacks/aituan/services/backend/src/main/java/com/aituan/trade/TradeService.java:143（命中 mock；方向需人工确认） |
| 14 | `order_main.order_status` ∈ {accepted, cancelled, completed, created, delivering, paid, preparing, refunded} | 数据库表设计.md:329 | **doc_drift** | DDL 中无此表/列 |
| 15 | `order_main.fulfillment_status` ∈ {closed, finished, pending, processing} | 数据库表设计.md:330 | **literal_check** | 字面量比较 @ /tmp/stacks/aituan/services/trade-fulfillment-service/src/main/java/com/aituan/tradefulfillment/trade/TradeService.java:711（命中 pending；方向需人工确认） |
| 16 | `order_main.display_status` ∈ {pending_finish, unpaid, unused, used} | 数据库表设计.md:331 | **value_drift** | 枚举 `DisplayOrderStatus` @ /tmp/stacks/aituan/services/common-contract/src/main/java/com/aituan/common/enums/DisplayOrderStatus.java:3（被引用 24 次，首次 /tmp/stacks/aituan/services/backend/src/main/java/com/aituan/trade/TradeService.java:5）；多出：cancelled, pending, refunded；缺少：pending_finish |

## 方法

1. 只取采集到的文档规则（L0，集合断言），不回读推断。
2. 先查 DDL：列不存在 → `doc_drift`；ENUM/CHECK 覆盖 → `db_enforced`。
3. 再查代码枚举：值域完全覆盖 → `enforced_enum`（多出值标注）；部分重合 → `value_drift`。
4. 枚举必须被业务代码引用（引用数为 0 时证据降级，不冒充落实）。
5. 其余 → `no_evidence`，进入下一轮运行时验证清单。
