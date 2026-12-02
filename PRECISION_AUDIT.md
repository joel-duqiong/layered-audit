# 精度审计（2026-12-02）

**46 条 defect 根因：真 38 / 假 5 / 未验 3**

已判 43 条中，真 38 条 → **精度 88.4%**

> ⚠️ 这是**同一 Agent 自查**，不是独立证伪。按项目纪律，它只能算「自查记录」，
> 不能当作「已验证」。要有说服力，需要另一个无上下文的 Agent 抽查其中 10 条。

## 假阳性（5 条，逐条说明为什么）

- **order.item_quantity_unvalidated**（HIGH）—— PackageItemRequest 有 @NotNull @Min(1)，Controller 上 @Valid
- **entity.no_value_equality**（MEDIUM）—— 无 equals/hashCode 属实；但 JPA 实体按身份比较是常规做法
- **apply.null_input.npe_instead_of_422**（MEDIUM）—— CreateOrderRequest 的 name/phone 等有 @NotBlank，@Valid 在服务前拦截
- **package.applyItems.mutate_before_validate**（MEDIUM）—— 先 normalizeItems 校验(133) 再 removeIf(137)，顺序相反
- **upload.no_size_limit**（MEDIUM）—— application.yml:25-26 有 5MB、nginx 6m；服务层无限不等于系统无限

共同点：三条是「**把单层缺失说成系统缺失**」——服务层没有校验就说没校验（DTO 上有）、
服务层没有上限就说没上限（配置里有）、单测路径没有就说会 NPE（@Valid 拦住了）。
这类错误的危害是**看起来更严重**，会误导优先级。

## 需要修正的真（说对了，但过头）

- **order_no.no_collision_guarantee** —— yyyyMMddHHmmss+3位=1000/秒；但有 uk_orders_order_no 与 5 次重试，不会『必然』撞号，是冲突报错
- **spring.self_invocation_bypasses_proxy** —— update 内部调用 findPackage，自调用绕过代理；外层已有事务，影响有限
- **traceid.client_controlled_no_validation** —— X-Trace-Id 无格式/长度校验即入日志与响应头；CRLF 被容器拦，主要是日志注入
- **errhandler.response_shape_inconsistent** —— client-abort 返回 ResponseEntity<Void> 499，与 ApiResponse 形状不同
- **numeric.amount_exceeds_js_safe_integer** —— yuanToCent 用 double；超过 2^53 分丢精度，实际量级不可达

## 未验（3 条）

- **frontend.item_count_semantics_divergent** —— 本轮未逐条核对
- **column.default_declared_in_three_places** —— 本轮未逐条核对
- **api.dead_endpoints** —— 本轮未逐条核对

## 全部明细

| 根因 | 严重度 | 判定 | 依据 |
|---|---|---|---|
| `order.item_quantity_unvalidated` | HIGH | 假 | PackageItemRequest 有 @NotNull @Min(1)，Controller 上 @Valid |
| `apply.null_input.npe_instead_of_422` | MEDIUM | 假 | CreateOrderRequest 的 name/phone 等有 @NotBlank，@Valid 在服务前拦截 |
| `package.applyItems.mutate_before_validate` | MEDIUM | 假 | 先 normalizeItems 校验(133) 再 removeIf(137)，顺序相反 |
| `upload.no_size_limit` | MEDIUM | 假 | application.yml:25-26 有 5MB、nginx 6m；服务层无限不等于系统无限 |
| `entity.no_value_equality` | MEDIUM | 假（作为缺陷） | 无 equals/hashCode 属实；但 JPA 实体按身份比较是常规做法 |
| `column.default_declared_in_three_places` | LOW | 未验 | 本轮未逐条核对 |
| `api.dead_endpoints` | LOW | 未验 | 本轮未逐条核对 |
| `frontend.item_count_semantics_divergent` | MEDIUM | 未验 | 本轮未逐条核对 |
| `upload.content_type_not_sniffed` | CRITICAL | 真 | 仅校验扩展名与客户端自报 Content-Type（UploadService:47-62），无魔数嗅探 |
| `cors.allowed_origin_patterns_too_broad` | HIGH | 真 | 默认 localhost:[*] + 192.168/10/172 段全放，且全明文 |
| `order.snapshot.item_ownership_unchecked` | HIGH | 真 | buildPackageSnapshot 对任意 productId 取图，不校验归属；空明细回退套餐默认(159-183) |
| `audit.client_ip_trusted_from_header` | HIGH | 真 | TraceIdFilter:52 取 XFF 首段；nginx 用 $proxy_add_x_forwarded_for，首段仍可伪造 |
| `banquet_package.items_exposed` | HIGH | 真 | getItems 直接返回内部 List（BanquetPackage:111） |
| `frontend.list_hardcoded_limit_100` | HIGH | 真 | banquetApi.js:199/255/287 固定 pageSize=100 |
| `index.idx_products_name_unusable` | HIGH | 真 | LIKE '%kw%'（ProductService:135）前导通配使 idx_products_name 失效 |
| `error.message_mismatch` | LOW | 真 | planTotalCent/depositCent 为 null 时同样报『金额不能小于 0』 |
| `money_input.normalization_silently_mutates_value` | LOW | 真 | normalizeMoneyInput 去非数字并截断两位，静默改变输入 |
| `service.helpers.duplicated` | LOW | 真 | normalizePage/PageSize 在 Order/Package/Product 三处逐字相同 |
| `errhandler.internal_detail_leak` | MEDIUM | 真 | DB 原文与解析器原文均外泄；泛化分支本身不泄露 |
| `api.snapshot_structure_undeclared` | MEDIUM | 真 | OrderResponse 以 JsonNode 承载快照，契约无 schema |
| `dto.required_check_missing` | MEDIUM | 真 | address 在 DDL 为 NOT NULL，DTO 无 @NotNull；靠服务层兜成空串 |
| `dto.unknown_field_silent_drop` | MEDIUM | 真 | Spring Boot 默认忽略未知字段；拼错即丢并回退套餐默认明细 |
| `errhandler.badrequest_echoes_body` | MEDIUM | 真 | handleBadRequest 把解析器原文放进 details.message，可能含请求体片段 |
| `errhandler.db_constraint_text_leak` | MEDIUM | 真 | handleDataIntegrity 回传 getMostSpecificCause().getMessage()（含约束/列名） |
| `frontend.image_fallback_cross_domain` | MEDIUM | 真 | mapProduct 兜底指向 packages 种子图 |
| `order.apply.amount_invariants_weak` | MEDIUM | 真 | apply 只判 planTotalCent/depositCent >= 0，未校验定金≤成交价 |
| `order.create.n_plus_one_per_item` | MEDIUM | 真 | 每个明细 findProduct + getCategory() 各一次查询，无 fetch join |
| `order.update.no_concurrency_control` | MEDIUM | 真 | BanquetOrder 无 @Version，丢失更新可发生 |
| `orders.no_data_lifecycle` | MEDIUM | 真 | orders 建表无 is_deleted/归档列 |
| `package.list.n_plus_one_per_package` | MEDIUM | 真 | toResponse 逐个取 items（懒加载），列表无 fetch |
| `service.public_api_returns_jpa_entity` | MEDIUM | 真 | public findPackage 直接返回 BanquetPackage 实体 |
| `upload.limit_declared_in_three_places` | MEDIUM | 真 | Spring 5MB(yml:25)、nginx 6m(default.conf:7)、文档 5MB —— 且 5MB≠6m |
| `webconfig.static_root_normalization_env_dependent` | MEDIUM | 真 | Path.toUri() 仅当目录存在才补尾斜杠，启动前不存在则 resource location 形式不同 |
| `errhandler.response_shape_inconsistent` | LOW | 真（事实） | client-abort 返回 ResponseEntity<Void> 499，与 ApiResponse 形状不同 |
| `spring.self_invocation_bypasses_proxy` | MEDIUM | 真（事实） | update 内部调用 findPackage，自调用绕过代理；外层已有事务，影响有限 |
| `numeric.amount_exceeds_js_safe_integer` | LOW | 真（低影响） | yuanToCent 用 double；超过 2^53 分丢精度，实际量级不可达 |
| `oracle.assertion_weak_under_mutation` | MEDIUM | 真（元结论） | 变异后观测变但判定不变 —— 是我们 oracle 的弱点，不是仓库缺陷 |
| `authz.no_authorization_layer` | CRITICAL | 真（动态） | 全仓无鉴权注解、无 spring-security；原运行伪造 Bearer 可读写 |
| `errhandler.client_error_mapped_to_500` | HIGH | 真（动态） | 畸形请求触发未注册异常 → 兜底 500 |
| `cors.empty_whitelist_fails_open` | HIGH | 真（动态） | 原运行实测空名单放行任意 Origin；Spring applyPermitDefaultValues 未被空数组清掉 |
| `rule.missing_in_db_dto_service` | HIGH | 真（动态） | 四条业务不变量在 DB/DTO/服务三层均无表达 |
| `config.bad_upload_dir_kills_startup` | LOW | 真（动态） | SeedAssetInitializer 启动期 IO 失败致上下文起不来 |
| `config.binding_priority_surprise` | MEDIUM | 真（动态） | CORS_ALLOWED_ORIGINS 与 APP_CORS_ALLOWED_ORIGINS 并存时后者胜，无告警 |
| `softdelete.resurrects_row` | MEDIUM | 真（动态） | 同名重建命中已软删行，id 复用；UNIQUE(name) 与软删冲突 |
| `order_no.no_collision_guarantee` | HIGH | 真（需修正） | yyyyMMddHHmmss+3位=1000/秒；但有 uk_orders_order_no 与 5 次重试，不会『必然』撞号，是冲突报错 |
| `traceid.client_controlled_no_validation` | MEDIUM | 真（需修正） | X-Trace-Id 无格式/长度校验即入日志与响应头；CRLF 被容器拦，主要是日志注入 |
