"""
DIVERSIFICATION CAMPAIGN — Phase 2: CRUDE OIL (WTI + Brent) edge test.
See DIVERSIFICATION_PLAN.md. Data: research/diversifier/crude_data/ (Dukascopy, 2018->now).

Strategic bet: a TREND/BREAKOUT edge (which we know how to make positive) on an
UNCORRELATED market (crude trends on OPEC/oil, not stocks/gold/FX) should give BOTH
positive expectancy AND low correlation — the thing the range-fade route (Phase 1)
couldn't (it had the correlation but not the expectancy).

Research only — source-of-truth sim + cost model. Reuses the Phase-0 gate functions.
Crude cost: Dukascopy historical bars report 0 spread, and the live 86-pt reading is a
weekend/closed quote, so we use a CONSERVATIVE 0.05 price spread (~0.10R on a 1.25xATR
stop). Stressable.
"""

import sys
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import portfolio_backtest_full as pbf  # noqa: E402
from src.strategy.module_meta import MODULE_RISK_PCT  # noqa: E402
from src.research.psr import deflated_sharpe_from_moments  # noqa: E402
from research.diversifier.mr_diversifier_scan import (  # noqa: E402  (Phase-0 reuse)
    block_stats, monthly_r, corr_vs_book, book_stats, portfolio_impact, BASE_RISK,
)

CRUDE_DIR = ROOT / "research" / "diversifier" / "crude_data"
OUT = ROOT / "research" / "diversifier"
SYMBOLS = ["WTI", "BRENT"]
CRUDE_SPREAD = 0.05   # conservative active-hours WTI/Brent spread (price units)


def load_crude(name):
    df = pd.read_csv(CRUDE_DIR / f"{name}_H1.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("dt").reset_index(drop=True)
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df.high - df.low).abs(), (df.high - pc).abs(),
                          (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    df["ema200"] = df["close"].ewm(span=200, adjust=False, min_periods=200).mean()
    for N in (20, 48):
        df[f"hh{N}"] = df["high"].shift(1).rolling(N).max()
        df[f"ll{N}"] = df["low"].shift(1).rolling(N).min()
    return df


def crude_signals(df):
    bull, bear = df["close"] > df["ema200"], df["close"] < df["ema200"]
    sigs = {}
    for N in (20, 48):   # Donchian N-bar breakout, trend-aligned
        sigs[("donch", +1, N)] = bull & (df["close"] > df[f"hh{N}"])
        sigs[("donch", -1, N)] = bear & (df["close"] < df[f"ll{N}"])
    # EMA50 reclaim/reject trend-continuation (our proven shape, applied to crude)
    sigs[("ema", +1, 0)] = bull & (df["low"] <= df["ema50"]) & (df["close"] > df["ema50"]) & (df["close"] > df["open"])
    sigs[("ema", -1, 0)] = bear & (df["high"] >= df["ema50"]) & (df["close"] < df["ema50"]) & (df["close"] < df["open"])
    return sigs


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # inject conservative crude cost into the source-of-truth cost model
    for s in SYMBOLS:
        pbf.SPREAD_PRICE[s] = CRUDE_SPREAD

    book = pd.read_csv(ROOT / "portfolio_trades.csv")
    book["entry_dt"] = pd.to_datetime(book["entry_dt"]); book["exit_dt"] = pd.to_datetime(book["exit_dt"])
    book["risk_pct"] = book["module"].map(MODULE_RISK_PCT).fillna(BASE_RISK)
    bm = monthly_r(book)

    RRS, HOLD = [2.0, 3.0, 5.0], 48
    pooled = {}
    for name in SYMBOLS:
        df = load_crude(name)
        sigs = crude_signals(df)
        for (shape, side, N), mask in sigs.items():
            for rr in RRS:
                sfn = lambda r: 1.25 * r["atr14"]
                trades = pbf.sim(df, mask.fillna(False), side, sfn, rr, HOLD, name,
                                 f"CRUDE_{shape}{N}_{'L' if side == 1 else 'S'}", allow_overlap=False)
                if not trades:
                    continue
                t = pd.DataFrame(pbf.apply_costs(trades))
                t["entry_dt"] = pd.to_datetime(t["entry_dt"])
                pooled.setdefault((shape, side, N, rr), []).append(t)
        print(f"  scanned {name}", flush=True)

    rows, store = [], {}
    for key, frames in pooled.items():
        allt = pd.concat(frames, ignore_index=True)
        if len(allt) < 40:
            continue
        st = block_stats(allt)
        corr, nmo = corr_vs_book(allt, bm)
        shape, side, N, rr = key
        st.update(shape=shape, N=N, side=("L" if side == 1 else "S"), rr=rr, corr=corr)
        rows.append(st); store[key] = allt

    res = pd.DataFrame(rows)
    n_trials = len(res)
    sr_std = float(res["sharpe"].dropna().std(ddof=1)) if n_trials > 1 else 0.0
    res["dsr"] = res.apply(lambda r: deflated_sharpe_from_moments(
        r["sharpe"], r["n"], r["skew"], r["kurt"], n_trials, sr_std)[0], axis=1)
    res = res.sort_values(["surv", "dsr"], ascending=False)
    res.round(3).to_csv(OUT / "crude_scan.csv", index=False)

    cols = ["shape", "N", "side", "rr", "n", "win", "avgR", "tr", "te", "fw", "surv", "dsr", "corr"]
    print("\n=== CRUDE (WTI+Brent) trend/breakout — survivors first, then DSR ===")
    print(res[cols].round(3).to_string(index=False))
    print(f"\nconfigs: {n_trials} | 3-block survivors: {int(res['surv'].sum())} | "
          f"DSR>=0.90: {int((res['dsr'] >= 0.90).sum())} | survivor & |corr|<0.3: "
          f"{int((res['surv'] & (res['corr'].abs() < 0.3)).sum())}")

    # portfolio impact on the best survivors (the diversification proof)
    cands = res[res["surv"]].sort_values("dsr", ascending=False).head(3)
    if len(cands) == 0:
        print("\nNo 3-block survivor — crude trend/breakout did not clear the basic gate here.")
    else:
        base = book_stats(book.copy())
        print(f"\nBaseline book: PF={base['profit_factor']:.2f}  MaxDD={base['max_dd_pct']:.1f}%")
        print("\n=== PORTFOLIO IMPACT of top crude survivors (corr vs book in header) ===")
        for _, c in cands.iterrows():
            key = (c["shape"], 1 if c["side"] == "L" else -1, int(c["N"]), c["rr"])
            _, impact = portfolio_impact(store[key], book)
            print(f"\n  CRUDE {c['shape']}{int(c['N'])}_{c['side']} RR{c['rr']}  "
                  f"(corr {c['corr']:+.3f}, avgR {c['avgR']:.3f}, DSR {c['dsr']:.2f}, n {int(c['n'])})")
            print(f"    {'risk%':>6} {'PF':>6} {'MaxDD%':>8}")
            for rp, pf, dd in impact:
                arrow = "DD down GOOD" if dd > base["max_dd_pct"] else "DD up worse"
                print(f"    {rp:>6.2f} {pf:>6.2f} {dd:>8.1f}   {arrow}")
    print("\nSaved crude_scan.csv. Verdict: a real crude diversifier = survivor + DSR-clear +")
    print("|corr| low + MaxDD moves DOWN as risk rises. Crude's value is the UNCORRELATION.")


if __name__ == "__main__":
    main()
