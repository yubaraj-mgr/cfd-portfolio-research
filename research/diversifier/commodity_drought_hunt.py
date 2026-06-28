"""
COMMODITY DROUGHT HUNT — the untested angle: deep commodity history (2010-2026) over the
2013-2017 drought, where the biggest UNCORRELATED moves of the era live:
  Brent -75% / WTI -70% (2014-16 oil crash)   Copper -48%   NatGas -50%.

Crude/copper/natgas were only ever tested on 2018+ data (drought never seen). This hunts
them through the parity-validated fast_sim, scored on the drought, with the EXECUTION-COST
GATE BAKED IN FROM THE START (the gold lesson): every config is costed at a realistic spread
AND stress-tested at 2x and 3x. A config that only survives at zero cost is treated as null.

Gates: drought net>0 (at realistic cost) AND full net>0 AND |corr-to-book|<0.30 AND n>=40 AND
droughtN>=15 AND survives 2x cost stress AND DSR>0. Survivors -> portfolio impact.
Research only.
"""
import pathlib, sys, time
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments
import importlib.util
def imp(n, r):
    s = importlib.util.spec_from_file_location(n, ROOT / r); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
H = imp("dh", "research/dukascopy/drought_hunt_helpers.py")
dl = imp("dl", "research/dukascopy/drought_lib.py")

DATA = ROOT / "research" / "diversifier" / "commodity_deep_data"
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01"); POST = pd.Timestamp("2018-01-01")
# realistic round-trip spread in PRICE per symbol (Dukascopy hist spread col is 0 -> use real CFD spreads)
SPREAD = {"WTI": 0.05, "BRENT": 0.05, "COPPER": 0.010, "NATGAS": 0.010}
ASSETS = ["WTI", "BRENT", "COPPER", "NATGAS"]   # cover the drought (Sugar/Platinum start too late)
STOP_K, RR, HOLD = [1.0, 2.0], [2.0, 3.0], [0, 48]


def load(sym):
    df = pd.read_csv(DATA / f"{sym}_H1.csv"); df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], errors="coerce")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["dt", "close"]).sort_values("dt").reset_index(drop=True)
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df.high - df.low).abs(), (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    ch = df["close"].diff()
    g = ch.clip(lower=0).rolling(14, min_periods=14).mean(); ls = (-ch.clip(upper=0)).rolling(14, min_periods=14).mean()
    df["rsi14"] = 100 - 100 / (1 + g / ls.replace(0, np.nan))
    df["ema50"] = df["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    df["ema200"] = df["close"].ewm(span=200, adjust=False, min_periods=200).mean()
    df["ema50_slope"] = df["ema50"] - df["ema50"].shift(48)
    df["don_hi20"] = df["high"].rolling(20).max().shift(1); df["don_lo20"] = df["low"].rolling(20).min().shift(1)
    df["don_hi55"] = df["high"].rolling(55).max().shift(1); df["don_lo55"] = df["low"].rolling(55).min().shift(1)
    return df


def fams(df):
    up, dn = df["close"] > df["ema200"], df["close"] < df["ema200"]
    return {"don_break_L20": (df["close"] > df["don_hi20"], +1), "don_break_L55": (df["close"] > df["don_hi55"], +1),
            "don_break_S20": (df["close"] < df["don_lo20"], -1), "don_break_S55": (df["close"] < df["don_lo55"], -1),
            "pullback_L": (up & (df["rsi14"] < 40) & (df["close"] > df["ema50"]), +1),
            "bounce_S": (dn & (df["rsi14"] > 60) & (df["close"] < df["ema50"]), -1),
            "mom_L": ((df["close"] > df["ema50"]) & (df["ema50_slope"] > 0), +1),
            "mom_S": ((df["close"] < df["ema50"]) & (df["ema50_slope"] < 0), -1)}


def monthly_r(t):
    t = t.dropna(subset=["r_net"]).copy(); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    return t.set_index("exit_dt")["r_net"].resample("ME").sum()


book = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv")
book["exit_dt"] = pd.to_datetime(book["exit_dt"]); bm = monthly_r(book)

rows = []
for sym in ASSETS:
    t0 = time.time(); df = load(sym); spr = SPREAD[sym]
    o, h, l, c, atr, dt = (df["open"].values, df["high"].values, df["low"].values, df["close"].values, df["atr14"].values, df["dt"].values)
    nf = 0
    for fname, (mask, side) in fams(df).items():
        m = mask.fillna(False).values
        for k in STOP_K:
            for rr in RR:
                for hold in HOLD:
                    tr = H.fast_sim(o, h, l, c, atr, m, dt, side, k, rr, hold, sym, fname)
                    if len(tr) < 20: continue
                    t = pd.DataFrame(tr); t["entry_dt"] = pd.to_datetime(t["entry_dt"]); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
                    sd = t["stop_dist"].values; gr = t["r"].values
                    def netsum(mult, mask2=None):
                        rn = gr - (spr * mult) / sd
                        s = pd.Series(rn, index=t.index)
                        return s if mask2 is None else s[mask2]
                    t["r_net"] = gr - spr / sd          # 1x cost is the headline
                    drmask = (t.exit_dt >= D0) & (t.exit_dt < D1)
                    dr1 = t["r_net"][drmask].sum(); dr2 = netsum(2.0)[drmask].sum(); dr3 = netsum(3.0)[drmask].sum()
                    full1 = t["r_net"].sum()
                    post = t[t.entry_dt >= POST]["r_net"]
                    sk, ku = skew_kurt(t["r_net"].values); shp = per_trade_sharpe(t["r_net"].values)
                    j = pd.concat([bm.rename("b"), monthly_r(t).rename("c")], axis=1).dropna()
                    corr = float(j["b"].corr(j["c"])) if len(j) > 6 else np.nan
                    rows.append(dict(asset=sym, family=fname, side="L" if side == 1 else "S", k=k, rr=rr, hold=hold,
                                     n=len(t), win=float((t["r_net"] > 0).mean() * 100), full_net=full1,
                                     droughtN=int(drmask.sum()), drought_net=dr1, drought_2x=dr2, drought_3x=dr3,
                                     postAvg=float(post.mean()) if len(post) else np.nan, corr=corr, sharpe=shp, skew=sk, kurt=ku))
                    nf += 1
    print(f"  {sym:8} {nf:3d} configs  ({time.time()-t0:.1f}s)", flush=True)

res = pd.DataFrame(rows)
nt = len(res); srstd = float(res["sharpe"].dropna().std(ddof=1)) if nt > 1 else 0.0
res["dsr"] = res.apply(lambda r: deflated_sharpe_from_moments(r["sharpe"], r["n"], r["skew"], r["kurt"], nt, srstd)[0], axis=1)
g1 = res.drought_net > 0; g2 = res.full_net > 0; g3 = res["corr"].abs() < 0.30
g4 = (res.n >= 40) & (res.droughtN >= 15); g5 = res.drought_2x > 0; g6 = res.dsr > 0
res["survivor"] = g1 & g2 & g3 & g4 & g5 & g6
res = res.sort_values("drought_net", ascending=False)
res.round(3).to_csv(ROOT / "research/diversifier/commodity_drought_results.csv", index=False)

print("\n" + "=" * 112)
print(f"COMMODITY DROUGHT HUNT — {nt} configs, REAL spread (WTI/Brent $0.05, Copper/NatGas $0.01)")
print("=" * 112)
print(f"  drought+ @1x cost:            {int(g1.sum())}")
print(f"  + full-period+:               {int((g1&g2).sum())}")
print(f"  + low corr to book (<0.30):   {int((g1&g2&g3).sum())}")
print(f"  + tradeable (n>=40):          {int((g1&g2&g3&g4).sum())}")
print(f"  + SURVIVES 2x cost stress:    {int((g1&g2&g3&g4&g5).sum())}")
print(f"  + DSR>0  = SURVIVORS:          {int(res.survivor.sum())}")
cols = ["asset","family","side","k","rr","hold","n","win","full_net","droughtN","drought_net","drought_2x","drought_3x","postAvg","corr","dsr"]
print("\n--- TOP 12 by drought net (real cost) ---")
print(res[cols].head(12).round(2).to_string(index=False))
surv = res[res.survivor]
print(f"\n--- SURVIVORS ({len(surv)}) — drought+ AND full+ AND low-corr AND survives 2x cost AND DSR>0 ---")
print(surv[cols].round(2).to_string(index=False) if len(surv) else "  NONE.")
print(f"\nwrote commodity_drought_results.csv")
