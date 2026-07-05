# -*- coding: utf-8 -*-
"""3-DOOR gold system, DAILY. Test each SOLO, then combine survivors (collision + 1% cap + MC).
Door1 55d breakout; Door2 pullback-to-EMA20 in uptrend; Door3 panic-dip (3 lower closes) in uptrend.
Clean daily gold 2004-2026, real costs via pbf.apply_costs, no-lookahead + gap fills + entry-bar stop."""
import sys, pathlib, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); import portfolio_backtest_full as pbf
SYM = "XAUUSD.a"; SP = pbf.SPREAD_PRICE[SYM]; BUF = 2 * SP
df = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / "XAUUSD.a_Daily.csv")
df.columns = [c.lower() for c in df.columns]
df["dt"] = pd.to_datetime(df["date"].astype(str).str.replace(".", "-", regex=False))
df = df.sort_values("dt").reset_index(drop=True)
O, H, L, C, dt = df.open.values, df.high.values, df.low.values, df.close.values, df.dt.values
tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0] - L[0]
ATR = pd.Series(tr).rolling(20).mean().values
EMA20 = pd.Series(C).ewm(span=20, adjust=False).mean().values
EMA50 = pd.Series(C).ewm(span=50, adjust=False).mean().values
SMA200 = pd.Series(C).rolling(200).mean().values
n = len(df)


def manage(ei, entry, risk, exit_mode, ll):
    stop = entry - risk; k = ei; pend = None
    while k < n:
        if L[k] <= stop:
            return (min(stop, O[k]) if O[k] < stop else stop), k, "SL"
        if pend:
            return O[k], k, pend
        if exit_mode == "trail20":
            if not np.isnan(ll[k]) and C[k] < ll[k]: pend = "TRAIL"
        else:
            if C[k] > EMA20[k]: pend = "EMA"
            elif (k - ei) >= 15: pend = "TIME"
        k += 1
    return C[n - 1], n - 1, "END"


def sim(setup, buystop_of, valid, exit_mode, atrm=2.0, ll_n=20, resting=False, hh=None):
    ll = pd.Series(L).rolling(ll_n).min().shift(1).values
    trades = []; i = 210
    while i < n:
        if resting:                                   # Door1: resting breakout order
            if np.isnan(hh[i]) or ATR[i - 1] <= 0: i += 1; continue
            bs = hh[i] + BUF
            if H[i] < bs: i += 1; continue
            j = i
        else:                                         # Door2/3: setup-triggered
            if not setup[i]: i += 1; continue
            bs = H[i] + BUF; j = None
            for jj in range(i + 1, min(i + 1 + valid, n)):
                if H[jj] >= bs: j = jj; break
            if j is None: i += 1; continue
        if ATR[j - 1] <= 0: i = j + 1; continue
        entry = max(bs, O[j]); risk = atrm * ATR[j - 1]
        xpx, xi, why = manage(j, entry, risk, exit_mode, ll)
        trades.append(dict(symbol=SYM, side="long", stop_dist=risk, entry_px=entry,
                           entry_dt=pd.Timestamp(dt[j]), exit_dt=pd.Timestamp(dt[xi]), reason=why,
                           r=(entry and (xpx - entry) / risk)))
        i = xi + 1
    return pd.DataFrame(pbf.apply_costs(trades))


hh55 = pd.Series(H).rolling(55).max().shift(1).values
d1 = sim(None, None, None, "trail20", resting=True, hh=hh55)
reg = C > SMA200
setup2 = reg & (L <= EMA20 + 0.25 * ATR)
lc = (np.r_[False, C[1:] < C[:-1]])
setup3 = reg & lc & np.r_[False, lc[:-1]] & np.r_[False, False, lc[:-2]]
d2 = sim(setup2, None, 3, "trail20")
d3 = sim(setup3, None, 2, "ema20time")


def audit(t, tag):
    r = t.r_net.values; l = r[r < 0]; pf = r[r > 0].sum() / abs(l.sum()) if l.sum() < 0 else 9.99
    eq = np.cumsum(r); dd = float((eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min())
    ls = mx = 0
    for x in r: ls = ls + 1 if x < 0 else 0; mx = max(mx, ls)
    yr = t.exit_dt.dt.year
    print(f"\n== {tag} ==  n={len(t)} win%={100*(r>0).mean():.1f} PF={pf:.2f} avgR={r.mean():+.3f} "
          f"totR={r.sum():.1f} maxDD={dd:.1f}R streak={mx}")
    print("  yr: " + " ".join(f"{y}:{t.r_net[yr==y].sum():+.0f}" for y in range(int(yr.min()), int(yr.max()) + 1)))
    for nm, a, b in [("train<=22", 2004, 2022), ("test23-24", 2023, 2024), ("fwd25-26", 2025, 2026)]:
        m = (yr >= a) & (yr <= b)
        if m.sum(): print(f"    {nm} n={m.sum()} avgR={t.r_net[m].mean():+.3f} totR={t.r_net[m].sum():+.1f}")
    for mult in (2, 3):
        rn = r - (mult - 1) * np.array([SP / s for s in t.stop_dist.values]); ll_ = rn[rn < 0]
        print(f"    {mult}x spread: totR {rn.sum():.1f} PF {rn[rn>0].sum()/abs(ll_.sum()):.2f}")
    return pf, r.sum(), dd


audit(d1, "DOOR1 55d breakout")
p2, _, _ = audit(d2, "DOOR2 pullback EMA20 (uptrend)")
p3, _, _ = audit(d3, "DOOR3 panic dip 3-lower-closes (uptrend)")

print("\n-- DOOR2 param neighbors (EMA / tol / valid): totR/PF/n --")
for ema, en in [("20", EMA20), ("50", EMA50)]:
    for tol in (0.0, 0.25, 0.5):
        s = (C > SMA200) & (L <= en + tol * ATR)
        tt = sim(s, None, 3, "trail20"); rr = tt.r_net.values; ll_ = rr[rr < 0]
        print(f"  EMA{ema} tol{tol}: totR {rr.sum():6.1f} PF {rr[rr>0].sum()/abs(ll_.sum()) if ll_.sum()<0 else 9.99:.2f} n={len(tt)}")

# ---- COMBINE survivors (PF>1.3) with collision + 1% cap ----
survivors = [(nm, t) for nm, t, p in [("D1", d1, audit is None or 1)] ]  # placeholder
cands = {"D1": d1, "D2": d2, "D3": d3}
pfs = {"D1": audit and 0}  # recompute below
def pf_of(t):
    r = t.r_net.values; l = r[r < 0]; return r[r > 0].sum() / abs(l.sum()) if l.sum() < 0 else 9.99
surv = {k: v for k, v in cands.items() if pf_of(v) > 1.3}
print(f"\nSURVIVORS (PF>1.3): {list(surv)}")
allt = []
for k, v in surv.items():
    for _, row in v.iterrows():
        allt.append((row.entry_dt, row.exit_dt, row.r_net, k))
allt.sort(key=lambda x: x[0])
openp = []; acc = []
for edt, xdt, rn, k in allt:
    openp = [o for o in openp if o[1] > edt]
    if k in ("D2", "D3") and any(o[3] in ("D2", "D3") for o in openp): continue   # collision
    if len(openp) >= 2: continue                                                   # 1% cap (2x0.5%)
    openp.append((edt, xdt, rn, k)); acc.append((xdt, rn, k))
acc.sort(key=lambda x: x[0]); rr = np.array([a[1] for a in acc])
eq = np.cumsum(rr); dd = float((eq - np.maximum.accumulate(np.r_[0, eq])[1:]).min())
pf = rr[rr > 0].sum() / abs(rr[rr < 0].sum())
print(f"COMBINED (collision+1% cap): n={len(acc)} totR={rr.sum():.1f} PF={pf:.2f} maxDD={dd:.1f}R "
      f"win%={100*(rr>0).mean():.1f}  (kept {len(acc)} of {len(allt)} signals)")
rng = np.random.default_rng(3); mcdd = np.empty(3000)
for i in range(3000):
    e = np.cumsum(rng.permutation(rr)); mcdd[i] = (e - np.maximum.accumulate(np.r_[0, e])[1:]).min()
print(f"  Monte-Carlo shuffled maxDD: median {np.median(mcdd):.1f}R  95th-worst {np.percentile(mcdd,5):.1f}R")
