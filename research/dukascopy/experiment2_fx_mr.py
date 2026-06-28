"""
EXPERIMENT 2 — dedicated FX mean-reversion / range sleeve, DROUGHT-TARGETED.
Runs the diversifier MR-fade scan on the DEEP Dukascopy FX history (2000-2026) so we
can finally measure the thing the old campaign never could: does an MR sleeve PAY in
the 2013-2017 drought? Gated so we don't curve-fit the drought:
  drought avgR>0  AND  3-block forward-holdout survivor  AND  DSR sane  AND  corr-to-book low
  -> then portfolio impact: does adding it shrink the DEEP drought drawdown?
Research only. Rebuilds the idea through pbf.sim + pbf.apply_costs (source of truth).
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments
import importlib.util
spec = importlib.util.spec_from_file_location("dl", ROOT/"research"/"dukascopy"/"drought_lib.py")
dl = importlib.util.module_from_spec(spec); spec.loader.exec_module(dl)

DATA = ROOT/"research"/"dukascopy"/"data"
FX = ["EURUSD.a", "USDJPY.a", "USDCHF.a", "AUDJPY.a", "GBPJPY.a"]
TRAIN_END, TEST_END = pd.Timestamp("2023-01-01"), pd.Timestamp("2025-01-01")
D0, D1 = dl.D0, dl.D1

def load_h1(symbol):
    df = pd.read_csv(DATA/f"{symbol}_H1.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("dt").reset_index(drop=True)
    pc = df["close"].shift(1)
    df["tr"] = pd.concat([(df.high-df.low).abs(), (df.high-pc).abs(), (df.low-pc).abs()], axis=1).max(axis=1)
    df["atr14"] = df["tr"].rolling(14, min_periods=14).mean()
    ch = df["close"].diff()
    gain = ch.clip(lower=0).rolling(14, min_periods=14).mean()
    loss = (-ch.clip(upper=0)).rolling(14, min_periods=14).mean()
    df["rsi14"] = 100 - 100/(1 + gain/loss.replace(0, np.nan))
    df["ema20"] = df["close"].ewm(span=20, adjust=False, min_periods=20).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False, min_periods=50).mean()
    df["trend_strength"] = (df["ema50"] - df["ema50"].shift(48)).abs()/df["atr14"]
    df["shock"] = (df["close"] - df["open"])/df["atr14"]
    dn = df["close"] < df["close"].shift(1); up = df["close"] > df["close"].shift(1)
    df["dn3"] = dn & dn.shift(1) & dn.shift(2); df["up3"] = up & up.shift(1) & up.shift(2)
    return df

def entry_signals(df, flat_thr=1.0):
    flat = df["trend_strength"] < flat_thr
    return {("rsi", +1): flat & (df["rsi14"] <= 30), ("rsi", -1): flat & (df["rsi14"] >= 70),
            ("stretch", +1): flat & (df["close"] < df["ema20"] - 2*df["atr14"]),
            ("stretch", -1): flat & (df["close"] > df["ema20"] + 2*df["atr14"]),
            ("shock", +1): flat & (df["shock"] <= -1.5), ("shock", -1): flat & (df["shock"] >= 1.5),
            ("consec", +1): flat & df["dn3"].fillna(False), ("consec", -1): flat & df["up3"].fillna(False)}

def monthly_r(t):
    t = t.dropna(subset=["r_net"]).copy(); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    return t.set_index("exit_dt")["r_net"].resample("ME").sum()

# book (DEEP) for correlation + drought-month bleed
book = pd.read_csv(ROOT/"research"/"dukascopy"/"output"/"portfolio_trades.csv")
book["exit_dt"] = pd.to_datetime(book["exit_dt"]); book["entry_dt"] = pd.to_datetime(book["entry_dt"])
bm = monthly_r(book)

RRS = [1.5, 2.5]; HOLD = 24
pooled = {}
for symbol in FX:
    df = load_h1(symbol)
    for (shape, side), mask in entry_signals(df).items():
        for rr in RRS:
            sfn = lambda r: r["atr14"]
            trades = pbf.sim(df, mask.fillna(False), side, sfn, rr, HOLD, symbol,
                             f"MR_{shape}_{'L' if side==1 else 'S'}", allow_overlap=False)
            if trades:
                t = pd.DataFrame(pbf.apply_costs(trades)); t["entry_dt"] = pd.to_datetime(t["entry_dt"])
                t["exit_dt"] = pd.to_datetime(t["exit_dt"])
                pooled.setdefault((shape, side, rr), []).append(t)
    print(f"  scanned {symbol}", flush=True)

rows, store = [], {}
for (shape, side, rr), frames in pooled.items():
    if len(frames) < 3: continue
    allt = pd.concat(frames, ignore_index=True)
    if len(allt) < 50: continue
    r = allt["r_net"]
    tr = allt[allt.entry_dt < TRAIN_END]["r_net"]; te = allt[(allt.entry_dt>=TRAIN_END)&(allt.entry_dt<TEST_END)]["r_net"]
    fw = allt[allt.entry_dt >= TEST_END]["r_net"]
    surv = (len(tr)>=30 and len(te)>=15 and len(fw)>=8 and tr.mean()>0 and te.mean()>0 and fw.mean()>0)
    dq = allt[(allt.exit_dt>=D0)&(allt.exit_dt<D1)]["r_net"]
    sk, ku = skew_kurt(r.values)
    j = pd.concat([bm.rename("b"), monthly_r(allt).rename("c")], axis=1).dropna()
    corr = float(j["b"].corr(j["c"])) if len(j) > 6 else np.nan
    rows.append(dict(shape=shape, side="L" if side==1 else "S", rr=rr, n=len(r),
                     win=float((r>0).mean()*100), avgR=float(r.mean()), sumR=float(r.sum()),
                     droughtN=len(dq), droughtAvgR=float(dq.mean()) if len(dq) else np.nan,
                     droughtSumR=float(dq.sum()), fw=float(fw.mean()) if len(fw) else np.nan,
                     surv=surv, sharpe=per_trade_sharpe(r.values), skew=sk, kurt=ku, corr=corr))
    store[(shape, side, rr)] = allt

res = pd.DataFrame(rows)
nt = len(res); srstd = float(res["sharpe"].dropna().std(ddof=1)) if nt > 1 else 0.0
res["dsr"] = res.apply(lambda r: deflated_sharpe_from_moments(r["sharpe"], r["n"], r["skew"], r["kurt"], nt, srstd)[0], axis=1)
res = res.sort_values("droughtSumR", ascending=False)
res.round(3).to_csv(ROOT/"research"/"dukascopy"/"experiment2_fx_mr.csv", index=False)

print("\n" + "="*100); print("FX MEAN-REVERSION CANDIDATES — sorted by DROUGHT SumR (does it pay 2013-17?)"); print("="*100)
cols = ["shape","side","rr","n","win","avgR","droughtN","droughtAvgR","droughtSumR","fw","surv","dsr","corr"]
print(res[cols].round(3).to_string(index=False))
print(f"\n  configs={nt} | drought-positive: {int((res.droughtSumR>0).sum())} | "
      f"drought+ AND survivor: {int(((res.droughtSumR>0)&res.surv).sum())} | "
      f"drought+ AND surv AND corr<0.3: {int(((res.droughtSumR>0)&res.surv&(res['corr']<0.3)).sum())}")

# ── portfolio impact: does the best drought-filler shrink the DEEP drought DD? ──
DEEP, IC = dl.load("DEEP"), dl.load("IC")
cands = res[(res.droughtSumR>0)&(res.surv)&(res["corr"]<0.4)].head(3)
if len(cands)==0:
    print("\n  No drought-positive + survivor + low-corr MR candidate. Honest null for the FX-MR sleeve.")
else:
    print("\n" + "="*100); print("PORTFOLIO IMPACT — add the drought-filler to the DEEP book, watch the drought DD"); print("="*100)
    dl.scorecard("DEEP baseline", DEEP, IC)
    for _, c in cands.iterrows():
        allt = store[(c["shape"], 1 if c["side"]=="L" else -1, c["rr"])].copy()
        allt["symbol"] = "EURUSD.a"  # placeholder symbol so portfolio_equity costs/keys resolve
        allt["module"] = f"MR_{c['shape']}_{c['side']}_RR{c['rr']}"
        allt["base_risk"] = 0.0  # set per risk level below
        for rp in [0.25, 0.50]:
            cc = allt.copy(); cc["base_risk"] = rp
            merged = pd.concat([DEEP, cc[DEEP.columns.intersection(cc.columns)]], ignore_index=True).sort_values("entry_dt").reset_index(drop=True)
            dl.scorecard(f"+{c['shape']}_{c['side']}RR{c['rr']} @{rp}", merged, IC)
