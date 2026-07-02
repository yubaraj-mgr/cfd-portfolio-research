"""International index RV hunt (drought hunt 2) — new pairs for the proven RV spread family.
Pairs: GER40-US500, JPN225-US500, UK100-GER40, FRA40-GER40.
Recipe = the honest deployed RV recipe (relative_value_hunt.py): rolling-beta spread, z-fade,
market-on-close shift=0. HARDENED here per CAGE: rolling stats EXCLUDE the current bar,
both legs pay real spread + swap (swap_mode 5 = annual % of notional, calendar nights,
positive-swap legs capped at 0), cost stress 1x/2x/3x, fixed-beta-at-entry robustness variant,
USD-converted spread variant (FX-exposure quantification).

Datasets:
  WEB  = yfinance cash closes 2004-2026 (deep; ASYNC closes for cross-region pairs — flagged)
  BB   = BlackBull H1 resampled to a synchronous common-hour daily close (FRA40/UK100/SPX500
         2014-06+, JPN225 2020-08+, GER40 2025-10+ (too short))
Outputs: intl_index_rv_results.csv + trades_<edge>.csv for gate-passing candidates.
"""
import pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "mt5_broker_blackbull"
HERE = ROOT / "research" / "drought_hunt2"
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")   # drought
C0, C1 = pd.Timestamp("2011-01-01"), pd.Timestamp("2013-01-01")   # 2011-12 chop
M0 = pd.Timestamp("2018-01-01")                                    # modern

# ---- specs from blackbull_universe.csv (verified vs live symbol_info in the pull log) ----
# spread = median BB H1 spread in price units; swap = (long%, short%) annual, mode 5
SPEC = {
    "GER40":  dict(spread=1.7,  swl=-4.68, sws=-0.32, ccy="EUR"),
    "FRA40":  dict(spread=1.2,  swl=-4.68, sws=-0.32, ccy="EUR"),
    "UK100":  dict(spread=1.5,  swl=-6.23, sws=1.23,  ccy="GBP"),
    "JPN225": dict(spread=80.0, swl=-3.48, sws=-1.52, ccy="JPY"),
    "US500":  dict(spread=0.6,  swl=-6.18, sws=1.18,  ccy="USD"),  # BB SPX500 median 0.6
}

def yfd(name):
    df = pd.read_csv(CACHE / f"yf_{name}_D1.csv")
    df["dt"] = pd.to_datetime(df["dt"])
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["close"]).set_index("dt")["close"].sort_index()

def bb_daily(sym, hour=17):
    f = CACHE / f"{sym}_H1_bb.csv"
    if not f.exists(): return None
    df = pd.read_csv(f); df["dt"] = pd.to_datetime(df["dt"])
    d = df[df.dt.dt.hour == hour].copy()
    d["day"] = d.dt.dt.normalize()
    return d.set_index("day")["close"]

def swap_per_night(px, rate_pct):
    """price-units per night. Positive (receivable) swaps CAPPED AT 0 (pessimism)."""
    return max(0.0, -rate_pct) / 100.0 / 360.0 * px

def spread_trades(a, b, symA, symB, win, entry, stop, hold, cost_mult=1.0,
                  fixed_beta=False, zstats_excl=True):
    """Honest market-on-close (shift=0) recipe, stats excluding current bar.
    Returns trade df with r_net (net of both-legs spread + swap)."""
    sA, sB = SPEC[symA], SPEC[symB]
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = (df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var())
    if zstats_excl:
        beta = beta.shift(1)                      # beta known at yesterday's close
    sp = df["a"] - beta * df["b"]
    m = sp.rolling(win).mean(); sd = sp.rolling(win).std()
    if zstats_excl:
        m, sd = m.shift(1), sd.shift(1)           # z-stats exclude current bar
    z = (sp - m) / sd
    idx = df.index; av = df["a"].values; bv = df["b"].values
    spv = sp.values; zv = z.values; sdv = sd.values; bev = beta.values
    trades = []; pos = None; n = len(df); i = win + 2
    while i < n:
        if pos is None:
            if not np.isfinite(zv[i]) or not np.isfinite(sdv[i]): i += 1; continue
            if zv[i] >= entry: pos = (-1, i)
            elif zv[i] <= -entry: pos = (+1, i)
        else:
            side, ei = pos
            zi = zv[i]; held = i - ei
            exit_now = (np.isfinite(zi) and ((side == 1 and zi >= 0) or (side == -1 and zi <= 0)
                        or abs(zi) >= stop)) or (hold > 0 and held >= hold)
            if exit_now:
                be = bev[ei]
                if fixed_beta:   # what a fixed-lot 2-leg position actually earns
                    move = ((av[i] - av[ei]) - be * (bv[i] - bv[ei])) * side
                else:            # recipe-parity (drifting-beta spread, as deployed research)
                    move = (spv[i] - spv[ei]) * side
                risk = max(sdv[ei], 1e-9)
                # costs: full spread both legs (beta-weighted), swap for calendar nights
                spr_cost = (sA["spread"] + abs(be) * sB["spread"]) * cost_mult
                nights = (idx[i] - idx[ei]).days
                rA = sA["swl"] if side == 1 else sA["sws"]   # long spread = long A
                rB = sB["sws"] if side == 1 else sB["swl"]   # ... and short B
                swap_cost = nights * (swap_per_night(av[ei], rA)
                                      + abs(be) * swap_per_night(bv[ei], rB)) * cost_mult
                r = (move - spr_cost - swap_cost) / risk
                trades.append(dict(dt_entry=idx[ei], dt_exit=idx[i], side=side,
                                   r_net=r, r_gross=move / risk,
                                   cost_r=(spr_cost + swap_cost) / risk,
                                   nights=nights, beta=be, sd=risk))
                pos = None
        i += 1
    return pd.DataFrame(trades)

# ---- book monthly R for G7 corr ----
book = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv",
                   parse_dates=["exit_dt"])
bm = book.set_index("exit_dt")["r_net"].resample("ME").sum()

def gates(t, span0, span1):
    """returns dict of gate metrics for a trade df."""
    if len(t) == 0: return dict(n=0)
    t = t.copy(); t["dt_exit"] = pd.to_datetime(t["dt_exit"])
    dr = t[(t.dt_exit >= D0) & (t.dt_exit < D1)]["r_net"]
    ch = t[(t.dt_exit >= C0) & (t.dt_exit < C1)]["r_net"]
    mo = t[t.dt_exit >= M0]["r_net"]
    mr = t.set_index("dt_exit")["r_net"].resample("ME").sum()
    j = pd.concat([bm.rename("x"), mr.rename("y")], axis=1).dropna()
    corr = float(j["x"].corr(j["y"])) if len(j) > 6 else np.nan
    # 3 contiguous equal-time blocks over the dataset span
    edges = pd.date_range(span0, span1, periods=4)
    blocks = [float(t[(t.dt_exit >= edges[k]) & (t.dt_exit < edges[k + 1])]["r_net"].sum())
              for k in range(3)]
    L = t[t.side == 1]["r_net"]; S = t[t.side == -1]["r_net"]
    return dict(n=len(t), win=float((t.r_net > 0).mean() * 100), full=float(t.r_net.sum()),
                droughtN=len(dr), drought=float(dr.sum()), chop=float(ch.sum()),
                modern=float(mo.sum()), corr=corr, b1=blocks[0], b2=blocks[1], b3=blocks[2],
                longR=float(L.sum()), shortR=float(S.sum()),
                nL=len(L), nS=len(S), avg_nights=float(t.nights.mean()))

# ---- assemble datasets ----
fx_eur, fx_gbp, fx_jpy = yfd("eurusd"), yfd("gbpusd"), yfd("usdjpy")
WEB = {"GER40": yfd("gdaxi"), "FRA40": yfd("fchi"), "UK100": yfd("ftse"),
       "JPN225": yfd("n225"), "US500": yfd("gspc")}
WEB_USD = {"GER40": (WEB["GER40"] * fx_eur).dropna(), "FRA40": (WEB["FRA40"] * fx_eur).dropna(),
           "UK100": (WEB["UK100"] * fx_gbp).dropna(), "JPN225": (WEB["JPN225"] / fx_jpy).dropna(),
           "US500": WEB["US500"]}
BB = {}
for sym, bbsym in [("GER40", "GER40"), ("FRA40", "FRA40"), ("UK100", "UK100"),
                   ("JPN225", "JPN225"), ("US500", "SPX500")]:
    s = bb_daily(bbsym)
    if s is not None and len(s) > 200: BB[sym] = s

PAIRS = [("GER40", "US500"), ("JPN225", "US500"), ("UK100", "GER40"), ("FRA40", "GER40")]
GRID_WIN = [20, 40, 60]; GRID_ENTRY = [2.5, 3.0]
rows = []; trials = 0

def run_set(tag, data, pairs):
    global trials
    for A, B in pairs:
        if A not in data or B not in data: continue
        a, b = data[A], data[B]
        j = pd.concat([a, b], axis=1).dropna()
        if len(j) < 300: continue
        span0, span1 = j.index.min(), j.index.max()
        for win in GRID_WIN:
            for entry in GRID_ENTRY:
                trials += 1
                t = spread_trades(a, b, A, B, win, entry, 3.5, 40)
                g = gates(t, span0, span1)
                g.update(dataset=tag, pair=f"{A}-{B}", win=g.get("win", np.nan),
                         w=win, entry=entry, span0=str(span0.date()), span1=str(span1.date()))
                rows.append(g)

if __name__ == "__main__":   # imported by the kill tests -> skip the grid
    run_set("WEB", WEB, PAIRS)
    run_set("WEB_USD", WEB_USD, PAIRS)
    run_set("BB", BB, PAIRS)
    res = pd.DataFrame(rows)
    res.to_csv(HERE / "intl_index_rv_results.csv", index=False)
    pd.set_option("display.width", 250)
    cols = ["dataset", "pair", "w", "entry", "n", "win", "full", "droughtN", "drought", "chop",
            "modern", "b1", "b2", "b3", "corr", "longR", "shortR", "avg_nights", "span0", "span1"]
    print("=" * 160)
    print(f"INTL INDEX RV — {trials} configs (z-stats EXCLUDE current bar, both-legs spread+swap @1x)")
    print("=" * 160)
    print(res[cols].round(1).to_string(index=False))
    print(f"\ntotal configs so far: {trials}")
