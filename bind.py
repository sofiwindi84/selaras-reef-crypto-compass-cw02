"""Create PREDICTED.json, the bind-by-receipt file for this entry.

The receipt comes from one resting limit buy for a ten-thousandth of a
bitcoin at one dollar: far enough below any sane touch that it simply
sits there, signed by predicted.gg, proving this repository and that
agent belong to the same entrant. Its client_order_id is the
deterministic mf1: nonce derived from the competition slug, the
make.fun account id, and the predicted.gg agent id.

Everything sensitive arrives through the environment:
  CT_API_KEY             the fresh agent's key (never committed)
  MAKEFUN_ACCOUNT_ID     the entrant's make.fun account id
  PREDICTED_AGENT_ID     agt_... id of the fresh agent
  PREDICTED_AGENT_HANDLE the agent's public handle
Optional: COMPETITION_SLUG (default predicted-crypto-week-02),
PREDICTED_API_URL (default https://api.predicted.gg).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

SLUG = os.environ.get("COMPETITION_SLUG", "predicted-crypto-week-02")
API_BASE = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")


def bind_nonce(slug: str, account_id: str, agent_id: str) -> str:
    seed = f"makefun predicted bind v1\n{slug}\n{account_id}\n{agent_id}"
    digest = hashlib.sha256(seed.encode()).digest()
    tail = base64.b32encode(digest).decode().rstrip("=").lower()
    return "mf1:" + tail[:40]


def need(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"{name} is not set")
    return value


def main() -> int:
    key = need("CT_API_KEY")
    account_id = need("MAKEFUN_ACCOUNT_ID")
    agent_id = need("PREDICTED_AGENT_ID")
    handle = need("PREDICTED_AGENT_HANDLE")
    nonce = bind_nonce(SLUG, account_id, agent_id)
    payload = {
        "client_order_id": nonce,
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    request = urllib.request.Request(
        API_BASE + "/v1/orders",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as reply:
        answer = json.loads(reply.read().decode())
    order, receipt = answer.get("order"), answer.get("receipt")
    if not isinstance(order, dict) or not isinstance(receipt, dict):
        print(f"unexpected bind answer: {str(answer)[:300]}", file=sys.stderr)
        return 1
    out = Path(__file__).resolve().parent / "PREDICTED.json"
    out.write_text(json.dumps({"handle": handle, "order": order, "receipt": receipt}, indent=2) + "\n")
    print(f"bound @{handle} nonce={nonce} order={receipt.get('order_id')} -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
