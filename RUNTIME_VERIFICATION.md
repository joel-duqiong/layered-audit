# aituan 运行时验证报告

目的：把静态落实报告里的「值漂移」从推断变成**可复现的运行时事实**。

## 环境

- 被测：`services/backend`（Spring Boot，默认 `demo` profile）
- 数据库：H2 内存（`jdbc:h2:mem:aituan_demo;MODE=MySQL`），Flyway 20 个迁移 + 种子数据
- 端口：18080；账号：`demo_admin` / `demo_merchant`（种子口令 `123456`）
- 进程退出即销毁数据，不写业务库、不产出文件

启动（约 20 秒）：

```bash
cd services && mvn -q -pl backend -am -DskipTests package
java -jar backend/target/aituan-backend-0.0.1-SNAPSHOT.jar \
  --server.port=18080 --spring.profiles.active=demo
python3 tools/aituan_runtime_probe.py --base http://127.0.0.1:18080 \
  --admin demo_admin --merchant demo_merchant --password 123456 \
  --out /tmp/aituan-probes.json
```

## 观测结果（2026-12-03，实跑）

| 探针 | 文档期望 | 实际 | 接口返回 |
|---|---|---|---|
| `merchant_store.status=paused` | 接受（文档 `数据库表设计.md:216`） | **拒绝** | code=1000「门店状态只能是 open 或 closed」 |
| `merchant_store.status=offline` | 接受（同上） | **拒绝** | code=1000「门店状态只能是 open 或 closed」 |
| `merchant_store.status=closed` | 接受 | 接受 | code=0 success |
| `catalog_item.status=draft` | 接受（文档 `数据库表设计.md:255`） | **拒绝** | code=1000「商品状态只能是 on_sale 或 off_sale」 |
| `catalog_item.status=sold_out` | 接受（同上） | **拒绝** | code=1000「商品状态只能是 on_sale 或 off_sale」 |
| `catalog_item.status=on_sale` / `off_sale` | 接受 | 接受 | code=0 success |

探针脚本退出码 0（所有观测与预期一致，漂移已复现）：`ALL MATCH`。

## 结论（按「文档为 oracle」原则）

1. **`merchant_store.status`：文档声明的 `paused`、`offline` 未实现**（或文档已过期）。
   两者二者必居其一，需要产品确认哪一个才是权威：
   - 若文档是本期需求 → **功能缺失**（接口明确拒绝），属实现缺陷；
   - 若实现是本期范围 → **文档缺少「当前阶段不启用」限定**。对比文档对
     `payment_method` 的正确写法（「…，当前阶段只启用 mock」），这里没有限定语。
2. **`catalog_item.status`：文档声明的 `draft`、`sold_out` 同样未实现/文档过期。**

这两条即静态报告中的 `value_drift_switch`，现已升级为**运行时已证实不一致**（不是猜测）。

## 未覆盖 / 限制

- 只跑了 `demo`（H2）档；MySQL 档、其他微服务、网关未验证。
- 只覆盖状态类接口；`order_type` / `display_status` 需要完整下单流程，未打。
- 未做并发、权限绕过、幂等类验证。
- 探针使用种子演示账号与 demo JWT secret，不代表生产配置。

## 零残留

- 服务已停止；H2 为内存库，随进程销毁；未写任何业务文件。
- 探针只读 + 两次合法状态变更（closed / on_sale→off_sale→on_sale），全部在内存实例内。
