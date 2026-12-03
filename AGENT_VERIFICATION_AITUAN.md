# 独立 Agent 验证报告：团购券核销（aituan）

> 验证者：干净上下文的独立 agent（不共享主会话推理）
> 环境：demo/H2，门店 3（江南小馆，`businessType=group_buy`），商家账号 `demo_groupbuy_merchant`
> 证据：`/tmp/agent-verification.json`；服务已停、端口已关

## 清单结果：8/8 PASS

| # | 验证项 | 结果 |
|---|---|---|
| 1 | 登录 → 选团购商品 → 下单 → 支付拿到券码 | PASS（券 `88671166`，订单 9018） |
| 2 | 商家首次核销 | PASS（订单/券变 used） |
| 3 | 同一券码二次核销 | PASS（被拒：`5002 券码已核销`） |
| 4 | 核销后用户申请退款 | PASS（被拒：`5002`） |
| 5 | 新单支付后、未核销时用户退款 | PASS（退款成功，券 refunded，98.00） |
| 6 | 退款后再核销 | PASS（被拒：`5002 券码已退款失效`） |
| 7 | 引用抽查：`API 分组设计.md:124` | PASS（原文与报告一致） |
| 8 | 引用抽查：`SecurityConfig` 的 `/api/common/** permitAll` | PASS（确有三处放行） |

## 清单外发现（高价值）

**已核销并已完成的团购订单，商家端仍可全额退款成功。**

- 请求：`POST /api/merchant/trade/orders/9018/refund` → `code 0`
- 结果：`refundAmount=168.00`，券 `used → refunded`，订单 `refunded`
- 冲突证据：
  - 商品运行时 `refundPolicy`：「未核销随时申请退款；已核销不支持退款」
  - 设计文档《2组-软件概要设计说明书.md:541》：券码订单只允许「待核销 → 退款中 → 已退款」，
    没有「已核销 → 已退款」路径
  - 用户侧同一场景被正确拒绝（`5002`）
- 代码根因：`TradeService.canStaffRefund`（约 759 行）只检查
  `paymentStatus=PAID && !isRefunded`，**不检查券状态**；用户侧 `canUserRefund` 检查了 `voucher.status=unused`。
- 建议：商家退款复用用户侧规则（已核销不可退），或补「核销后仅平台可退」的显式规则与审计日志。

## 对第 8 条发现的修正（避免过度指控）

`/api/common/**` 在 SecurityConfig 中确实是 `permitAll`，但**上传接口在 service 层仍要求登录**
（`CurrentUserContext.required()` 返回 2001）；匿名只读是成立的。
因此准确表述是：「文档要求按接口鉴权，实现是**路径全放行 + 个别接口自查**」——口径不一致，但不是“整段公开越权”。

## 次要观察

- 同一业务码 `2001` 时而 HTTP 401、时而 HTTP 200，协议不一致。
- 不存在的 `/api/common` 路径返回 500/9999，而非 404。

## 零残留

- 服务已停、18080 端口已关；H2 内存库随进程销毁；未写业务文件；两个仓库均未修改、未提交。
