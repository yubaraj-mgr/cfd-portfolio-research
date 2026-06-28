"""
DROUGHT HUNT — broad brute-force across ALL drought-covered assets, one by one.

Goal: find ANY signal that genuinely PAYS in the 2013-2017 momentum drought and is a
real (travelling) edge, not a curve-fit. Runs every candidate through the source-of-truth
engine (pbf.sim + pbf.apply_costs) so results are parity-valid.

Direction comes from drought_autopsy.py:
  - indices went +88% / +140% (low-vol MELT-UP) while the book SHORTED them (-348R)  -> hunt LONG trend/dip-buy
  - gold fell -22.8% while the book was only LONG it (-198R)                           -> hunt SHORT/breakdown
  - FX was true chop (ER~0) -> MR already brute-forced in exp2 and fully NULL (kept here for completeness)

Families (each a parameterized H1 signal, fixed natural side):
  don_break_L/S(N)  donchian breakout (trend)        pullback_L  dip-buy in uptrend (melt-up)
  bounce_S          fade a bounce in a downtrend      mom_L/S     ema50 momentum continuation

Exit grid: ATR-stop k in {1.0,2.0}  x  RR in {2.0,3.0}  x  hold in {0(unlimited),48}.

HARD GATES (a candidate must clear ALL — this is what stops us fitting the drought):
  G1 paid in drought     droughtSumR>0 AND droughtAvgR>0
  G2 generally sound     avgR over the FULL 26-yr period > 0          (not a drought-only fluke)
  G3 travels forward     avgR in the post-drought era (>=2018) > 0    (out-of-sample vs the drought)
  G4 tradeable           n>=40 AND droughtN>=15
  G5 diversifier         |monthly corr to DEEP book| < 0.30
  G6 multiple-testing    deflated Sharpe (DSR) > 0 across the whole grid
Plus a robustness note: how many exit-grid neighbours of the same (asset,family) are also drought+.

Research only. No live change. Writes drought_hunt_results.csv (every config) + prints survivors.
"""
import pathlib, sys, time
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments

DATA = ROOT / "research" / "dukascopy" / "data"
OUT  = ROOT / "research" / "dukascopy"
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
POST   = pd.Timestamp("2018-01-01")


def fast_sim(o, h, l, c, atr, sig, dt, side, k, target_r, max_hold, symbol, module):
    """numpy re-implementation of pbf.sim for the allow_overlap=False, one_per_day=False
    case (one position at a time). PARITY-VALIDATED against pbf.sim below before any use.
    Same semantics: manage at bar i, then enter at bar i open on sig[i-1]; SL-first on
    both-hit; timeout/END exit on close; stop = k*atr[i-1]."""
    n = len(c); trades = []; i = 1; pos = None
    while i < n:
        if pos is not None:
            hi = h[i]; lo = l[i]
            if side == 1:
                hit_sl = lo <= pos["sl"]; hit_tp = hi >= pos["tp"]
            else:
                hit_sl = hi >= pos["sl"]; hit_tp = lo <= pos["tp"]
            bars_held = i - pos["entry_i"]
            timeout = (max_hold > 0) and (bars_held >= max_hold)
            exited = True
            if hit_sl:
                r = -1.0; expx = pos["sl"]; reason = "SL"
            elif hit_tp:
                r = float(target_r); expx = pos["tp"]; reason = "TP"
            elif timeout:
                expx = float(c[i]); r = (expx - pos["entry_px"]) / pos["stop_dist"] * side; reason = "TIMEOUT"
            else:
                exited = False
            if exited:
                trades.append(dict(symbol=symbol, module=module,
                                   side="long" if side == 1 else "short",
                                   entry_dt=pos["entry_dt"], exit_dt=dt[i],
                                   entry_px=pos["entry_px"], exit_px=expx,
                                   stop_dist=pos["stop_dist"], r=r, reason=reason, hold_h=bars_held))
                pos = None
        if pos is None and sig[i - 1]:
            sd = k * atr[i - 1]
            if sd > 0 and not np.isnan(sd):
                epx = float(o[i])
                pos = dict(entry_i=i, entry_dt=dt[i], entry_px=epx, stop_dist=sd,
                           sl=epx - side * sd, tp=epx + side * sd * target_r)
        i += 1
    if pos is not None:
        expx = float(c[n - 1]); r = (expx - pos["entry_px"]) / pos["stop_dist"] * side
        trades.append(dict(symbol=symbol, module=module, side="long" if side == 1 else "short",
                           entry_dt=pos["entry_dt"], exit_dt=dt[n - 1], entry_px=pos["entry_px"],
                           exit_px=expx, stop_dist=pos["stop_dist"], r=r, reason="END",
                           hold_h=n - 1 - pos["entry_i"]))
    return trades

# assets WITH drought coverage (USDJPY=2018, BTC=2021 -> excluded, no drought data)
ASSETS = ["US500.a", "USTEC.a", "XAUUSD.a", "AUDJPY.a", "GBPJPY.a", "EURUSD.a", "USDCHF.a"]

STOP_K = [1.0, 2.0]
RR     = [2.0, 3.0]
HOLD   = [0, 48]


def load_h1(symbol):
    df = pd.read_csv(DATA / f"{symbol}_H1.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("dt").reset_index(drop=True)
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df.high - df.low).abs(), (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    ch = df["close"].diff()
    gain = ch.clip(lower=0).rolling(14, min_periods=14).mean()
    loss = (-ch.clip(upper=0)).rolling(14, min_periods=14).mean()
    df["rsi14"] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    df["ema20"] = df["close"].ewm(span=20, adjust=False, min_periods=20).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    df["ema200"] = df["close"].ewm(span=200, adjust=False, min_periods=200).mean()
    df["ema50_slope"] = df["ema50"] - df["ema50"].shift(48)
    df["don_hi20"] = df["high"].rolling(20).max().shift(1)
    df["don_lo20"] = df["low"].rolling(20).min().shift(1)
    df["don_hi55"] = df["high"].rolling(55).max().shift(1)
    df["don_lo55"] = df["low"].rolling(55).min().shift(1)
    return df


def families(df):
    """return {name: (mask, side)}; side +1 long / -1 short."""
    up, dn = df["close"] > df["ema200"], df["close"] < df["ema200"]
    return {
        "don_break_L20": (df["close"] > df["don_hi20"], +1),
        "don_break_L55": (df["close"] > df["don_hi55"], +1),
        "don_break_S20": (df["close"] < df["don_lo20"], -1),
        "don_break_S55": (df["close"] < df["don_lo55"], -1),
        "pullback_L":    (up & (df["rsi14"] < 40) & (df["close"] > df["ema50"]), +1),
        "bounce_S":      (dn & (df["rsi14"] > 60) & (df["close"] < df["ema50"]), -1),
        "mom_L":         ((df["close"] > df["ema50"]) & (df["ema50_slope"] > 0), +1),
        "mom_S":         ((df["close"] < df["ema50"]) & (df["ema50_slope"] < 0), -1),
    }


def monthly_r(t):
    t = t.dropna(subset=["r_net"]).copy()
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    return t.set_index("exit_dt")["r_net"].resample("ME").sum()


# DEEP book monthly R for correlation
book = pd.read_csv(OUT / "output" / "portfolio_trades.csv")
book["exit_dt"] = pd.to_datetime(book["exit_dt"])
bm = monthly_r(book)


def arrays(df):
    return (df["open"].values, df["high"].values, df["low"].values, df["close"].values,
            df["atr14"].values, df["dt"].values)


# ── PARITY GATE: fast_sim must reproduce pbf.sim EXACTLY before we trust the brute-force ──
def _validate():
    df = load_h1("US500.a")
    o, h, l, c, atr, dt = arrays(df)
    checks = [("don_break_L20", families(df)["don_break_L20"], 1.0, 2.0, 0),
              ("pullback_L",    families(df)["pullback_L"],    2.0, 3.0, 48),
              ("mom_S",         families(df)["mom_S"],        1.0, 2.0, 48)]
    for nm, (mask, side), k, rr, hold in checks:
        m = mask.fillna(False)
        slow = pbf.apply_costs(pbf.sim(df, m, side, lambda r, _k=k: _k * r["atr14"], rr, hold,
                                       "US500.a", nm, allow_overlap=False))
        fast = pbf.apply_costs(fast_sim(o, h, l, c, atr, m.values, dt, side, k, rr, hold, "US500.a", nm))
        rs, rf = [t["r"] for t in slow], [t["r"] for t in fast]
        if len(rs) != len(rf) or not np.allclose(rs, rf, atol=1e-9, equal_nan=True):
            raise SystemExit(f"PARITY FAIL on {nm}: slow N={len(rs)} fast N={len(rf)} "
                             f"maxdiff={max((abs(a-b) for a,b in zip(rs,rf)), default='LEN')}")
        print(f"  parity OK  {nm:14} N={len(rs)}  (slow==fast)", flush=True)


print("validating fast engine vs pbf.sim ...", flush=True)
_validate()
print("PARITY PASS — fast engine is exact. running brute-force.\n", flush=True)

rows = []
t_all0 = time.time()
for symbol in ASSETS:
    t0 = time.time()
    df = load_h1(symbol)
    o, h, l, c, atr, dt = arrays(df)
    fam = families(df)
    n_cfg = 0
    for fname, (mask, side) in fam.items():
        m = mask.fillna(False).values
        for k in STOP_K:
            for rr in RR:
                for hold in HOLD:
                    trades = fast_sim(o, h, l, c, atr, m, dt, side, k, rr, hold, symbol,
                                      f"{fname}_k{k}_rr{rr}_h{hold}")
                    if not trades:
                        continue
                    t = pd.DataFrame(pbf.apply_costs(trades))
                    t["entry_dt"] = pd.to_datetime(t["entry_dt"]); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
                    r = t["r_net"]
                    if len(r) < 20:
                        continue
                    dq = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]["r_net"]
                    post = t[t.entry_dt >= POST]["r_net"]
                    sk, ku = skew_kurt(r.values)
                    j = pd.concat([bm.rename("b"), monthly_r(t).rename("c")], axis=1).dropna()
                    corr = float(j["b"].corr(j["c"])) if len(j) > 6 else np.nan
                    rows.append(dict(
                        asset=symbol, family=fname, side="L" if side == 1 else "S",
                        k=k, rr=rr, hold=hold, n=len(r),
                        win=float((r > 0).mean() * 100), avgR=float(r.mean()), sumR=float(r.sum()),
                        droughtN=len(dq), droughtAvgR=float(dq.mean()) if len(dq) else np.nan,
                        droughtSumR=float(dq.sum()),
                        postN=len(post), postAvgR=float(post.mean()) if len(post) else np.nan,
                        sharpe=per_trade_sharpe(r.values), skew=sk, kurt=ku, corr=corr))
                    n_cfg += 1
    print(f"  scanned {symbol:10} {n_cfg:3d} configs  ({time.time()-t0:4.1f}s)", flush=True)

res = pd.DataFrame(rows)
# DSR across the whole grid (multiple-testing penalty)
nt = len(res); srstd = float(res["sharpe"].dropna().std(ddof=1)) if nt > 1 else 0.0
res["dsr"] = res.apply(lambda r: deflated_sharpe_from_moments(
    r["sharpe"], r["n"], r["skew"], r["kurt"], nt, srstd)[0], axis=1)

# robustness: # of same-(asset,family) neighbours that are drought+
res["fam_pos_neighbours"] = res.groupby(["asset", "family"])["droughtSumR"].transform(lambda s: (s > 0).sum())

# GATES
g1 = (res.droughtSumR > 0) & (res.droughtAvgR > 0)
g2 = res.avgR > 0
g3 = res.postAvgR > 0
g4 = (res.n >= 40) & (res.droughtN >= 15)
g5 = res["corr"].abs() < 0.30
g6 = res.dsr > 0
res["survivor"] = g1 & g2 & g3 & g4 & g5 & g6

res = res.sort_values("droughtSumR", ascending=False)
res.round(3).to_csv(OUT / "drought_hunt_results.csv", index=False)

print("\n" + "=" * 110)
print(f"DROUGHT HUNT — {nt} configs across {len(ASSETS)} assets  ({time.time()-t_all0:.0f}s total)")
print("=" * 110)
print(f"  drought-positive (G1):                 {int(g1.sum())}")
print(f"  + generally sound full-period (G2):    {int((g1&g2).sum())}")
print(f"  + travels post-drought (G3):           {int((g1&g2&g3).sum())}")
print(f"  + tradeable (G4):                      {int((g1&g2&g3&g4).sum())}")
print(f"  + low corr to book (G5):               {int((g1&g2&g3&g4&g5).sum())}")
print(f"  + DSR-sane (G6)  = SURVIVORS:           {int(res.survivor.sum())}")

cols = ["asset", "family", "side", "k", "rr", "hold", "n", "win", "avgR", "droughtN",
        "droughtAvgR", "droughtSumR", "postAvgR", "corr", "dsr", "fam_pos_neighbours"]
print("\n--- TOP 15 by drought SumR (all configs) ---")
print(res[cols].head(15).round(3).to_string(index=False))

surv = res[res.survivor]
print(f"\n--- SURVIVORS ({len(surv)}) — cleared ALL 6 gates ---")
if len(surv):
    print(surv[cols].round(3).to_string(index=False))
else:
    print("  NONE. No signal pays the drought AND travels AND diversifies. Honest null (so far).")
print(f"\nwrote {OUT/'drought_hunt_results.csv'}")
