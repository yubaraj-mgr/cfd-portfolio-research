"""
DIVERSIFICATION — Phase 2b: DEEP crude hunt. Turn the marginal Phase-2 signal into a
robust edge — or prove it isn't there. See PHASE2_CRUDE_FINDINGS.md.

Fixes vs the first pass:
  - WTI and Brent scanned SEPARATELY (real travel/independence, not pooled-as-one).
  - Broader entries WITH a D1 regime filter (the proven shape of our live edges):
    Donchian breakout, EMA50 pullback-reclaim, low-vol (ATR-compression) breakout — long & short.
  - DSR-clear + CONSISTENT across all 3 blocks demanded (not a flat test block).
  - Per-YEAR contribution for survivors (catch 2020-crash dependence).
  - Cost STRESS (0.05 and 0.10 crude spread).

Research only — source-of-truth sim + cost model. Reuses Phase-0 gate functions.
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
from research.diversifier.mr_diversifier_scan import (  # noqa: E402
    block_stats, monthly_r, corr_vs_book, book_stats, portfolio_impact,
    BASE_RISK, TRAIN_END, TEST_END,
)

CRUDE_DIR = ROOT / "research" / "diversifier" / "crude_data"
OUT = ROOT / "research" / "diversifier"
SYMBOLS = ["WTI", "BRENT"]


def _read(name, tf):
    df = pd.read_csv(CRUDE_DIR / f"{name}_{tf}.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.sort_values("dt").reset_index(drop=True)


def load(name):
    h = _read(name, "H1")
    pc = h["close"].shift(1)
    h["tr"] = pd.concat([(h.high - h.low).abs(), (h.high - pc).abs(), (h.low - pc).abs()], axis=1).max(axis=1)
    h["atr14"] = h["tr"].rolling(14, min_periods=14).mean()
    h["atrpct"] = h["atr14"] / h["close"] * 100
    h["atr_rank200"] = h["atrpct"].rolling(200, min_periods=100).rank(pct=True)
    h["ema50"] = h["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    for N in (20, 48):
        h[f"hh{N}"] = h["high"].shift(1).rolling(N).max()
        h[f"ll{N}"] = h["low"].shift(1).rolling(N).min()
    # D1 regime context (causal: each H1 bar sees YESTERDAY's completed daily)
    d = _read(name, "Daily")
    d["ema50"] = d["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    d["ema200"] = d["close"].ewm(span=200, adjust=False, min_periods=200).mean()
    d["slope200"] = (d["ema200"] - d["ema200"].shift(10)) / d["close"] * 100
    daily = d[["dt"]].copy()
    for col in ["close", "ema200", "slope200"]:
        daily[f"d1_{col}"] = d[col].shift(1)
    h = pd.merge_asof(h.sort_values("dt"), daily.sort_values("dt"), on="dt", direction="backward")
    return h.reset_index(drop=True)


def signals(h):
    bull = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    bear = (h["d1_close"] < h["d1_ema200"]) & (h["d1_slope200"] < 0)
    s = {}
    for N in (20, 48):
        s[("donch", +1, N)] = bull & (h["close"] > h[f"hh{N}"])
        s[("donch", -1, N)] = bear & (h["close"] < h[f"ll{N}"])
        s[("lowvol", +1, N)] = bull & (h["atr_rank200"] < 0.35) & (h["close"] > h[f"hh{N}"])
        s[("lowvol", -1, N)] = bear & (h["atr_rank200"] < 0.35) & (h["close"] < h[f"ll{N}"])
    s[("ema", +1, 0)] = bull & (h["low"] <= h["ema50"]) & (h["close"] > h["ema50"]) & (h["close"] > h["open"])
    s[("ema", -1, 0)] = bear & (h["high"] >= h["ema50"]) & (h["close"] < h["ema50"]) & (h["close"] < h["open"])
    return s


def run_one(h, name, shape, side, N, rr, hold=48):
    sfn = lambda r: 1.25 * r["atr14"]
    mod = f"CRUDE_{shape}{N}_{'L' if side == 1 else 'S'}"
    tr = pbf.sim(h, signals(h)[(shape, side, N)].fillna(False), side, sfn, rr, hold, name, mod, allow_overlap=False)
    if not tr:
        return None
    t = pd.DataFrame(pbf.apply_costs(tr))
    t["entry_dt"] = pd.to_datetime(t["entry_dt"])
    return t


def main():
    for s in SYMBOLS:
        pbf.SPREAD_PRICE[s] = 0.05
    book = pd.read_csv(ROOT / "portfolio_trades.csv")
    book["entry_dt"] = pd.to_datetime(book["entry_dt"]); book["exit_dt"] = pd.to_datetime(book["exit_dt"])
    book["risk_pct"] = book["module"].map(MODULE_RISK_PCT).fillna(BASE_RISK)
    bm = monthly_r(book)

    data = {nm: load(nm) for nm in SYMBOLS}
    shapes = [(sh, sd, N) for sh in ("donch", "lowvol") for sd in (+1, -1) for N in (20, 48)]
    shapes += [("ema", +1, 0), ("ema", -1, 0)]
    RRS = [3.0, 5.0]

    rows, store = [], {}
    for nm in SYMBOLS:
        for (sh, sd, N) in shapes:
            for rr in RRS:
                t = run_one(data[nm], nm, sh, sd, N, rr)
                if t is None or len(t) < 30:
                    continue
                st = block_stats(t)
                st.update(symbol=nm, shape=sh, N=N, side=("L" if sd == 1 else "S"), rr=rr)
                rows.append(st); store[(nm, sh, sd, N, rr)] = t
        print(f"  scanned {nm}", flush=True)

    res = pd.DataFrame(rows)
    n_trials = len(res)
    sr_std = float(res["sharpe"].dropna().std(ddof=1)) if n_trials > 1 else 0.0
    res["dsr"] = res.apply(lambda r: deflated_sharpe_from_moments(
        r["sharpe"], r["n"], r["skew"], r["kurt"], n_trials, sr_std)[0], axis=1)

    # ── TRAVEL test: a config must survive on BOTH WTI and Brent ──
    piv = res.pivot_table(index=["shape", "N", "side", "rr"], columns="symbol", values="surv", aggfunc="first")
    travels = piv[(piv.get("WTI") == True) & (piv.get("BRENT") == True)]  # noqa: E712
    print("\n=== ALL CONFIGS (per symbol), sorted by DSR ===")
    cols = ["symbol", "shape", "N", "side", "rr", "n", "win", "avgR", "tr", "te", "fw", "surv", "dsr"]
    print(res.sort_values("dsr", ascending=False)[cols].head(20).round(3).to_string(index=False))
    print(f"\nconfigs: {n_trials} | survivors: {int(res['surv'].sum())} | DSR>=0.90: "
          f"{int((res['dsr'] >= 0.90).sum())} | configs that TRAVEL (survive WTI & Brent): {len(travels)}")

    if len(travels) == 0:
        print("\nNo config survives on BOTH WTI and Brent → no robust crude edge here. (Honest null.)")
        res.round(3).to_csv(OUT / "crude_deep_scan.csv", index=False)
        return

    print("\n=== CONFIGS THAT TRAVEL (survive WTI & Brent) ===")
    base = book_stats(book.copy())
    print(f"Baseline book: PF={base['profit_factor']:.2f}  MaxDD={base['max_dd_pct']:.1f}%")
    for (sh, N, side, rr) in travels.index:
        sd = 1 if side == "L" else -1
        pooled = pd.concat([store[("WTI", sh, sd, N, rr)], store[("BRENT", sh, sd, N, rr)]], ignore_index=True)
        corr, _ = corr_vs_book(pooled, bm)
        dsr_w = res[(res.symbol == "WTI") & (res.shape == sh) & (res.N == N) & (res.side == side) & (res.rr == rr)]["dsr"].iloc[0]
        dsr_b = res[(res.symbol == "BRENT") & (res.shape == sh) & (res.N == N) & (res.side == side) & (res.rr == rr)]["dsr"].iloc[0]
        print(f"\n  {sh}{N}_{side} RR{rr}: pooled n={len(pooled)} avgR={pooled['r_net'].mean():.3f} "
              f"corr={corr:+.3f}  DSR(WTI)={dsr_w:.2f} DSR(Brent)={dsr_b:.2f}")
        # per-year (catch crash dependence)
        py = pooled.copy(); py["y"] = pd.to_datetime(py["exit_dt"]).dt.year
        yr = py.groupby("y")["r_net"].sum().round(1)
        print(f"    per-year SumR: {yr.to_dict()}")
        # portfolio impact + cost stress
        for spread in (0.05, 0.10):
            for s in SYMBOLS:
                pbf.SPREAD_PRICE[s] = spread
            p2 = pd.concat([run_one(data["WTI"], "WTI", sh, sd, N, rr),
                            run_one(data["BRENT"], "BRENT", sh, sd, N, rr)], ignore_index=True)
            _, impact = portfolio_impact(p2, book, risks=(0.25,))
            rp, pf, dd = impact[0]
            tag = "DD↓GOOD" if dd > base["max_dd_pct"] else "DD↑worse"
            print(f"    cost {spread:.2f}: @0.25% -> PF {pf:.2f}  MaxDD {dd:.1f}%  {tag} "
                  f"(avgR {p2['r_net'].mean():+.3f})")
    for s in SYMBOLS:
        pbf.SPREAD_PRICE[s] = 0.05
    res.round(3).to_csv(OUT / "crude_deep_scan.csv", index=False)
    print("\nSaved crude_deep_scan.csv. Deploy bar: travels + DSR-clear + consistent 3-block + per-year")
    print("not crash-only + survives cost stress + lowers MaxDD. Anything short of that = WATCHLIST.")


if __name__ == "__main__":
    main()
