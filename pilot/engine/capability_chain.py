"""业务能力链：自上而下（API→Controller→Service→Repository→表）与自下而上双向合成。

每一跳挂上 cell_mission 合成的使命，末端落到表/实体字段。
前端调用点按 API 路径在源码里定位（只读，不猜）。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def build(net: dict[str, Any], missions: dict[str, dict],
          frontend: list[Path]) -> dict[str, Any]:
    edges = net.get("edges") or []
    nodes = net.get("nodes") or {}
    if isinstance(nodes, list):
        nodes = {n.get("key") or n.get("unit_key"): n for n in nodes}

    out: dict[str, list[dict]] = {}
    for e in edges:
        out.setdefault(e["from"], []).append(e)

    def label(k: str) -> str:
        m = missions.get(k)
        if m and m.get("statement"):
            return m["statement"]
        return k.rsplit(".", 1)[-1]

    def walk(k: str, depth: int, seen: set[str]) -> list[dict]:
        if depth > 6 or k in seen:
            return []
        seen = seen | {k}
        node = nodes.get(k) or {}
        hop = {"cell": k, "kind": node.get("type") or node.get("kind"),
               "mission": label(k)}
        kids = []
        for e in out.get(k, []):
            if e["type"] in ("CALLS", "READS", "WRITES", "DERIVES"):
                kids.extend(walk(e["to"], depth + 1, seen))
        if kids:
            hop["calls"] = kids
        return [hop]

    entries = [k for k, v in nodes.items()
               if (v.get("type") or v.get("kind")) == "HTTP_ENTRY"]
    chains = []
    for k in sorted(entries):
        node = nodes[k]
        ep = node.get("endpoint") or ""
        fe = []
        if ep:
            path = ep.split(" ", 1)[-1]
            for f in frontend:
                try:
                    txt = f.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for i, line in enumerate(txt.splitlines(), 1):
                    if path and path in line:
                        fe.append({"file": f.name, "line": i, "text": line.strip()[:100]})
        chains.append({"entry": k, "endpoint": ep,
                       "frontend_calls": fe[:4], "tree": walk(k, 0, set())})

    tables = sorted({e["to"] for e in edges if e["type"] in ("READS", "WRITES")})
    return {"schema_version": 1, "engine": "capability_chain",
            "counts": {"entries": len(entries), "chains": len(chains),
                       "with_frontend": sum(1 for c in chains if c["frontend_calls"]),
                       "tables_touched": len(tables)},
            "chains": chains, "tables": tables}


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--net", type=Path, required=True)
    ap.add_argument("--missions", type=Path, required=True)
    ap.add_argument("--frontend", type=Path, nargs="*", default=[])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    net = json.loads(a.net.read_text(encoding="utf-8"))
    ms = {m["unit_key"]: m for m in json.loads(a.missions.read_text(encoding="utf-8"))["missions"]}
    rep = build(net, ms, a.frontend)
    a.out.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(rep["counts"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())