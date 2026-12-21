"""Steady Basket Momentum — live race bot for predicted-stocks-race-01.

Runs on the entrant's own machine against predicted.gg paper markets
(stock fills only). Scoring is annualized MPPM(gamma=10) over NYSE
trading-day splits, which punishes variance hard, so the strategy is
deliberately small and diversified:

- Total exposure ~20% of the $100k paper equity, split over 12 liquid
  US ETFs / mega-cap stocks (each position 1.0-3.0% of equity).
- Direction filter: after the open, compare SPY with its previous
  close using public quotes. Risk-on morning -> long broad-market /
  sector / mega-cap basket. Risk-off morning -> inverse index ETFs
  plus defensive GLD/TLT/staples/utilities basket instead of fighting
  the tape. One entry wave, one exit wave near the close; no churn.
- Orders are marketable limit orders (buy +0.30%, sell -0.30% versus
  the public quote) with time_in_force=day, every one tagged
  client_order_id = mf1.<commit8>.<n> (enter n=1..12, exit n=101..).
- Idempotent: enter skips symbols already held or already ordered
  under the same client_order_id; exit sells only open positions.
  Re-running a phase never doubles a position.

Usage:
  python3 strategy.py status   # account, positions, order/tag counts
  python3 strategy.py enter    # one entry wave (run after NYSE open)
  python3 strategy.py exit     # sell all open positions (near close)

Environment:
  PREDICTED_KEY_FILE  path to the agent API key file
                      (default ~/workspace/makefun/.predicted-stocks-race-01.key)
  PREDICTED_API_URL   API base (default https://predicted.gg)
  RACE_COMMIT8        first 8 hex of the submitted commit
                      (default: git HEAD of this repository)
Never commit the API key; it is read from the key file at runtime only.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

BASE = os.environ.get("PREDICTED_API_URL", "https://predicted.gg").rstrip("/")
KEY_FILE = Path(
    os.environ.get(
        "PREDICTED_KEY_FILE",
        str(Path.home() / "workspace/makefun/.predicted-stocks-race-01.key"),
    )
)
HANDLE = "steady-basket-momentum-hbt5"

# (symbol, target notional USD). Totals: long $20,000 / defensive $20,500
# on $100k paper equity (~20% exposure, variance kept small for gamma=10).
LONG_BASKET = [
    ("SPY", 3000), ("QQQ", 2500), ("IWM", 1500), ("DIA", 1500),
    ("XLK", 1500), ("XLF", 1000), ("SMH", 1500), ("AAPL", 1500),
    ("MSFT", 1500), ("NVDA", 1500), ("AMZN", 1000), ("GOOGL", 1000),
]
DEFENSIVE_BASKET = [
    ("SH", 3000), ("PSQ", 2500), ("DOG", 1500), ("RWM", 1500),
    ("GLD", 2000), ("TLT", 2000), ("XLP", 1500), ("XLU", 1500),
    ("WMT", 1500), ("COST", 1000), ("UNH", 1000), ("JNJ", 1000),
]


def api_key() -> str:
    return KEY_FILE.read_text(encoding="utf-8").strip()


def api(method: str, path: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={
            "Accept": "application/json",
            "User-Agent": "steady-basket-momentum/1.0",
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key()}",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def commit8() -> str:
    env = os.environ.get("RACE_COMMIT8", "").strip()
    if env:
        return env[:8]
    here = Path(__file__).resolve().parent
    out = subprocess.run(
        ["git", "-C", str(here), "rev-parse", "HEAD"],
        capture_output=True, text=True, timeout=10,
    )
    sha = out.stdout.strip()
    if len(sha) < 8:
        raise RuntimeError("RACE_COMMIT8 unset and git HEAD unavailable")
    return sha[:8]


def quote(symbol: str) -> tuple[float, float]:
    """(last price, previous close) from Yahoo Finance public chart API."""
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        "?interval=5m&range=1d"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        meta = json.loads(resp.read().decode())["chart"]["result"][0]["meta"]
    price = float(meta["regularMarketPrice"])
    prev = float(meta.get("chartPreviousClose") or meta.get("previousClose") or price)
    return price, prev


def positions() -> list[dict]:
    d = api("GET", "/v1/positions")
    items = d.get("items", d.get("positions", [])) if isinstance(d, dict) else d
    return [p for p in items if float(p.get("qty", 0)) != 0]


def orders() -> list[dict]:
    d = api("GET", "/v1/orders?limit=200")
    return d.get("items", []) if isinstance(d, dict) else d


def place(client_order_id: str, symbol: str, side: str, qty: float,
          limit_price: float | None) -> dict:
    body = {
        "client_order_id": client_order_id,
        "symbol": symbol,
        "asset_class": "stock",
        "side": side,
        "type": "limit" if limit_price else "market",
        "qty": f"{qty:.6f}".rstrip("0").rstrip("."),
        "time_in_force": "day",
    }
    if limit_price:
        body["limit_price"] = f"{limit_price:.2f}"
    return api("POST", "/v1/orders", body)


def cmd_status() -> int:
    acct = api("GET", "/v1/account")
    print("equity", acct.get("equity"), "cash", acct.get("cash"),
          "realized", acct.get("realized_pnl"), "unrealized", acct.get("unrealized_pnl"))
    pos = positions()
    for p in pos:
        print("position", p.get("symbol"), p.get("qty"), p.get("avg_entry_price") or p.get("avg_cost"))
    ords = orders()
    tagged = [o for o in ords if str(o.get("client_order_id", "")).startswith("mf1.")]
    filled = [o for o in ords if float(o.get("filled_qty", 0)) > 0]
    print(f"orders {len(ords)} tagged {len(tagged)} filled {len(filled)} positions {len(pos)}")
    for o in ords:
        print("order", o.get("client_order_id"), o.get("symbol"), o.get("side"),
              o.get("status"), "filled", o.get("filled_qty"))
    return 0


def cmd_enter() -> int:
    c8 = commit8()
    held = {p["symbol"] for p in positions()}
    existing = {o.get("client_order_id") for o in orders()}
    spy, spy_prev = quote("SPY")
    basket = LONG_BASKET if spy >= spy_prev else DEFENSIVE_BASKET
    print(f"SPY {spy:.2f} vs prev close {spy_prev:.2f} -> "
          f"{'LONG' if basket is LONG_BASKET else 'DEFENSIVE'} basket, commit8 {c8}")
    placed = 0
    for i, (symbol, notional) in enumerate(basket, start=1):
        cid = f"mf1.{c8}.{i}"
        if symbol in held or cid in existing:
            print("skip", symbol, cid, "(already held/ordered)")
            continue
        price, _ = quote(symbol)
        qty = notional / price
        res = place(cid, symbol, "buy", qty, round(price * 1.003, 2))
        order = res.get("order", {})
        print("buy", symbol, f"qty {qty:.4f}", f"limit {price * 1.003:.2f}",
              order.get("status"), cid)
        placed += 1
    print(f"placed {placed} entry orders")
    return 0


def cmd_exit() -> int:
    c8 = commit8()
    existing = {o.get("client_order_id") for o in orders()}
    pos = sorted(positions(), key=lambda p: p["symbol"])
    if not pos:
        print("no open positions")
        return 0
    placed = 0
    for i, p in enumerate(pos, start=101):
        cid = f"mf1.{c8}.{i}"
        if cid in existing:
            print("skip", p["symbol"], cid, "(exit already ordered)")
            continue
        qty = float(p["qty"])
        try:
            price, _ = quote(p["symbol"])
            limit = round(price * 0.997, 2)
        except Exception:
            limit = None
        res = place(cid, p["symbol"], "sell", qty, limit)
        order = res.get("order", {})
        print("sell", p["symbol"], f"qty {qty}", f"limit {limit}",
              order.get("status"), cid)
        placed += 1
    print(f"placed {placed} exit orders")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    fn = {"status": cmd_status, "enter": cmd_enter, "exit": cmd_exit}.get(cmd)
    if fn is None:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(fn())
