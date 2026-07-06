# -*- coding: utf-8 -*-
"""WHY did the gold EMA20_Reclaim fail on Nasdaq, and can we FIND a Nasdaq setup? Diagnose by
measuring how far each reclaim entry RUNS (max favorable excursion in stop-units = R), gold vs
Nasdaq, same 2024-26 window. A high-RR system only works if entries reach high R often. Then sweep
RR on Nasdaq with a TRAIN(<=2025)/TEST(2026) split to see if any RR is real or just bull curve-fit."""
import pathlib
import sys
import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "research" / "mini_v5"))


def load_h1(fn):
    df = pd.read_csv(ROOT / "research" / "dukascopy" / "data" / fn)
    df.columns = [c.lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"].str.replace(".", "-", regex=False) + " " + df["time"])
    return df.sort_values("dt").reset_index(drop=True)


def peakR_for_entries(h, ent_idx, entry_px, stopdist, horizon=500):
    """max favorable excursion in R (stop-units) reached before the stop, per entry."""
    H, L = h.high.values, h.low.values; nb = len(h); out = np.full(len(ent_idx), np.nan)
    for j in range(len(ent_idx)):
        a = ent_idx[j]; sd = stopdist[j]
        if sd <= 0 or a >= nb:
            continue
        stop = entry_px[j] - sd; pk = entry_px[j]
        for k in range(a + 1, min(a + horizon, nb)):
            if L[k] <= stop:
                break
            pk = max(pk, H[k])
        out[j] = (pk - entry_px[j]) / sd
    return out


# ---- Nasdaq EMA20_Reclaim entries (regenerate signal) ----
nq = load_h1("USTEC.a_H1.csv")
O, H, L, C = nq.open.values, nq.high.values, nq.low.values, nq.close.values
ema20 = pd.Series(C).ewm(span=20, adjust=False).mean().values
tr = np.maximum(H - L, np.maximum(np.abs(H - np.roll(C, 1)), np.abs(L - np.roll(C, 1)))); tr[0] = H[0]-L[0]
atr14 = pd.Series(tr).ewm(alpha=1/14, adjust=False).mean().values
nq["date_"] = nq["dt"].dt.date
d1 = nq.groupby("date_").agg(h=("high","max"), l=("low","min"), c=("close","last")).reset_index()
d1["ema200"] = d1.c.ewm(span=200, adjust=False).mean(); d1["bull"] = (d1.c > d1.ema200) & (d1.ema200 > d1.ema200.shift(10))
nq = nq.join(d1.set_index("date_")[["bull"]].shift(1), on="date_")
bull = nq["bull"].fillna(False).values.astype(bool)
sig = bull & (L <= ema20) & (C > ema20) & (C > O)
idx = np.where(sig)[0]; idx = idx[idx >= 210]
ndt = nq["dt"].values[idx]; keep = ndt >= np.datetime64("2024-01-01")
idx = idx[keep]
nq_pk = peakR_for_entries(nq, idx, C[idx], np.maximum(1.25 * atr14[idx], 1e-6))
nq_yr = pd.DatetimeIndex(nq["dt"].values[idx]).year

# ---- Gold EMA20_Reclaim entries (from frozen ledger) walked on gold H1 ----
from build_pressure import assemble
g = assemble(); g["entry_dt"] = pd.to_datetime(g["entry_dt"])
g = g[(g.module == "XAUUSD_EMA20_Reclaim") & (g.entry_dt >= "2024-01-01")].reset_index(drop=True)
gh = load_h1("XAUUSD.a_H1.csv")
gidx = np.searchsorted(gh["dt"].values, g.entry_dt.values)
gd_pk = peakR_for_entries(gh, gidx, g.entry_px.values, g.stop_dist.values)

print("HOW FAR DO RECLAIM ENTRIES RUN? (% reaching each R multiple, 2024-26) — the RR fuel gauge:")
print(f"  {'reach >=':>10}{'GOLD':>9}{'NASDAQ':>9}")
for R in (1, 2, 3, 5, 7, 9):
    print(f"  {str(R)+'R':>10}{100*np.nanmean(gd_pk>=R):8.0f}%{100*np.nanmean(nq_pk>=R):8.0f}%")
print(f"  gold RR8.8 needs ~{100*np.nanmean(gd_pk>=8.8):.0f}% to reach 8.8R; nasdaq reaches it "
      f"{100*np.nanmean(nq_pk>=8.8):.0f}% of the time.\n")


def rr_curve(pk, yr, tag):
    print(f"  {tag}: RR sweep (win% / totR), TRAIN=2024-25  TEST=2026")
    for N in (2, 3, 4, 5, 7, 8.8):
        out = np.where(pk >= N, N, -1.0)
        tr_m = yr <= 2025; te_m = yr >= 2026
        def blk(m):
            r = out[m]; return f"{100*(r>0).mean():4.0f}% {r.sum():6.0f}R"
        print(f"    RR{N:>4}:  train {blk(tr_m)}   |  test {blk(te_m)}")


print("Nasdaq EMA20_Reclaim — is there ANY RR that works, and does it hold train->test?")
rr_curve(nq_pk, nq_yr, "NASDAQ reclaim")
print("\n(gross R, no cost. TRAIN=2024-25, TEST=2026 is the only split 2.5yr of clean data allows —")
print(" itself a red flag: no drought, no bear, one regime. Any 'winning' RR here is bull curve-fit.)")
