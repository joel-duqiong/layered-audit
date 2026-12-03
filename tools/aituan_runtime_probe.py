"""aituan 运行时证伪探针（demo/H2 档）。

验证「文档声明的状态域」与「接口实际接受的状态域」是否一致：
  · merchant_store.status：文档 open/closed/paused/offline
  · catalog_item.status：文档 draft/on_sale/off_sale/sold_out

判定（确定性）：
  文档值被接口拒绝 → declared_not_implemented（或文档陈旧，需产品确认口径）
  文档值被接口接受 → accepted
  非文档值被接受 → undocumented_accept（代码超出文档）

用法：
  python3 tools/aituan_runtime_probe.py --base http://127.0.0.1:18080 \
      --admin demo_admin --merchant demo_merchant --password 123456 \
      --out /tmp/aituan-probes.json
退出码 0 = 所有观测与预期一致（漂移被复现）；1 = 观测不符。
"""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request

def call(base: str, path: str, token: str | None = None, body: dict | None = None):
    req = urllib.request.Request(base + path, method="POST" if body is not None else "GET")
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data, timeout=10) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}


def login(base: str, kind: str, account: str, password: str) -> str:
    s, d = call(base, f"/api/open/auth/{kind}/login/password",
                body={"account": account, "password": password})
    token = (d.get("data") or {}).get("token")
    if s != 200 or not token:
        raise SystemExit(f"登录失败 {kind}/{account}: {s} {d}")
    return token


def probe_status(base, token, path, value):
    s, d = call(base, path, token, {"status": value})
    return {"http": s, "code": d.get("code"), "message": d.get("message"),
            "status": (d.get("data") or {}).get("status")}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--admin", required=True)
    ap.add_argument("--merchant", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    admin = login(args.base, "admin", args.admin, args.password)
    merchant = login(args.base, "merchant", args.merchant, args.password)
    _, stores = call(args.base, "/api/admin/stores?page=1&pageSize=20", admin)
    store_id = (stores.get("data") or {}).get("list", [{}])[0].get("storeId")
    _, items = call(args.base, "/api/merchant/catalog/items", merchant)
    item = (items.get("data") or [{}])[0]
    item_id = item.get("itemId") or item.get("id")

    result = {"base": args.base, "store_id": store_id, "item_id": item_id, "probes": {}}
    expected = {
        "store:paused": "reject", "store:offline": "reject", "store:closed": "accept",
        "item:draft": "reject", "item:sold_out": "reject",
        "item:on_sale": "accept", "item:off_sale": "accept",
    }
    for key, value in (("store:paused", "paused"), ("store:offline", "offline"),
                       ("store:closed", "closed")):
        r = probe_status(args.base, admin, f"/api/admin/stores/{store_id}/status", value)
        r["expect"] = expected[key]
        r["observed"] = "accept" if r["code"] == 0 else "reject"
        result["probes"][key] = r
    for key, value in (("item:draft", "draft"), ("item:sold_out", "sold_out"),
                       ("item:on_sale", "on_sale"), ("item:off_sale", "off_sale")):
        r = probe_status(args.base, merchant,
                         f"/api/merchant/catalog/items/{item_id}/status", value)
        r["expect"] = expected[key]
        r["observed"] = "accept" if r["code"] == 0 else "reject"
        result["probes"][key] = r

    mismatched = {k: v for k, v in result["probes"].items() if v["observed"] != v["expect"]}
    result["ok"] = not mismatched
    result["mismatched"] = sorted(mismatched)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    for k, v in result["probes"].items():
        print(f"{k:14} {v['observed']:6} (expect {v['expect']}) "
              f"code={v['code']} msg={v['message']}")
    print(f"{'ALL MATCH' if result['ok'] else 'MISMATCH: ' + ', '.join(result['mismatched'])}"
          f" -> {args.out}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
