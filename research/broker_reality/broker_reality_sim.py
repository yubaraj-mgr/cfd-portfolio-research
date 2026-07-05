"""BROKER-REALITY equity sim for MINI v5 (2026-07-04).

The frozen v5 numbers come from pbf.portfolio_equity with CONTINUOUS lots and NO
size ceiling: every trade risks exactly risk_pct% of entry equity, forever. A real
broker quantizes and caps. This sim re-runs the frozen v5 book ($12K, both eras)
with the LIVE engine's exact sizing semantics (src/execution/sizing.py lot_by_risk)
and the REAL BlackBull volume limits pulled from the live terminal 2026-07-04:

  symbol    vol_min  step  vol_max  usd/price-unit/lot
  XAUUSD      0.01   0.01     50        100
  EURUSD      0.01   0.01    150    100,000
  USDJPY      0.01   0.01    150        619.41
  AUDJPY      0.01   0.01    100        619.41
  GBPJPY      0.01   0.01    100        619.41
  US500       0.10   0.10    500          1.00

Three realism effects:
  1. SKIP below min lot (live rule: never force up to min — tested, doubles gold DD).
  2. Round to NEAREST volume step (live rule; slightly over/under-risks small lots).
  3. Cap at vol_max per order -> compounding saturates; growth turns linear.

Reconcile gate: with quantization off (min=0, step->continuous, max=inf) this sim
must reproduce the frozen fantasy numbers exactly (ROOT final ~$11.77M, DEEP ~$12.58M).

JPY conversion note: usd-per-point uses TODAY's tick values applied to all history
(same convention as the swap/cost stack). Run: PYTHONUTF8=1 python research/broker_reality/broker_reality_sim.py
"""
import math
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

# ── v5 book (mirrors research/mini_v5/mini_v5_report.py, + stop_dist kept) ─────
TIER1 = ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim", "USDJPY_Long",
         "US500_ORB_Long", "AUDJPY_Long", "EURUSD_MR_DipFade_Long"]
RISK_OVERRIDE = {"EURUSD_MR_DipFade_Long": 0.5}
NEW_RISK = 0.3
COLS = ["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct", "stop_dist"]

# live BlackBull specs (terminal query 2026-07-04): vol_min, vol_step, vol_max, usd/unit/lot
SPECS = {
    "XAUUSD.a": (0.01, 0.01, 50.0, 100.0),
    "EURUSD.a": (0.01, 0.01, 150.0, 100000.0),
    "USDJPY.a": (0.01, 0.01, 150.0, 619.41),
    "AUDJPY.a": (0.01, 0.01, 100.0, 619.41),
    "GBPJPY.a": (0.01, 0.01, 100.0, 619.41),
    "US500.a":  (0.10, 0.10, 500.0, 1.0),
}


def build_book(book_path):
    st = pd.DataFrame(pbf.apply_costs(pbf.build_structure_trades()))
    st = st[pd.notna(st["r_net"])].copy()
    st["risk_pct"] = NEW_RISK
    book = pd.read_csv(book_path)
    book = book[book.module.isin(TIER1)].copy()
    book["risk_pct"] = book["module"].map({**MODULE_RISK_PCT, **RISK_OVERRIDE}).fillna(1.0)
    d = pd.concat([book[COLS], st[COLS]], ignore_index=True)
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    return d.sort_values("exit_dt").reset_index(drop=True)


def sim(d, initial=12000.0, broker_real=True):
    """portfolio_equity event mechanics + lot_by_risk sizing semantics."""
    rec = d.reset_index(drop=True)
    events = []
    for i, row in rec.iterrows():
        events.append((row["entry_dt"], 0, i))
        events.append((row["exit_dt"], 1, i))
    events.sort(key=lambda x: (x[0], x[1]))

    equity = initial
    entry_eq = {}
    skips = {}
    caps = {}
    first_cap = {}
    curve = []
    for dt, etype, i in events:
        t = rec.loc[i]
        if etype == 0:
            entry_eq[i] = equity
            continue
        eq0 = entry_eq.pop(i, equity)
        risk_money = eq0 * float(t.risk_pct) / 100.0
        if broker_real:
            vmin, vstep, vmax, uppl = SPECS[t.symbol]
            risk_per_lot = float(t.stop_dist) * uppl
            raw = risk_money / risk_per_lot
            if raw < vmin:                       # live rule: SKIP, never force up
                skips[t.module] = skips.get(t.module, 0) + 1
                continue
            lot = math.floor(raw / vstep + 0.5) * vstep
            if raw > vmax:
                caps[t.module] = caps.get(t.module, 0) + 1
                first_cap.setdefault(t.module, (dt, eq0))
            lot = min(lot, vmax)
            lot = max(lot, vmin)
            risk_real = lot * risk_per_lot
        else:
            risk_real = risk_money
        equity += risk_real * float(t.r_net)
        curve.append((dt, equity))
    eq = pd.DataFrame(curve, columns=["dt", "equity"])
    ev = eq.equity.values
    peak = np.maximum.accumulate(ev)
    dd = float(((ev - peak) / peak).min() * 100)
    yrs = (d.exit_dt.max() - d.entry_dt.min()).days / 365.25
    cagr = ((ev[-1] / initial) ** (1 / yrs) - 1) * 100 if ev[-1] > 0 else float("nan")
    return {"final": ev[-1], "min": float(ev.min()), "dd": dd, "cagr": cagr,
            "skips": skips, "caps": caps, "first_cap": first_cap, "n": len(curve)}


def report(tag, d):
    fantasy = sim(d, broker_real=False)
    real = sim(d, broker_real=True)
    print(f"\n=== {tag} ($12,000 start) ===")
    print(f"{'':22}{'FANTASY (frozen)':>18}{'BROKER-REAL':>18}")
    print(f"{'final equity':22}{fantasy['final']:>18,.0f}{real['final']:>18,.0f}")
    print(f"{'CAGR %':22}{fantasy['cagr']:>18.1f}{real['cagr']:>18.1f}")
    print(f"{'maxDD %':22}{fantasy['dd']:>18.1f}{real['dd']:>18.1f}")
    print(f"{'min equity':22}{fantasy['min']:>18,.0f}{real['min']:>18,.0f}")
    print(f"{'trades booked':22}{fantasy['n']:>18,}{real['n']:>18,}")
    tot_sk = sum(real["skips"].values())
    tot_cp = sum(real["caps"].values())
    print(f"SKIPPED below min lot: {tot_sk:,}  " +
          ", ".join(f"{k} {v}" for k, v in sorted(real["skips"].items(), key=lambda x: -x[1])))
    print(f"CAPPED at max lot:     {tot_cp:,}  " +
          ", ".join(f"{k} {v}" for k, v in sorted(real["caps"].items(), key=lambda x: -x[1])))
    for m, (dt, eq0) in sorted(real["first_cap"].items(), key=lambda x: x[1][0]):
        print(f"  first cap {m}: {dt.date()} at equity ${eq0:,.0f}")


def main():
    print("Building ROOT book ...", flush=True)
    report("ROOT 2018-2026", build_book(ROOT / "portfolio_trades.csv"))
    print("\nBuilding DEEP book ...", flush=True)
    pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
    report("DEEP 2000/11-2026", build_book(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv"))


if __name__ == "__main__":
    main()
