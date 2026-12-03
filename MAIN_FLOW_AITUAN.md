# 爱团主流程实测（完整链路，无 PRD 也能做）

## 一句话结论

手动接单门店（store 1）：**登录 → 加购 → 结算预览 → 下单 → 支付 → 商家接单 → 备餐 → 出餐 → 配送 → 送达 → 完成**，全链路通过；
另一单支付后用户退款成功；**金额勾稽、状态推进、库存还原全部正确**。

## 实测步骤（真实接口，demo/H2）

| 步骤 | 接口 | 结果 |
|---|---|---|
| 结算预览 | `POST /api/app/trade/checkout/preview` | 应付 43.8 |
| 创建订单 | `POST /api/app/trade/orders` | 订单创建，unpaid/created |
| 模拟支付 | `POST /api/app/trade/orders/{id}/pay` | paid / merchant_pending |
| 商家接单 | `POST /api/merchant/trade/orders/{id}/accept` | accepted |
| 开始备餐 | `.../prepare` | preparing |
| 出餐 | `.../ready` | ready_for_delivery |
| 配送推进 ×2 | `.../delivery/advance` | delivering → delivered |
| 完成 | `.../complete` | completed / display=used |
| 第二单支付后退款 | `POST /api/app/trade/orders/{id}/refund` | refunded，退款额=应付 43.8 |

## 不变量（不依赖 PRD，也能判对错）

- **金额**：应付 43.8 = 商品 39.8 + 配送 4.0 + 打包 0 − 优惠 0；预览、下单、支付、详情四处一致。
- **状态机**：`unpaid → paid → merchant_pending → accepted → preparing → ready_for_delivery → delivering → delivered → completed`，每步合法。
- **退款**：退款额 = 应付；订单转 refunded。
- **库存**：500 →（第一单 2 件）498 →（第二单 2 件）496 →（退款）**恢复到 498**，只退第二单的量。

## 主流程里发现的真问题

1. **种子地址没有经纬度，新用户用默认地址无法下单**（预览 `deliverable=false`，创建被拒）。
   对第一次试用的人是主流程阻断。
2. **自动接单门店（store 2）支付后直接 `accepted`**，而用户自助退款只允许在 `merchant_pending` 阶段——
   意味着自动接单门店的**用户退款窗口为零**，只能联系商家。这是产品规则还是缺口，需要确认。
3. 起送价生效：单件 19.9 < 起送 20 被拒，两件通过——这是预期行为，不是缺陷。

## 没有 PRD 时，我们靠什么

- **从代码反推功能地图**（`tools/feature_map.py`）：
  **258 个接口、35 个控制器、60 张表、4 个状态枚举**（支付/展示/账号/业务类型），
  按控制器列出能力与代表路径。
- **主流程**从代码里的入口和状态机推出，再用真实接口验证。
- **不变量**（金额勾稽、库存增减、状态合法）从数据模型和代码推出，不依赖需求文档。

## 限制

- 只覆盖外卖门店 1/2；团购/酒店/券码核销未走。
- 未测并发、幂等、权限绕过。
- 数据在 H2 内存，服务已停止，探针订单/地址无残留。
