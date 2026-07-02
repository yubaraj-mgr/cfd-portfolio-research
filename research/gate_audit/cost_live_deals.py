"""Gate audit / cost-calibration: READ-ONLY pull of BlackBull demo deals since
2026-06-28. For each fill, compare executed price vs the tick bid/ask/mid at deal
time -> realized half-spread and slippage-vs-touch. Also dump commissions + swap
actually charged, and compare swap vs SWAP_FRAC_NIGHT model.

READ-ONLY: initialize + history_deals_get + copy_ticks + symbol_info only.
NEVER sends orders. ASCII-only prints.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import MetaTrader5 as mt5
import pandas as pd

ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
OUT = ROOT / "research" / "gate_audit"

if not mt5.initialize():
    print("mt5.initialize failed:", mt5.last_error())
    sys.exit(1)

acct = mt5.account_info()
term = mt5.terminal_info()
print("attached:", acct.server, acct.login, acct.currency, "| trade_mode:", acct.trade_mode)

FROM = datetime(2026, 6, 27, tzinfo=timezone.utc)
TO = datetime(2026, 7, 4, tzinfo=timezone.utc)
deals = mt5.history_deals_get(FROM, TO)
print("deals fetched:", 0 if deals is None else len(deals))

rows = []
for d in deals or []:
    rows.append({
        "ticket": d.ticket, "order": d.order, "position_id": d.position_id,
        "time": datetime.fromtimestamp(d.time, tz=timezone.utc),
        "time_msc": d.time_msc,
        "type": d.type,           # 0 buy, 1 sell, 2 balance...
        "entry": d.entry,         # 0 in, 1 out, 2 inout, 3 out_by
        "symbol": d.symbol, "volume": d.volume, "price": d.price,
        "commission": d.commission, "swap": d.swap, "profit": d.profit,
        "fee": d.fee, "magic": d.magic, "comment": d.comment,
    })
df = pd.DataFrame(rows)
if len(df) == 0:
    print("no deals in window")
    mt5.shutdown()
    sys.exit(0)

# tick-level mid at deal time for trade deals
def tick_at(symbol, t_msc):
    """last tick at or before deal time (ms). Returns (bid, ask) or None."""
    t = datetime.fromtimestamp(t_msc / 1000.0, tz=timezone.utc)
    ticks = mt5.copy_ticks_range(symbol, t - timedelta(minutes=10), t + timedelta(seconds=1),
                                 mt5.COPY_TICKS_INFO)
    if ticks is None or len(ticks) == 0:
        return None
    tk = pd.DataFrame(ticks)
    tk = tk[tk["time_msc"] <= t_msc]
    if len(tk) == 0:
        return None
    last = tk.iloc[-1]
    return float(last["bid"]), float(last["ask"])

trade = df[df["type"].isin([0, 1]) & (df["symbol"] != "")].copy()
half, slip, spr, bid_l, ask_l = [], [], [], [], []
for _, r in trade.iterrows():
    res = tick_at(r["symbol"], r["time_msc"])
    if res is None:
        half.append(None); slip.append(None); spr.append(None)
        bid_l.append(None); ask_l.append(None)
        continue
    bid, ask = res
    mid = 0.5 * (bid + ask)
    if r["type"] == 0:   # BUY executed near ask
        h = r["price"] - mid
        s = r["price"] - ask
    else:                # SELL executed near bid
        h = mid - r["price"]
        s = bid - r["price"]
    half.append(h); slip.append(s); spr.append(ask - bid)
    bid_l.append(bid); ask_l.append(ask)
trade["half_spread_paid"] = half
trade["slip_vs_touch"] = slip
trade["tick_spread"] = spr
trade["bid_at_deal"] = bid_l
trade["ask_at_deal"] = ask_l

df.to_csv(OUT / "live_deals_raw.csv", index=False)
trade.to_csv(OUT / "live_deals_costed.csv", index=False)
print("saved live_deals_raw.csv (%d rows) + live_deals_costed.csv (%d fills)"
      % (len(df), len(trade)))

# summary per symbol
print("\n== realized cost per fill (price units) ==")
g = trade.dropna(subset=["half_spread_paid"]).groupby("symbol")
summ = g.agg(n=("ticket", "size"),
             med_half_spread=("half_spread_paid", "median"),
             med_tick_spread=("tick_spread", "median"),
             med_slip=("slip_vs_touch", "median"),
             max_slip=("slip_vs_touch", "max"),
             comm_per_lot=("commission", lambda s: s.abs().sum()),
             vol=("volume", "sum"))
summ["comm_per_lot"] = summ["comm_per_lot"] / summ["vol"]
pd.set_option("display.width", 220)
pd.set_option("display.float_format", lambda v: f"{v:.6f}")
print(summ.to_string())

# swap actually charged (on OUT deals) + open positions
print("\n== swap charged on closed positions (OUT deals with swap != 0) ==")
outs = df[(df["entry"] == 1) & (df["swap"] != 0)]
print(outs[["time", "symbol", "volume", "swap", "profit", "position_id"]].to_string(index=False)
      if len(outs) else "(none)")

print("\n== swap accrued on OPEN positions ==")
poss = mt5.positions_get()
prow = []
for p in poss or []:
    prow.append({"symbol": p.symbol, "type": p.type, "volume": p.volume,
                 "price_open": p.price_open,
                 "time": datetime.fromtimestamp(p.time, tz=timezone.utc),
                 "swap": p.swap, "profit": p.profit, "magic": p.magic})
pdf = pd.DataFrame(prow)
if len(pdf):
    print(pdf.to_string(index=False))
    pdf.to_csv(OUT / "live_positions_snapshot.csv", index=False)
else:
    print("(no open positions)")

# symbol specs for the traded set (point, contract, current swap rates + mode)
print("\n== symbol specs (traded symbols) ==")
srow = []
for s in sorted(set(trade["symbol"])):
    si = mt5.symbol_info(s)
    if si is None:
        continue
    srow.append({"symbol": s, "point": si.point, "digits": si.digits,
                 "contract": si.trade_contract_size,
                 "swap_mode": si.swap_mode, "swap_long": si.swap_long,
                 "swap_short": si.swap_short,
                 "spread_now_pts": si.spread,
                 "tick_value": si.trade_tick_value, "tick_size": si.trade_tick_size})
sdf = pd.DataFrame(srow)
print(sdf.to_string(index=False))
sdf.to_csv(OUT / "live_symbol_specs.csv", index=False)

mt5.shutdown()
print("\ndone (read-only, no orders sent)")
