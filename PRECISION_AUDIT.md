# 精度审计（2026-12-02，已按独立抽查更正）

**47 条：真 40 / 假 4 / 未验 3**

已判 44 条中真 40 条 → **精度 90.9%**

> 流程：先自查 46 条，再派一个无上下文的 Agent 抽查 10 条（5 真 5 假）。
> 结果 **9 条同意、1 条不同意**；另发现 1 条审计外真缺陷。已全部按其更正。

## 独立抽查推翻了什么

**`package.applyItems.mutate_before_validate`：我判「假」，错了。**

```
133  normalizeItems(itemRequests)      // 只查重复
137  getItems().removeIf(...)          // 先删明细
144  item.setProduct(findProduct(...)) // 后查商品存在性
```

缺陷说的是 137→144（先删后查），**我却拿 133 的查重当反证 —— 答错了题**。
原缺陷自己已写明「有 @Transactional，会回滚」，我把这条限定当成了缺陷不成立。
正确判定：**真（低影响）**。

## 审计外新发现（1 条真缺陷）

- **`order.items.null_element_npe`**（MEDIUM）—— `@Valid` 对集合级联校验时**跳过 null 元素**，
  所以 `{"packageItems":[null]}` 能过 DTO 层，到 `OrderService:215` / `:226` 抛 NPE → 兜底 500。
  类目上「null 入参 → 500」确实存在，机理不在 `.trim()` 而在归一化。

## 假阳性（4 条）

- **order.item_quantity_unvalidated**（HIGH）—— PackageItemRequest 有 @NotNull @Min(1)，Controller 上 @Valid
- **entity.no_value_equality**（MEDIUM）—— 无 equals/hashCode 属实；但 JPA 实体按身份比较是常规做法
- **apply.null_input.npe_instead_of_422**（MEDIUM）—— CreateOrderRequest 的 name/phone 等有 @NotBlank，@Valid 在服务前拦截
- **upload.no_size_limit**（MEDIUM）—— application.yml:25-26 有 5MB、nginx 6m；服务层无限不等于系统无限

## 需修正／降级的真（6 条）

- **upload.content_type_not_sniffed** —— 仅校验扩展名与自报 Content-Type，无魔数嗅探；但 UUID 重命名 + nginx nosniff + 扩展名白名单三层叠加，缺的是纵深防御，CRITICAL 偏高
- **cors.empty_whitelist_fails_open** —— WebConfig:19-22 空数组；CorsRegistration 构造即 applyPermitDefaultValues 置 allowedOrigins=*，setAllowedOriginPatterns(空) 不清它 → checkOrigin 命中 *
- **order_no.no_collision_guarantee** —— yyyyMMddHHmmss+3位=1000/秒；但有 uk_orders_order_no 与 5 次重试，不会『必然』撞号，是冲突报错
- **package.applyItems.mutate_before_validate** —— removeIf(137) 在 findProduct(144) 之前：先删明细后查商品存在性；create/update 有 @Transactional，异常整笔回滚，故影响有限。【2026-12-02 独立抽查更正：原判『假』是拿 133 的查重当反证，答错了题】
- **softdelete.resurrects_row** —— CategoryService:40-49 用 findByName（Repository:11 不过滤 is_deleted）取回已删行再置回 false，同 id 同 sort_order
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
| `upload.no_size_limit` | MEDIUM | 假 | application.yml:25-26 有 5MB、nginx 6m；服务层无限不等于系统无限 |
| `entity.no_value_equality` | MEDIUM | 假（作为缺陷） | 无 equals/hashCode 属实；但 JPA 实体按身份比较是常规做法 |
| `column.default_declared_in_three_places` | LOW | 未验 | 本轮未逐条核对 |
| `api.dead_endpoints` | LOW | 未验 | 本轮未逐条核对 |
| `frontend.item_count_semantics_divergent` | MEDIUM | 未验 | 本轮未逐条核对 |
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
| `upload.content_type_not_sniffed` | CRITICAL | 真（严重度偏高） | 仅校验扩展名与自报 Content-Type，无魔数嗅探；但 UUID 重命名 + nginx nosniff + 扩展名白名单三层叠加，缺的是纵深防御，CRITICAL 偏高 |
| `errhandler.response_shape_inconsistent` | LOW | 真（事实） | client-abort 返回 ResponseEntity<Void> 499，与 ApiResponse 形状不同 |
| `spring.self_invocation_bypasses_proxy` | MEDIUM | 真（事实） | update 内部调用 findPackage，自调用绕过代理；外层已有事务，影响有限 |
| `numeric.amount_exceeds_js_safe_integer` | LOW | 真（低影响） | yuanToCent 用 double；超过 2^53 分丢精度，实际量级不可达 |
| `package.applyItems.mutate_before_validate` | MEDIUM | 真（低影响） | removeIf(137) 在 findProduct(144) 之前：先删明细后查商品存在性；create/update 有 @Transactional，异常整笔回滚，故影响有限。【2026-12-02 独立抽查更正：原判『假』是拿 133 的查重当反证，答错了题】 |
| `oracle.assertion_weak_under_mutation` | MEDIUM | 真（元结论） | 变异后观测变但判定不变 —— 是我们 oracle 的弱点，不是仓库缺陷 |
| `authz.no_authorization_layer` | CRITICAL | 真（动态） | 全仓无鉴权注解、无 spring-security；原运行伪造 Bearer 可读写 |
| `errhandler.client_error_mapped_to_500` | HIGH | 真（动态） | 畸形请求触发未注册异常 → 兜底 500 |
| `rule.missing_in_db_dto_service` | HIGH | 真（动态） | 四条业务不变量在 DB/DTO/服务三层均无表达 |
| `config.bad_upload_dir_kills_startup` | LOW | 真（动态） | SeedAssetInitializer 启动期 IO 失败致上下文起不来 |
| `config.binding_priority_surprise` | MEDIUM | 真（动态） | CORS_ALLOWED_ORIGINS 与 APP_CORS_ALLOWED_ORIGINS 并存时后者胜，无告警 |
| `order.items.null_element_npe` | MEDIUM | 真（审计外新发现） | @Valid 对集合级联时跳过 null 元素；{"packageItems":[null]} 过 DTO 层 → OrderService:215 / :226 NPE → 兜底 500 |
| `order_no.no_collision_guarantee` | HIGH | 真（需修正） | yyyyMMddHHmmss+3位=1000/秒；但有 uk_orders_order_no 与 5 次重试，不会『必然』撞号，是冲突报错 |
| `traceid.client_controlled_no_validation` | MEDIUM | 真（需修正） | X-Trace-Id 无格式/长度校验即入日志与响应头；CRLF 被容器拦，主要是日志注入 |
| `cors.empty_whitelist_fails_open` | HIGH | 真（静态可证） | WebConfig:19-22 空数组；CorsRegistration 构造即 applyPermitDefaultValues 置 allowedOrigins=*，setAllowedOriginPatterns(空) 不清它 → checkOrigin 命中 * |
| `softdelete.resurrects_row` | MEDIUM | 真（静态可证） | CategoryService:40-49 用 findByName（Repository:11 不过滤 is_deleted）取回已删行再置回 false，同 id 同 sort_order |

## 这条审计的边界

1. 独立抽查只覆盖 10/47，其余 37 条仍是自查 —— **精度是抽样估计，不是全量验证**。
2. 抽查暴露的问题不是「结论不准」，是「**论证可能没对准主张**」（#5 拿 A 的反证反驳 B 的主张）。
   这类错误在自查里最难发现，因为写的人以为自己在回答同一个问题。
3. 新发现的那条 NPE 说明：**按层写出的台账会漏掉跨层组合**（DTO 级联 × 集合 null 元素）。
