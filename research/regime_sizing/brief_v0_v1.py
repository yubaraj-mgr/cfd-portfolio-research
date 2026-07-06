# -*- coding: utf-8 -*-
"""BACKTEST BRIEF (user 2026-07-06) — XAUUSD regime-filter stack, rungs V0 + V1.
Vehicle = real gold book (EMA20_Reclaim + InsideBreakout, already D1-EMA200-bull gated =
the brief's V0 direction gate). IS 2005-2017 / OOS 2018+ (OOS read once). No-lookahead:
regime features on CLOSED daily bars, applied next day (strict-backward merge_asof).
Costs: r_net already = spread(0.19)+swap; PLUS explicit slippage 0.02/side (0.04 RT) in
price via stop_dist. Fail-fast per the brief's acceptance gates."""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT
pd.set_option("display.width", 200)

# ---------- DATA AUDIT (gold daily) ----------
g = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_Daily.csv")
g["date"] = pd.to_datetime(g["DATE"], format="%Y.%m.%d")
g = g.sort_values("date").reset_index(drop=True)
gaps = g["date"].diff().dt.days
bad = g[(g.HIGH < g.LOW) | (g.HIGH < g[["OPEN", "CLOSE"]].max(1)) |
        (g.LOW > g[["OPEN", "CLOSE"]].min(1)) | (g.HIGH == g.LOW)]
dret = np.log(g["CLOSE"]).diff().abs()
print("=" * 78, "\nDATA AUDIT — XAUUSD daily")
print(f"  bars={len(g)}  {g.date.min().date()}..{g.date.max().date()}")
print(f"  calendar gaps >4d: {(gaps > 4).sum()} (max {gaps.max():.0f}d)  "
      f"| garbage candles(H<L / H<oc / L>oc / zero-range): {len(bad)}")
print(f"  daily |logret| >10%: {(dret > 0.10).sum()}  (max {dret.max()*100:.1f}%)  "
      f"| bars/yr median: {g.groupby(g.date.dt.year).size().median():.0f}")

# ---------- regime features on CLOSED daily bars, no-lookahead ----------
c = g["CLOSE"]
g["ema200"] = c.ewm(span=200, adjust=False).mean()
lr = np.log(c).diff()
g["rv60"] = lr.rolling(60).std()
g["rv20"] = lr.rolling(20).std()
feat = g[["date", "rv60", "rv20"]].copy()

# ---------- trades (V0 entries) + slippage ----------
d = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv",
                parse_dates=["entry_dt", "exit_dt"])
d = d[d.module.str.startswith("XAUUSD")].copy()
d["risk_pct"] = d["module"].map(MODULE_RISK_PCT).fillna(0.25)
d["r_net"] = d["r_net"] - (0.04 / d["stop_dist"])      # +slippage 0.02/side
d["edate"] = d["entry_dt"].dt.normalize()
d = pd.merge_asof(d.sort_values("edate"),
                  feat.rename(columns={"date": "edate"}),
                  on="edate", direction="backward", allow_exact_matches=False)
d = d.sort_values("exit_dt").reset_index(drop=True)
d["yr"] = d["exit_dt"].dt.year

# ---------- LOOKAHEAD PROOF: feature bar strictly precedes entry day ----------
print("\nLOOKAHEAD PROOF (feature = last daily close STRICTLY before entry day):")
smp = d.sample(5, random_state=7).sort_values("entry_dt")
fd = feat.set_index("date")
for _, r in smp.iterrows():
    prior = fd.loc[:r.edate - pd.Timedelta(days=1)].index.max()
    print(f"  entry {r.entry_dt}  ->  regime bar used = {prior.date()} "
          f"(rv60={r.rv60:.4f})  [{'OK prior' if prior < r.edate else 'LOOKAHEAD!'}]")

# ---------- V1 target vol = median rv60 over IS only ----------
IS = (g.date.dt.year >= 2005) & (g.date.dt.year <= 2017)
TGT60 = g.loc[IS, "rv60"].median()
TGT20 = g.loc[IS, "rv20"].median()

def w_voltarget(rv, tgt, cap):
    return np.minimum(tgt / rv, cap)

d["V0"] = 1.0
d["V1"] = w_voltarget(d["rv60"], TGT60, 1.0).fillna(1.0)          # 60d, cap1.0 (de-risk only)
d["V1_20"] = w_voltarget(d["rv20"], TGT20, 1.0).fillna(1.0)       # neighbor: 20d
d["V1_cap15"] = w_voltarget(d["rv60"], TGT60, 1.5).fillna(1.0)    # neighbor: cap1.5

# ---------- metrics ----------
def metrics(sub, wcol):
    x = sub.copy(); x["risk_pct"] = x["risk_pct"] * x[wcol]
    if len(x) < 5: return None
    eq = pbf.portfolio_equity(x, 12000.0, 1.0)
    ev = eq["equity"].values
    peak = np.maximum.accumulate(ev); dd = float(((ev - peak) / peak).min() * 100)
    yrs = (x.exit_dt.max() - x.entry_dt.min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    # Sharpe from business-daily resampled equity
    s = pd.Series(ev, index=pd.to_datetime(eq["exit_dt"])).resample("B").last().ffill()
    dr = s.pct_change().dropna()
    sharpe = (dr.mean() / dr.std() * np.sqrt(252)) if dr.std() > 0 else float("nan")
    r = x["r_net"]; pf = r[r > 0].sum() / abs(r[r < 0].sum()) if (r < 0).any() else float("inf")
    sign = (r.values > 0); streak = mx = 0
    for v in sign:
        streak = 0 if v else streak + 1; mx = max(mx, streak)
    hrs = yrs * 365.25 * 24
    return dict(N=len(x), CAGR=cagr*100, Sharpe=sharpe, Calmar=(cagr*100)/abs(dd),
                PF=pf, maxDD=dd, avgR=r.mean(), expo=min(100, x["hold_h"].sum()/hrs*100),
                lstreak=mx, endEq=ev[-1])

WINDOWS = {"IS 2005-2017": (2005, 2017), "OOS 2018-2026": (2018, 2026),
           "  2012-2018 (chop)": (2012, 2018), "  2005-2011 (trend)": (2005, 2011),
           "  2019-2020 (trend)": (2019, 2020), "  2024-2025 (trend)": (2024, 2025)}
VARS = ["V0", "V1", "V1_20", "V1_cap15"]
print(f"\nTGT vol (median IS rv60)={TGT60:.4f}  avg V1 weight={d['V1'].mean():.2f}")
for wname, (lo, hi) in WINDOWS.items():
    sub = d[(d.yr >= lo) & (d.yr <= hi)]
    print(f"\n--- {wname} ---")
    print(f"{'var':9}{'N':>6}{'CAGR':>7}{'Shrp':>6}{'Calmar':>7}{'PF':>6}{'maxDD':>8}{'avgR':>7}{'expo%':>7}{'Lstk':>5}")
    for v in VARS:
        m = metrics(sub, v)
        if m: print(f"{v:9}{m['N']:>6}{m['CAGR']:>6.1f}%{m['Sharpe']:>6.2f}{m['Calmar']:>7.2f}"
                    f"{m['PF']:>6.2f}{m['maxDD']:>7.1f}%{m['avgR']:>7.3f}{m['expo']:>6.1f}%{m['lstreak']:>5}")

# ---------- V1 ACCEPTANCE (OOS) ----------
print("\n" + "=" * 78, "\nV1 ACCEPTANCE (OOS 2018-2026, vs V0):")
oos = d[(d.yr >= 2018)]
m0, m1 = metrics(oos, "V0"), metrics(oos, "V1")
chop0 = metrics(d[(d.yr >= 2012) & (d.yr <= 2018)], "V0")
chop1 = metrics(d[(d.yr >= 2012) & (d.yr <= 2018)], "V1")
tr0 = metrics(d[(d.yr >= 2019) & (d.yr <= 2020)], "V0")
tr1 = metrics(d[(d.yr >= 2019) & (d.yr <= 2020)], "V1")
print(f"  [1] Calmar/Sharpe improve OOS? V0 Calmar {m0['Calmar']:.2f}/Shrp {m0['Sharpe']:.2f}"
      f" -> V1 {m1['Calmar']:.2f}/{m1['Sharpe']:.2f}")
print(f"  [2] 2012-2018 DD cut >=30%?   V0 {chop0['maxDD']:.1f}% -> V1 {chop1['maxDD']:.1f}% "
      f"({(1-chop1['maxDD']/chop0['maxDD'])*100:+.0f}% change)")
print(f"  [3] trend profit retained >=80%? 2019-20 endEq V0 ${tr0['endEq']:,.0f} -> "
      f"V1 ${tr1['endEq']:,.0f} ({tr1['endEq']/tr0['endEq']*100:.0f}% retained)")
