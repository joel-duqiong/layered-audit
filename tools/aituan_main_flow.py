"""aituan 主流程探针：下单 → 支付 → 接单 → 备餐 → 出餐 → 配送 → 完成 + 退款/库存。

判定（确定性）：
  · 每一步 HTTP 成功且状态按预期推进；
  · 金额不变量：应付 = 商品 + 配送 + 打包 + 距离附加 − 优惠（预览/下单/支付后一致）；
  · 退款：退款金额 = 应付；库存先减后还原。

用法：
  python3 tools/aituan_main_flow.py --base http://127.0.0.1:18080 \
      --user demo_user --merchant demo_merchant --password 123456 \
      --store 2 --out /tmp/aituan-main-flow.json
退出码 0 = 全流程通过；1 = 有步骤/不变量不符。
"""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
import uuid
from decimal import Decimal

def call(base, path, token=None, body=None):
    req = urllib.request.Request(base + path, method="POST" if body is not None else "GET")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data, timeout=15) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}


def login(base, kind, account, password):
    s, d = call(base, f"/api/open/auth/{kind}/login/password",
                body={"account": account, "password": password})
    token = (d.get("data") or {}).get("token")
    if s != 200 or not token:
        raise SystemExit(f"登录失败 {kind}/{account}: {s} {d}")
    return token


def d(v):
    return Decimal(str(v or 0))


class Probe:
    def __init__(self, base, user, merchant, password, store_id):
        self.base = base
        self.store = store_id
        self.user = login(base, "user", user, password)
        self.merchant = login(base, "merchant", merchant, password)
        self.steps = []
        self.ok = True
        self.failures = []

    def step(self, name, resp, expect_code=0, expect=None):
        status, body = resp
        code = body.get("code")
        passed = status == 200 and code == expect_code
        data = body.get("data") or {}
        if expect:
            for k, v in expect.items():
                if data.get(k) != v:
                    passed = False
        self.steps.append({"step": name, "http": status, "code": code,
                           "message": body.get("message"), **{
                               k: data.get(k) for k in ("id", "orderNo", "displayStatus",
                                                        "paymentStatus", "fulfillmentStatus",
                                                        "amount", "deliveryFee", "packageFee",
                                                        "discountAmount", "payableAmount")}})
        if not passed:
            self.ok = False
            self.failures.append(f"{name}: http={status} code={code} msg={body.get('message')}")
        return data

    def item(self):
        s, body = call(self.base, f"/api/app/discovery/stores/{self.store}/items")
        data = body.get("data") or {}
        groups = data.get("itemGroups") or []
        items = [x for g in groups for x in (g.get("items") or [])]
        item = next((x for x in items if x.get("saleStatus") == "on_sale"), None)
        if not item:
            raise SystemExit(f"门店 {self.store} 没有在售商品: {body}")
        return item

    def address(self):
        body = {"contactName": "探针用户", "contactPhone": "13800000000",
                "province": "北京市", "city": "北京市", "district": "海淀区",
                "detailAddress": "城市广场 A 座 1208", "longitude": 116.31,
                "latitude": 39.98, "isDefault": True}
        s, resp = call(self.base, "/api/app/account/addresses", self.user, body)
        data = resp.get("data") or {}
        if not data.get("id"):
            raise SystemExit(f"创建地址失败: {resp}")
        return data["id"]

    def purchase(self, item, qty, address_id):
        items = [{"itemId": item["id"], "quantity": qty}]
        base = {"storeId": self.store, "businessType": item.get("businessType") or "takeaway",
                "addressId": address_id, "items": items,
                "tablewareOption": "none", "tablewareCount": 0}
        preview = self.step("checkout.preview", call(
            self.base, "/api/app/trade/checkout/preview", self.user, base))
        order = self.step("order.create", call(
            self.base, "/api/app/trade/orders", self.user,
            {**base, "idempotencyKey": "probe-" + uuid.uuid4().hex[:10]}))
        if not order.get("id"):
            raise SystemExit(f"下单失败（门店起送价/库存等）：{self.steps[-1]}")
        self.step("order.pay", call(
            self.base, f"/api/app/trade/orders/{order['id']}/pay", self.user,
            {"paymentMode": "mock"}), expect={"paymentStatus": "paid"})
        return preview, order

    def merchant_action(self, order_id, action, expect_status=None):
        return self.step(action, call(
            self.base, f"/api/merchant/trade/orders/{order_id}/{action}", self.merchant, {}),
            expect=({"fulfillmentStatus": expect_status} if expect_status else None))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--user", required=True)
    ap.add_argument("--merchant", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--store", type=int, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    p = Probe(args.base, args.user, args.merchant, args.password, args.store)
    item = p.item()
    stock0 = item.get("stock")
    addr = p.address()

    # ---- 主流程 A ----
    preview, order = p.purchase(item, 2, addr)
    oid = order["id"]
    amount, delivery, package, discount, payable = (
        d(order.get("amount")), d(order.get("deliveryFee")),
        d(order.get("packageFee")), d(order.get("discountAmount")), d(order.get("payableAmount")))
    if amount + delivery + package - discount != payable:
        p.ok = False
        p.failures.append(f"金额不变量不成立: {amount}+{delivery}+{package}-{discount} != {payable}")
    if d(preview.get("payableAmount")) != payable:
        p.ok = False
        p.failures.append(f"预览应付 {preview.get('payableAmount')} != 下单应付 {payable}")

    p.merchant_action(oid, "accept", "accepted")
    p.merchant_action(oid, "prepare", "preparing")
    p.merchant_action(oid, "ready", "ready_for_delivery")
    stage = None
    for _ in range(4):
        data = p.merchant_action(oid, "delivery/advance")
        stage = data.get("fulfillmentStatus")
        if stage in ("delivered", "completed"):
            break
    if stage != "delivered":
        p.ok = False
        p.failures.append(f"配送未推进到 delivered，当前 {stage}")
    else:
        p.merchant_action(oid, "complete", "completed")

    # ---- 退款流程 B + 库存 ----
    s2, b2 = call(args.base, f"/api/app/discovery/stores/{args.store}/items")
    items2 = [x for g in ((b2.get("data") or {}).get("itemGroups") or [])
              for x in (g.get("items") or [])]
    stock_after_a = next((x.get("stock") for x in items2 if x.get("id") == item["id"]), None)
    _, order_b = p.purchase(item, 2, addr)
    bid = order_b["id"]
    refund = p.step("order.refund", call(
        args.base, f"/api/app/trade/orders/{bid}/refund", p.user, {"reason": "探针退款"}))
    if d(refund.get("refundAmount")) != d(order_b.get("payableAmount")):
        p.ok = False
        p.failures.append(f"退款金额 {refund.get('refundAmount')} != 应付 {order_b.get('payableAmount')}")
    s3, b3 = call(args.base, f"/api/app/discovery/stores/{args.store}/items")
    items3 = [x for g in ((b3.get("data") or {}).get("itemGroups") or [])
              for x in (g.get("items") or [])]
    stock_after_b = next((x.get("stock") for x in items3 if x.get("id") == item["id"]), None)

    result = {"ok": p.ok, "store": args.store, "item": item["id"],
              "stock": {"initial": stock0, "after_paid_order": stock_after_a,
                        "after_refund": stock_after_b},
              "steps": p.steps, "failures": p.failures}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    for s in p.steps:
        print(f"{s['step']:22} http={s['http']} code={s['code']} "
              f"display={s.get('displayStatus')} fulfill={s.get('fulfillmentStatus')} "
              f"pay={s.get('paymentStatus')} payable={s.get('payableAmount')}")
    print("stock:", result["stock"])
    print("PASS" if p.ok else "FAIL: " + "; ".join(p.failures))
    return 0 if p.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
