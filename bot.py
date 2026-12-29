"""Selaras Reef Crypto Compass: a small, steady spot-crypto race bot.

Idea in one breath: the week is scored by MPPM(gamma=10), which punishes
variance far more than it rewards raw return, so this bot keeps only a
reef-sized slice of the paper account in the market. Four liquid spot
coins share a gross budget near one eighth of equity. Each coin earns
its slice from an hourly "tide" reading -- how far the fast average has
drifted from the slow one, measured in units of the coin's own recent
hourly volatility -- squashed so no single reading can demand full size.

Positions are built in modest tranches, trimmed when they drift well
past target, halved after a good week is banked, and flattened if the
account slips through a hard floor. Every race order carries the tag
mf1.<commit8>.<n> with n persisted across restarts, so the tape always
points back at the submitted commit.

Live trading happens here, on the entrant's machine, against
predicted.gg paper markets. Prices come from Kraken's public hourly
candles because predicted.gg serves no quotes of its own. The API key
arrives through the environment and is never written to disk by this
file; the small JSON state file holds only counters and guard flags.
"""

from __future__ import annotations

import json
import math
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API_BASE = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
KRAKEN_OHLC = "https://api.kraken.com/0/public/OHLC"

# symbol -> (kraken pair, floor)  Every coin keeps a small floor slice
# of its cap so the reef is never empty; core coins keep a larger one.
# Six names spread the same budget thinner, which is exactly what a
# variance-hating score wants, and small tranches build the position
# gradually instead of paying one heroic print.
UNIVERSE = {
    "BTC-USD": ("XBTUSD", 0.30),
    "ETH-USD": ("ETHUSD", 0.30),
    "SOL-USD": ("SOLUSD", 0.12),
    "XRP-USD": ("XRPUSD", 0.12),
    "LINK-USD": ("LINKUSD", 0.12),
    "AVAX-USD": ("AVAXUSD", 0.12),
}

GROSS_BUDGET = 0.14           # share of equity, all coins together
PER_COIN_CAP = 0.032          # share of equity, one coin at most
TRANCHE_USD = 220.0           # one build-up step
TRIM_BAND_USD = 950.0         # drift past target that triggers a trim
MIN_ORDER_USD = 90.0          # ignore dust-sized adjustments
BANK_TRIGGER = 100_900.0      # equity where risk is halved to lock gains
FLOOR_EQUITY = 98_600.0       # equity where everything is flattened
BUILD_PAUSE_SEC = 75          # spacing while tranches are still landing
CRUISE_PAUSE_SEC = 600        # spacing once targets are reached


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(message: str) -> None:
    print(f"[{stamp()}] {message}", flush=True)


class Venue:
    """Thin predicted.gg client: JSON in, JSON out, key from the env."""

    def __init__(self, api_key: str) -> None:
        self._key = api_key

    def call(self, method: str, path: str, payload: dict | None = None) -> dict:
        # The venue drops connections now and then. Retrying is safe:
        # reads change nothing, and an order resend carries the same
        # client_order_id, which the venue answers with the first order.
        body = None if payload is None else json.dumps(payload).encode()
        last_error: Exception | None = None
        for attempt in range(4):
            request = urllib.request.Request(
                API_BASE + path,
                data=body,
                method=method,
                headers={
                    "Authorization": f"Bearer {self._key}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=30) as reply:
                    return json.loads(reply.read().decode())
            except urllib.error.HTTPError as err:
                detail = err.read().decode(errors="replace")[:300]
                raise RuntimeError(f"{method} {path} -> HTTP {err.code}: {detail}") from err
            except Exception as err:  # dropped socket, incomplete read, timeout
                last_error = err
                log(f"venue call {method} {path} attempt {attempt + 1} dropped: {err}")
                time.sleep(2 + attempt * 2)
        raise RuntimeError(f"{method} {path} unreachable: {last_error}")

    def account(self) -> dict:
        return self.call("GET", "/v1/account")

    def positions(self) -> dict[str, dict]:
        doc = self.call("GET", "/v1/positions")
        rows = doc.get("items") or doc.get("positions") or []
        return {str(row["symbol"]): row for row in rows}

    def order(self, payload: dict) -> dict:
        return self.call("POST", "/v1/orders", payload)


def kraken_closes(pair: str) -> list[float]:
    url = f"{KRAKEN_OHLC}?pair={pair}&interval=60"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as reply:
        doc = json.loads(reply.read().decode())
    if doc.get("error"):
        raise RuntimeError(f"kraken {pair}: {doc['error']}")
    series = next(iter(doc["result"].values()))
    # Kraken rows: [time, open, high, low, close, vwap, volume, count]
    return [float(row[4]) for row in series]


def ema(values: list[float], span: int) -> float:
    weight = 2.0 / (span + 1.0)
    acc = values[0]
    for value in values[1:]:
        acc = weight * value + (1.0 - weight) * acc
    return acc


def tide_score(closes: list[float]) -> float:
    """Trend strength in volatility units, squashed into (-1, 1)."""
    if len(closes) < 60:
        return 0.0
    window = closes[-96:]
    fast = ema(window, 12)
    slow = ema(window, 48)
    drift = (fast - slow) / slow
    hourly = [math.log(b / a) for a, b in zip(window[-49:], window[-48:])]
    vol = statistics.pstdev(hourly) if len(hourly) > 2 else 0.0
    if vol <= 0:
        return 0.0
    # A drift of about two hourly sigmas is a strong tide, not a storm.
    return math.tanh(drift / (2.0 * vol))


def target_usd(symbol: str, score: float, equity: float, risk_scale: float) -> float:
    _, floor = UNIVERSE[symbol]
    appetite = floor + (1.0 - floor) * max(0.0, score)
    return equity * PER_COIN_CAP * appetite * risk_scale


class Compass:
    def __init__(self, venue: Venue, commit8: str, state_path: Path) -> None:
        self.venue = venue
        self.commit8 = commit8
        self.state_path = state_path
        self.state = self._load()

    def _load(self) -> dict:
        if self.state_path.is_file():
            try:
                return json.loads(self.state_path.read_text())
            except json.JSONDecodeError:
                pass
        return {"seq": 0, "fills": 0, "banked": False, "flattened": False}

    def _save(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(self.state, indent=2) + "\n")

    def _tagged(self) -> str:
        self.state["seq"] += 1
        return f"mf1.{self.commit8}.{self.state['seq']}"

    def _send(self, payload: dict, why: str) -> bool:
        payload["client_order_id"] = self._tagged()
        self._save()
        try:
            answer = self.venue.order(payload)
        except RuntimeError as err:
            log(f"order refused ({why}): {err}")
            return False
        order = answer.get("order") or {}
        filled = float(order.get("filled_qty") or 0)
        status = order.get("status", "?")
        # Market orders answer "accepted" with filled_qty 0 and fill a
        # moment later, so count accepted race orders here and let the
        # positions read on the next cycle prove the fills landed.
        if status in ("accepted", "filled", "partially_filled"):
            self.state["fills"] += 1
            self._save()
        log(
            f"{payload['side']} {payload['symbol']} {why} "
            f"tag={payload['client_order_id']} status={status} "
            f"filled_qty={filled} accepted_total={self.state['fills']}"
        )
        return status in ("accepted", "filled", "partially_filled")

    def cycle(self) -> bool:
        """One pass. Returns True while positions are still building."""
        account = self.venue.account()
        equity = float(account.get("equity") or 0)
        if equity <= 0:
            raise RuntimeError(f"equity unreadable: {account!r:.200}")
        held = self.venue.positions()
        log(f"equity={equity:.2f} positions={sorted(held)} fills={self.state['fills']}")

        if equity <= FLOOR_EQUITY and not self.state["flattened"]:
            log("floor touched: flattening every coin and standing down")
            for symbol, row in held.items():
                qty = float(row.get("qty") or 0)
                if symbol in UNIVERSE and qty > 0:
                    self._send(
                        {"symbol": symbol, "asset_class": "crypto", "side": "sell",
                         "type": "market", "qty": f"{qty:.8f}", "time_in_force": "gtc"},
                        "floor-flatten",
                    )
            self.state["flattened"] = True
            self._save()
            return False
        if self.state["flattened"]:
            return False

        if equity >= BANK_TRIGGER and not self.state["banked"]:
            self.state["banked"] = True
            self._save()
            log("good week banked: halving every target from here")
        risk_scale = 0.5 if self.state["banked"] else 1.0

        building = False
        gross_target = 0.0
        plans: list[tuple[str, float, float, float]] = []
        for symbol, (pair, _core) in UNIVERSE.items():
            closes = kraken_closes(pair)
            price = closes[-1]
            score = tide_score(closes)
            want = target_usd(symbol, score, equity, risk_scale)
            gross_target += want
            row = held.get(symbol) or {}
            qty = float(row.get("qty") or 0)
            mark = float(row.get("mark_price") or price)
            plans.append((symbol, want, qty * mark, qty))
            log(f"{symbol} price={price:.4f} tide={score:+.3f} "
                f"target=${want:.0f} held=${qty * mark:.0f}")
        if gross_target > equity * GROSS_BUDGET:
            shrink = equity * GROSS_BUDGET / gross_target
            plans = [(s, w * shrink, h, q) for s, w, h, q in plans]

        for symbol, want, have, qty in plans:
            gap = want - have
            if gap >= MIN_ORDER_USD:
                step = min(TRANCHE_USD, gap)
                if step >= MIN_ORDER_USD:
                    building = True
                    self._send(
                        {"symbol": symbol, "asset_class": "crypto", "side": "buy",
                         "type": "market", "notional": f"{step:.2f}",
                         "time_in_force": "gtc"},
                        f"tranche toward ${want:.0f}",
                    )
            elif gap <= -TRIM_BAND_USD and qty > 0:
                sell_value = min(have - want, have)
                sell_qty = qty * (sell_value / have) if have > 0 else 0
                if sell_qty > 0:
                    self._send(
                        {"symbol": symbol, "asset_class": "crypto", "side": "sell",
                         "type": "market", "qty": f"{sell_qty:.8f}",
                         "time_in_force": "gtc"},
                        f"trim toward ${want:.0f}",
                    )
        return building


def main() -> int:
    api_key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = (os.environ.get("COMMIT8") or os.environ.get("RACE_COMMIT8") or "").strip().lower()
    if not api_key:
        print("CT_API_KEY is not set", file=sys.stderr)
        return 2
    if len(commit8) != 8 or any(c not in "0123456789abcdef" for c in commit8):
        print("COMMIT8 must be the first 8 hex chars of the submitted commit", file=sys.stderr)
        return 2
    state_path = Path(os.environ.get("BOT_STATE", "bot-state.json"))
    compass = Compass(Venue(api_key), commit8, state_path)
    log(f"Selaras Reef Crypto Compass awake, commit8={commit8}, "
        f"seq={compass.state['seq']}, fills={compass.state['fills']}")
    once = os.environ.get("ONCE") == "1"
    while True:
        try:
            building = compass.cycle()
        except Exception as err:  # keep the week alive through hiccups
            log(f"cycle error: {err}")
            building = True  # retry on the short pause, not the cruise one
        if once:
            return 0
        time.sleep(BUILD_PAUSE_SEC if building else CRUISE_PAUSE_SEC)


if __name__ == "__main__":
    raise SystemExit(main())
