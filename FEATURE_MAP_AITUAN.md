# 功能地图（从代码反推，不依赖 PRD）

- 接口：**258** 个，分布在 **35** 个控制器
- 数据表：**60** 张
- 状态机候选：**4** 个枚举

## 接口地图（按控制器）

| 控制器 | 接口数 | 方法 | 代表路径 |
|---|---|---|---|
| `AdminController` | 34 | POST:16/GET:13/PUT:5 | GET /api/admin/account/profile<br>POST /api/admin/delivery/tasks/{taskId}/advance<br>GET /api/admin/announcements |
| `TradeOpsController` | 32 | POST:20/GET:12 | POST /api/merchant/trade/orders/{orderId}/abnormal<br>POST /api/admin/trade/orders/{orderId}/abnormal<br>POST /api/merchant/trade/orders/{orderId}/accept |
| `TradeController` | 18 | POST:8/GET:6/DELETE:2/PUT:2 | POST /api/app/trade/cart/items<br>POST /api/app/trade/orders/{orderId}/cancel<br>GET /api/app/trade/cart |
| `MerchantTradeStoreController` | 14 | POST:8/GET:6 | GET /api/merchant/trade/stores/{storeId}/delivery-rule<br>POST /api/merchant/trade/stores/{storeId}/delivery-rule<br>GET /api/admin/trade/stores/{storeId}/delivery-rule |
| `AccountController` | 12 | POST:4/GET:3/PUT:3/DELETE:2 | GET /api/app/account/addresses<br>POST /api/app/account/addresses<br>PUT /api/app/account/password |
| `InternalIdentityController` | 12 | POST:7/GET:5 | POST /internal/members/{userId}/growth<br>GET /internal/users/{userId}/addresses/{addressId}/snapshot<br>POST /internal/merchant-accounts/{accountId}/deactivate |
| `MessageController` | 12 | PATCH:10/GET:2 | PATCH /api/app/message/station/batch-delete<br>PATCH /api/app/messages/station/batch-delete<br>GET /api/app/message/station |
| `MerchantCatalogController` | 10 | POST:4/GET:3/PUT:2/DELETE:1 | GET /api/merchant/catalog/categories<br>POST /api/merchant/catalog/categories<br>POST /api/merchant/catalog/items |
| `SupportMerchantController` | 10 | POST:6/GET:4 | GET /api/merchant/ops/sessions/auto-reply-rules<br>POST /api/merchant/ops/sessions/auto-reply-rules<br>POST /api/merchant/ops/sessions/{id}/close |
| `AdminCatalogController` | 9 | POST:4/GET:3/PUT:2 | GET /api/admin/catalog/categories<br>POST /api/admin/catalog/categories<br>POST /api/admin/catalog/items |
| `AuthController` | 8 | POST:7/GET:1 | POST /api/open/auth/admin/login/password<br>GET /api/open/auth/token/check<br>POST /api/open/auth/user/login/password |
| `MerchantController` | 8 | GET:4/POST:2/PUT:2 | GET /api/merchant/certification<br>GET /api/merchant/certification/materials<br>POST /api/merchant/certification/materials |
| `MerchantCatalogInternalController` | 8 | GET:5/POST:3 | POST /internal/catalog/checkout-quote<br>POST /internal/inventory/deduct<br>GET /internal/stores/{storeId}/fulfillment-rules |
| `DiscoveryController` | 7 | GET:7 | GET /api/app/discovery/home<br>GET /api/app/discovery/items/{itemId}<br>GET /api/app/discovery/modules/{moduleCode} |
| `InteractionController` | 7 | GET:4/POST:3 | GET /api/app/interaction/reviews/me<br>POST /api/app/interaction/reviews/{id}/report<br>GET /api/app/interaction/orders/{orderId}/review |
| `SupportController` | 7 | POST:5/GET:2 | POST /api/app/support/sessions/{id}/close<br>POST /api/app/support/sessions<br>GET /api/app/support/sessions |
| `InternalTradeController` | 6 | GET:5/POST:1 | POST /internal/orders/{orderId}/reviewed<br>GET /internal/orders/{orderId}/snapshot<br>GET /internal/metrics/platform/orders |
| `ComplaintAdminController` | 4 | POST:3/GET:1 | POST /api/admin/governance/complaints/{id}/accept<br>POST /api/admin/governance/complaints/{id}/close<br>POST /api/admin/governance/complaints/{id}/resolve |
| `ComplaintController` | 4 | GET:2/POST:2 | GET /api/app/complaints/{id}<br>POST /api/app/complaints<br>GET /api/app/complaints |
| `CouponController` | 4 | GET:3/POST:1 | GET /api/app/account/coupons/available<br>POST /api/app/account/coupons/{templateId}/claim<br>GET /api/app/account/coupons |
| `PlatformInternalController` | 4 | GET:3/POST:1 | POST /internal/audit-logs<br>GET /internal/metrics/stores/{storeId}/engagement<br>GET /internal/metrics/platform/governance |
| `AiAssistantController` | 3 | GET:2/POST:1 | GET /api/app/ai/assistant/conversations/{conversationId}/messages<br>GET /api/app/ai/assistant/conversations/current<br>POST /api/app/ai/assistant/message |
| `CouponAdminController` | 3 | POST:1/GET:1/PUT:1 | POST /api/admin/operation/coupon-templates<br>GET /api/admin/operation/coupon-templates<br>PUT /api/admin/operation/coupon-templates/{id} |
| `InteractionMerchantController` | 3 | GET:2/POST:1 | GET /api/merchant/ops/reviews/{id}<br>POST /api/merchant/ops/reviews/{id}/reply<br>GET /api/merchant/ops/reviews |
| `SupportAdminController` | 3 | GET:2/POST:1 | GET /api/admin/governance/support/sessions/{id}<br>POST /api/admin/governance/support/sessions/{id}/messages<br>GET /api/admin/governance/support/sessions |
| `MemberAdminController` | 3 | POST:1/GET:1/PUT:1 | POST /api/admin/operation/member-levels<br>GET /api/admin/operation/member-levels<br>PUT /api/admin/operation/member-levels/{id} |
| `CommonFileController` | 2 | GET:1/POST:1 | GET /api/common/files/{bizType}/{fileName}<br>POST /api/common/files/upload |
| `DemoImageController` | 2 | GET:2 | GET /api/common/demo-images/{fileName:.+}<br>GET /api/common/demo-images/{fileName} |
| `ComplaintMerchantController` | 2 | GET:2 | GET /api/merchant/ops/complaints/{id}<br>GET /api/merchant/ops/complaints |
| `InteractionAdminController` | 2 | POST:1/GET:1 | POST /api/admin/governance/reviews/{id}/audit<br>GET /api/admin/governance/reviews |
| `LocationController` | 1 | GET:1 | GET /api/app/location/reverse-geocode |
| `PlatformAdminController` | 1 | GET:1 | GET /api/admin/governance/dashboard |
| `MemberController` | 1 | GET:1 | GET /api/app/account/member/info |
| `OpenMerchantController` | 1 | POST:1 | POST /api/open/merchant/applications |
| `MerchantOpsController` | 1 | GET:1 | GET /api/merchant/ops/dashboard |

## 数据地图（按表前缀）

| 域前缀 | 表数 | 表 |
|---|---|---|
| `merchant_` | 8 | merchant_application, merchant_audit_log, merchant_certification_material, merchant_delivery_rule, merchant_profile, merchant_store, merchant_support_auto_reply_rule, merchant_takeaway_setting |
| `order_` | 7 | order_booking_record, order_item, order_main, order_payment_record, order_refund_record, order_state_log, order_voucher |
| `iam_` | 6 | iam_account, iam_account_role, iam_permission, iam_role, iam_role_permission, iam_verification_code |
| `member_` | 6 | member_growth_log, member_level, member_recommend_config, member_weekly_coupon_batch, member_weekly_coupon_issue, member_weekly_coupon_rule |
| `catalog_` | 5 | catalog_category, catalog_item, catalog_item_tag, catalog_item_tag_rel, catalog_sku |
| `review_` | 5 | review_audit_log, review_helpful, review_record, review_reply, review_report |
| `user_` | 4 | user_address, user_coupon, user_favorite, user_profile |
| `sys_` | 4 | sys_audit_log, sys_config, sys_dict, sys_request_log |
| `support_` | 3 | support_message, support_session, support_station_message |
| `cart_` | 2 | cart, cart_item |
| `delivery_` | 2 | delivery_task, delivery_track_node |
| `complaint_` | 2 | complaint_log, complaint_ticket |
| `ai_` | 2 | ai_assistant_conversation, ai_assistant_message |
| `ops_` | 1 | ops_banner_config |
| `file_` | 1 | file_asset |
| `platform_` | 1 | platform_announcement |
| `coupon_` | 1 | coupon_template |

## 状态机候选（代码枚举）

| 枚举 | 取值 |
|---|---|
| `AccountType` | admin, merchant, user |
| `BusinessType` | beauty, entertainment, group_buy, hotel, massage, movie, takeaway, ticket |
| `DisplayOrderStatus` | cancelled, pending, refunded, unpaid, unused, used |
| `PaymentStatus` | failed, paid, paying, refunded, timeout, unpaid |

## 跨系统与自运行

- 数据访问家族：spring_jdbc(725), spring_data(387)
- 跨系统家族：http(25), mail(2)
- 自运行任务：spring_scheduled(2)
