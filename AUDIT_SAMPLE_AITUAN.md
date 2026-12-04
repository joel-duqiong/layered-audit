# 一页纸审计样例：aituan（爱团）

> 审计日期：2026-12-03　对象：`PUAA-Team/aituan`（services 后端）
> 方式：**文档 × 代码 × 运行时** 三方对账。不读代码也能看懂结论。

## 一句话结论

从项目自带的需求/设计文档里提取出 **16 条可判定的业务规则**：
**3 条确认落实，13 条存在差异或无法确认**；其中 **2 类差异已在真实接口上复现**
（不是推测）。

## 我们怎么查的（三句话）

1. 从需求/设计文档里摘下能判定的规则（字段能取哪些值、有什么约束）。
2. 在代码和数据库定义里找“这条规则在哪落实”。
3. 把服务真的跑起来，用文档声明的值调接口，看它是接受还是拒绝。

## 主要发现

| # | 严重度 | 发现 | 文档怎么说 | 代码/系统实际 |
|---|---|---|---|---|
| 1 | **高** | 门店“暂停营业/下线”不可用 | 门店状态可为 `open / closed / paused / offline`（`docs/stage1/数据库表设计.md:216`） | 接口只接受 `open`、`closed`；传 `paused`/`offline` 被拒：「门店状态只能是 open 或 closed」 |
| 2 | **高** | 商品“草稿/售罄”不可用 | 商品状态可为 `draft / on_sale / off_sale / sold_out`（同文档 :255） | 接口只接受 `on_sale`、`off_sale`；传 `draft`/`sold_out` 被拒：「商品状态只能是 on_sale 或 off_sale」 |
| 3 | 中 | 订单展示状态对不上 | `display_status` 含 `pending_finish`（:331） | 代码枚举里没有 `pending_finish`，对应值叫 `pending`；另有文档未写的 `cancelled/refunded` |
| 4 | 中 | “预约”类型不存在 | 订单类型含 `booking`（:314） | 代码业务类型里没有 `booking`；反而多出 `movie`、`beauty`、`entertainment`、`massage` |
| 5 | 中 | 文档与库表不一致 | 文档写 `iam_sms_code` 表、`item_type` 字段、`order_main.order_status` 字段 | 库里没有这张表/这些字段（实际是 `iam_verification_code`、`business_type`，订单状态字段不存在） |
| 6 | 低 | 代码比文档多放行值 | `payment_status` 未写 `refunded`；账号状态只写 `normal/disabled/locked`（:111、:327） | 支付状态代码接受 `refunded`；账号状态代码接受 `blocked` |
| 7 | 低 | 找不到落实证据 | `user_profile.register_source` 的取值域（:168） | 字段是普通字符串，没有枚举/校验/判断证据（**不等于没实现**，需人工确认） |
| 8 | 中 | `/api/common` 权限口径不一致 | 文档要求「按接口具体权限判定」（`API 分组设计.md:124`） | 三处 `SecurityConfig` 路径 `permitAll`；上传在 service 层仍校验登录（匿名只读成立） |
| 9 | **高** | 已核销订单商家仍可全额退款 | 商品退款规则「已核销不支持退款」；设计状态机只允许「待核销」退款（`2组-软件概要设计说明书.md:541`） | 商家退款接口 `code 0`，券 `used→refunded`，退 168.00；根因 `TradeService.canStaffRefund` 不检查券状态（用户侧却被正确拒绝） |
| 10 | **高** | 已完成外卖订单商家仍可退款 | 设计文档只允许「待接单/制作中/配送中」退款（`:540`） | 商家退款 `code 0`，`completed→refunded`，退 43.80 |
| 11 | 中 | 商家退款不回补库存 | 文档未明确，但与用户退款行为不一致 | 同一状态下用户退款回补 2 件，商家退款不回补，库存泄漏 |
| 12 | **高** | 同一券码可被并发重复核销 | 券码核销应一次性 | 5 并发核销同一券，4 个返回成功；DB 最后写入者胜 |
| 13 | **高** | 团购单并发首次支付生成多张券 | 一笔订单一张券 | 同一订单 4 条 paid 记录 + 4 张券，均可核销 |

### 影响（说人话）

- **1、2**：如果按 PRD 做前端，商家端的“暂停营业”、商品端的“草稿箱/售罄”会被后端直接拒绝，
  功能实际上线不了；如果前端根本没做，那就是 PRD 里的功能缺了一块。
- **3、4**：接口返回的状态/类型和 PRD 的取值对不上，前端展示、统计报表、对账都可能错位。
- **5**：新同事按文档建表、联调会直接失败；这是文档债务，但会持续制造 bug。
- **6、7**：口径不清，可能影响退款对账和风控，需要产品拍板。

## 证据与复现

运行时证据（两分钟可复现）：

```bash
cd services && mvn -q -pl backend -am -DskipTests package
java -jar backend/target/aituan-backend-0.0.1-SNAPSHOT.jar \
  --server.port=18080 --spring.profiles.active=demo
python3 tools/aituan_runtime_probe.py --base http://127.0.0.1:18080 \
  --admin demo_admin --merchant demo_merchant --password 123456 \
  --out /tmp/aituan-probes.json
# 输出：paused/offline、draft/sold_out 均为 reject；closed/on_sale/off_sale 为 accept
```

静态对账明细（16 条逐条给文档行号与代码文件行号）：见 `PRD_ENFORCEMENT.md`。

## 这份报告**不**包含什么

- 只覆盖 16 条文档规则与状态类接口；**没有**覆盖下单/支付全流程、并发、权限、性能。
- 不判断“文档对还是实现对”——这需要产品拍板；我们只把差异和证据摆出来。
- `no_evidence` 只表示“没找到证据”，**不判“没实现”**。

## 它值多少钱（诚实说明）

- 它回答的是：**PRD 里写的规则，系统到底按不按它做**——这次 16 条里 13 条有差异。
- 它不回答：代码质量、安全漏洞、性能。那些需要另外的审计维度。
- 一个项目从提取规则到出这类报告，目前是 **2–3 天**的量级（文档越结构化越快）。
