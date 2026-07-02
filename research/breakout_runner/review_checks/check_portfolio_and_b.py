#!/usr/bin/env python
"""Review round 1 -- portfolio caps + equity chain, and Version B M15 entry audit."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "research" / "breakout_runner" / "out"
DUKA = ROOT / "research" / "dukascopy" / "data"

UPU = {"XAUUSD": 100.0, "BTCUSD": 1.0, "NAS100": 1.0, "US500": 1.0, "USOIL": 1.0,
       "USDJPY": 100000.0 / 145.0, "GBPJPY": 100000.0 / 145.0, "EURUSD": 100000.0}
VMIN = {"XAUUSD": 0.01, "BTCUSD": 0.01, "NAS100": 0.1, "US500": 0.1, "USOIL": 1.0,
        "USDJPY": 0.01, "GBPJPY": 0.01, "EURUSD": 0.01}


def check_portfolio():
    df = pd.read_csv(OUT / "trades_PORTFOLIO_A_CM2_0.25pct.csv",
                     parse_dates=["dt_signal", "dt_entry", "dt_exit"])
    print(f"-> portfolio trades: {len(df)}")
    # concurrency: half-open [entry, exit_open_equivalent). Exit stamps for close
    # exits are bar_open+1h; the slot frees for entries at the NEXT bar open, which
    # is >= that stamp, so [entry, exit) is the engine's own convention or tighter.
    ev = []
    for t in df.itertuples():
        ev.append((t.dt_entry, 1, t.symbol, 0.25))
        ev.append((t.dt_exit, -1, t.symbol, 0.25))
    ev.sort(key=lambda x: (x[0], x[1]))   # exits before entries at same instant
    open_syms = {}
    max_open = 0; max_risk = 0.0; viol = 0
    for dt_, k, s, r in ev:
        if k == -1:
            open_syms.pop(s, None)
        else:
            if s in open_syms:
                print(f"  VIOLATION: second trade on {s} at {dt_}")
                viol += 1
            open_syms[s] = r
        max_open = max(max_open, len(open_syms))
        max_risk = max(max_risk, sum(open_syms.values()))
    print(f"  max concurrent {max_open} (cap 2)  max open risk {max_risk:.2f}% "
          f"(cap 0.50)  symbol violations {viol}")
    if max_open > 2 or max_risk > 0.50 + 1e-9:
        print("  CAP VIOLATION")
    # equity chain + sizing (CM2)
    df = df.sort_values("dt_exit").reset_index(drop=True)
    eq = 12000.0; bad = 0
    for t in df.itertuples():
        li = eq * 0.25 / 100.0 / (t.stop_dist * UPU[t.symbol])
        if li < VMIN[t.symbol] - 1e-12:
            print(f"  should be min-lot SKIP: {t.symbol} {t.dt_signal}")
            bad += 1
        lot = round(round(li / VMIN[t.symbol]) * VMIN[t.symbol], 8)
        risk = lot * t.stop_dist * UPU[t.symbol]
        pnl = t.r_cm2 * risk
        if abs(lot - t.lot) > 1e-9 or abs(risk - t.risk_usd) > 1e-6 * max(1, risk) \
                or abs(eq - t.equity_at_entry) > 1e-6 or abs(pnl - t.pnl_usd) > 1e-6:
            print(f"  SIZING MISMATCH {t.symbol} {t.dt_signal}: lot {lot} vs {t.lot} "
                  f"eq {eq:.4f} vs {t.equity_at_entry:.4f}")
            bad += 1
        eq += pnl
        if abs(eq - t.equity_after) > 1e-6:
            print(f"  EQUITY CHAIN MISMATCH at {t.dt_signal}: {eq} vs {t.equity_after}")
            bad += 1
            eq = t.equity_after
    print(f"  sizing/equity mismatches: {bad}   final equity {eq:.2f}")
    # NOTE: equity_at_entry ordering -- entries between two exits use the equity
    # after the earlier exit; verify no trade's equity_at_entry deviates from the
    # exit-ordered chain value at its ENTRY time.
    df2 = df.sort_values("dt_exit").reset_index(drop=True)
    eq_at = {}
    eq = 12000.0
    events = sorted(
        [(t.dt_exit, "x", i) for i, t in enumerate(df2.itertuples())] +
        [(t.dt_entry, "e", i) for i, t in enumerate(df2.itertuples())],
        key=lambda z: (z[0], 0 if z[1] == "x" else 1))
    bad2 = 0
    for dt_, kind, i in events:
        if kind == "x":
            eq += df2.pnl_usd.iloc[i]
        else:
            if abs(eq - df2.equity_at_entry.iloc[i]) > 1e-6:
                bad2 += 1
    print(f"  entries whose equity_at_entry != event-ordered equity: {bad2}")


def read_mt(p):
    df = pd.read_csv(p)
    df.columns = [c.strip("<>").upper() for c in df.columns]
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    df = df.rename(columns={"OPEN": "o", "HIGH": "h", "LOW": "l", "CLOSE": "c"})
    return df[["dt", "o", "h", "l", "c"]].sort_values("dt").reset_index(drop=True)


def check_version_b():
    tdf = pd.read_csv(OUT / "trades_US500_B_CM2_0.25pct.csv",
                      parse_dates=["dt_signal", "dt_entry", "dt_exit"])
    m15 = read_mt(DUKA / "US500.a_M15.csv")
    h1 = read_mt(DUKA / "US500.a_H1.csv")
    h1i = {t: k for k, t in enumerate(h1["dt"])}
    print(f"-> US500 Version B trades: {len(tdf)}")
    bad = 0
    for t in tdf.itertuples():
        tc = t.dt_signal + pd.Timedelta(hours=1)
        # entry must be inside the following hour
        if not (tc < t.dt_entry <= tc + pd.Timedelta(hours=1)):
            print(f"  ENTRY OUTSIDE WINDOW: {t.dt_signal} entry {t.dt_entry}")
            bad += 1
            continue
        side = 1 if t.side == "long" else -1
        i = h1i[t.dt_signal]
        rh = h1.h.iloc[i - 20:i].max(); rl = h1.l.iloc[i - 20:i].min()
        level = rh if side > 0 else rl
        atr_sig = t.stop_dist / 1.8
        w = m15[(m15.dt >= tc) & (m15.dt < tc + pd.Timedelta(hours=1))].head(4)
        # replay sec-17 logic
        pb = None; got = None
        for r_ in w.itertuples():
            fav = r_.h if side > 0 else r_.l
            near = r_.l if side > 0 else r_.h
            if pb is not None and (fav - pb) * side > 0:
                px = r_.o if (r_.o - pb) * side > 0 else pb
                got = (px, r_.dt + pd.Timedelta(minutes=15))
                break
            if (r_.c - level) * side < 0:
                break
            if (near - (level + side * 0.5 * atr_sig)) * side <= 0:
                pb = r_.h if side > 0 else r_.l
        if got is None:
            print(f"  NO VALID M15 CONFIRMATION found for {t.dt_signal} (but traded)")
            bad += 1
        else:
            if abs(got[0] - t.entry) > 1e-9 or got[1] != t.dt_entry:
                print(f"  ENTRY MISMATCH {t.dt_signal}: mine {got} csv "
                      f"({t.entry}, {t.dt_entry})")
                bad += 1
    print(f"  M15 entry mismatches: {bad}")
    # equity chain for the B csv
    eq = 12000.0; bad = 0
    for t in tdf.sort_values("dt_exit").itertuples():
        if abs(eq - t.equity_at_entry) > 1e-6:
            bad += 1
        eq += t.pnl_usd
    print(f"  B equity-chain breaks: {bad}   final {eq:.2f}")


if __name__ == "__main__":
    check_portfolio()
    check_version_b()
