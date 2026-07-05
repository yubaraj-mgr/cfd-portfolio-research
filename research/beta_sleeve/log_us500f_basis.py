"""US500.f BASIS LOGGER — beta-sleeve gate (2026-07-04, hunt queue item 5).

The beta sleeve (0.1-0.25x constant US500 exposure) is a POLICY decision, gated on
one measurement: does the futures-CFD variant's price basis drift against a long
position the way CFD commodity "carry" did (the corn decode: synthetic price drift
eats the swap saving)? Decode rule: log BOTH the cash CFD and the futures CFD daily;
across one full quarterly roll the .f basis path + swap difference tells us the TRUE
per-night cost of each vehicle.

Single-shot script: attaches to the running BB MT5 terminal, discovers every S&P /
Nasdaq symbol variant, appends one row per symbol to basis_log.csv, exits. Meant to
be run once per day by the "US500f_BasisLogger" Windows Scheduled Task (registered
2026-07-04; remove with: schtasks /Delete /TN US500f_BasisLogger /F).

READ-ONLY with respect to trading: no orders, no position changes.
Run: PYTHONUTF8=1 python research/beta_sleeve/log_us500f_basis.py
"""
import csv
import datetime as dt
import pathlib
import sys

import MetaTrader5 as mt5

OUT = pathlib.Path(__file__).resolve().parent / "basis_log.csv"
PATTERNS = ["*US500*", "*SP500*", "*SPX*", "*NAS100*", "*USTEC*", "*NDX*", "*US100*"]
FIELDS = ["utc", "tick_time", "symbol", "path", "bid", "ask", "spread_pts",
          "swap_long", "swap_short", "swap_mode", "roll3day", "trade_mode"]


def main():
    if not mt5.initialize():
        print(f"MT5 initialize FAILED: {mt5.last_error()}")
        return 1
    acct = mt5.account_info()
    print(f"attached: {acct.server} #{acct.login} (demo={acct.trade_mode == 0})")

    seen, rows = set(), []
    for pat in PATTERNS:
        for s in (mt5.symbols_get(pat) or ()):
            if s.name in seen:
                continue
            seen.add(s.name)
            mt5.symbol_select(s.name, True)
            info = mt5.symbol_info(s.name)
            tick = mt5.symbol_info_tick(s.name)
            if info is None or tick is None:
                continue
            rows.append({
                "utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "tick_time": dt.datetime.fromtimestamp(tick.time, dt.timezone.utc).isoformat(timespec="seconds"),
                "symbol": s.name, "path": info.path,
                "bid": tick.bid, "ask": tick.ask,
                "spread_pts": info.spread,
                "swap_long": info.swap_long, "swap_short": info.swap_short,
                "swap_mode": info.swap_mode, "roll3day": info.swap_rollover3days,
                "trade_mode": info.trade_mode,
            })
    mt5.shutdown()

    new = not OUT.exists()
    with OUT.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerows(rows)

    print(f"logged {len(rows)} symbols -> {OUT.name}")
    for r in rows:
        print(f"  {r['symbol']:<12} bid {r['bid']:<10} swapL {r['swap_long']:<8} "
              f"swapS {r['swap_short']:<8} path {r['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
