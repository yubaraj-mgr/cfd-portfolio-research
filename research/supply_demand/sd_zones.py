# -*- coding: utf-8 -*-
"""STUDY 1 (PRE-REGISTERED, research/PREREG_3GAPS_2026-07-12.md) — Supply/demand BASING
zones on gold H1, deep 2004-2026. Distinct from the already-killed single-candle ICT
order-block/FVG family ([[ict-fvg-ob-hunt-null]]): a multi-bar tight CONSOLIDATION
followed by a directional DISPLACEMENT, re-entered on the first return.

Stop is zone-based (zone_low - 0.25*ATR for longs), using the signal bar's CLOSE as the
entry-price proxy — the same convention pbf's own build_structure_trades uses for its
structural stop (`d = close - sl_`), since stop_fn only sees the signal bar, not the
next bar's actual open.

Run: PYTHONUTF8=1 python research/supply_demand/sd_zones.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

RRS = (3.0, 5.0, 7.0)
GRID_BKMD = [(3, 1.0, 5, 2.0), (5, 0.75, 5, 2.5), (5, 1.0, 8, 3.0)]  # (B, K, M, D)
MAX_HOLD = 720
SCAN_CAP = 500  # bars to search forward for a zone touch before it's stale
STOP_BUF = 0.25  # xATR buffer beyond the zone edge

ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv", parse_dates=["entry_dt", "exit_dt"])
gold_ref = ref[ref.symbol == "XAUUSD.a"]
book_days = set(gold_ref.entry_dt.dt.date)
book_m = ref.set_index("exit_dt").r_net.resample("ME").sum()


def load():
    df = pd.read_csv(ROOT / "research/dukascopy/data/XAUUSD.a_H1.csv", sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str),
                              format="%Y.%m.%d %H:%M:%S")
    for c in ("open", "high", "low", "close"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("dt").reset_index(drop=True)
    df["atr14"] = pbf._atr(df, 14)
    return df


def find_events(df, B, K, M, D):
    """Return list of (confirm_bar, direction, zone_low, zone_high)."""
    cl, atr = df["close"].values, df["atr14"].values
    n = len(df)
    base_hi = df["high"].rolling(B).max().values
    base_lo = df["low"].rolling(B).min().values
    base_rng = base_hi - base_lo
    qualifies = np.isfinite(atr) & (atr > 0) & (base_rng <= K * atr)
    events = []
    for j in np.where(qualifies)[0]:
        k = j + M
        if k >= n or not np.isfinite(atr[j]) or atr[j] <= 0:
            continue
        disp = cl[k] - cl[j]
        if abs(disp) < D * atr[j]:
            continue
        events.append((k, 1 if disp > 0 else -1, base_lo[j], base_hi[j]))
    return events


def events_to_arrays(n, events):
    """Per direction: touch-bar boolean signal + zone bounds AT the touch bar
    (stop_fn only sees the signal/touch bar, matching pbf.sim's contract)."""
    sig_l, sig_s = np.zeros(n, bool), np.zeros(n, bool)
    zlo_l, zhi_l = np.full(n, np.nan), np.full(n, np.nan)
    zlo_s, zhi_s = np.full(n, np.nan), np.full(n, np.nan)
    for confirm_bar, direction, zlo, zhi in events:
        end = min(n, confirm_bar + 1 + SCAN_CAP)
        for b in range(confirm_bar + 1, end):
            if zlo <= cl_global[b] <= zhi:
                if direction == 1 and not sig_l[b]:
                    sig_l[b], zlo_l[b], zhi_l[b] = True, zlo, zhi
                elif direction == -1 and not sig_s[b]:
                    sig_s[b], zlo_s[b], zhi_s[b] = True, zlo, zhi
                break
    return sig_l, sig_s, zlo_l, zhi_l, zlo_s, zhi_s


def holdout(t):
    y = t.exit_dt.dt.year
    a, b, f = t[y <= 2022].r_net, t[(y >= 2023) & (y <= 2024)].r_net, t[y >= 2025].r_net
    if len(a) < 30 or len(b) < 15 or len(f) < 8:
        return "MINSAMPLE"
    ok = (a.mean() > 0 and b.sum() > -5 and b.mean() > -0.02 and f.sum() > -5 and f.mean() > -0.02)
    return "PASS" if ok else "FAIL"


df = load()
cl_global = df["close"].values
n = len(df)

print("=" * 100)
print("STUDY 1: Supply/Demand BASING zones, XAUUSD H1 deep (pre-registered)")
print(f"{'B':>3} {'K':>5} {'M':>3} {'D':>5} {'rr':>4} {'dir':>4} {'n':>6} {'avgR':>7} "
      f"{'PF':>6} {'sumR':>8}  holdout")
rows = []
for (B, K, M, D) in GRID_BKMD:
    ev = find_events(df, B, K, M, D)
    sig_l, sig_s, zlo_l, zhi_l, zlo_s, zhi_s = events_to_arrays(n, ev)
    print(f"  [{B},{K},{M},{D}] events={len(ev)}  long-touches={int(sig_l.sum())} "
          f"short-touches={int(sig_s.sum())}")
    for side, sig, zlo, zhi, tag in ((+1, sig_l, zlo_l, zhi_l, "L"), (-1, sig_s, zlo_s, zhi_s, "S")):
        if sig.sum() < 60:
            continue
        slim = df[["dt", "open", "high", "low", "close", "atr14"]].copy()
        slim["zlo"] = zlo
        slim["zhi"] = zhi
        if side == +1:
            stop_fn = lambda r: max(float(r["close"]) - (float(r["zlo"]) - STOP_BUF * float(r["atr14"])), 1e-9)
        else:
            stop_fn = lambda r: max((float(r["zhi"]) + STOP_BUF * float(r["atr14"])) - float(r["close"]), 1e-9)
        for rr in RRS:
            tr = pbf.sim(slim, pd.Series(sig), side, stop_fn, rr, MAX_HOLD,
                        "XAUUSD.a", f"SD_{tag}", one_per_day=False, allow_overlap=False)
            t = pd.DataFrame(pbf.apply_costs(tr))
            t = t[pd.notna(t.r_net)].copy()
            if len(t) < 60:
                continue
            t["exit_dt"] = pd.to_datetime(t.exit_dt)
            t["entry_dt"] = pd.to_datetime(t.entry_dt)
            r = t.r_net
            pf = r[r > 0].sum() / max(-r[r <= 0].sum(), 1e-9)
            surv = holdout(t)
            print(f"{B:>3} {K:>5} {M:>3} {D:>5} {rr:>4.0f} {tag:>4} {len(t):>6} "
                  f"{r.mean():>+7.3f} {pf:>6.2f} {r.sum():>+8.1f}  {surv}")
            rows.append(dict(B=B, K=K, M=M, D=D, rr=rr, side=tag, n=len(t), avgR=r.mean(),
                             pf=pf, sumR=r.sum(), surv=surv, trades=t))

R = pd.DataFrame([{k: v for k, v in row.items() if k != "trades"} for row in rows])
print(f"\n=== {int((R.surv == 'PASS').sum()) if len(R) else 0}/{len(R)} configs clear the holdout ===")
surv = [row for row in rows if row["surv"] == "PASS"]
if surv:
    print("\n=== REDUNDANCY GATE (overlap<60% AND corr<+0.15 vs book) ===")
    for row in surv:
        t = row["trades"]
        days = set(t.entry_dt.dt.date)
        ovlp = 100 * len(days & book_days) / max(len(days), 1)
        m = t.set_index("exit_dt").r_net.resample("ME").sum()
        joint = pd.concat([m, book_m], axis=1, keys=["cand", "book"]).dropna()
        corr = joint.cand.corr(joint.book) if len(joint) > 24 else np.nan
        verdict = "NEW ALPHA (!!)" if (ovlp < 60 and corr < 0.15) else "MOMENTUM COSTUME"
        print(f"  B{row['B']} K{row['K']} M{row['M']} D{row['D']} rr{row['rr']:.0f} "
              f"{row['side']}: overlap {ovlp:.0f}%  corr {corr:+.3f} -> {verdict}")
else:
    print("\n-> NULL at the holdout. No survivor to gate.")
if len(R):
    R.to_csv(ROOT / "research/supply_demand/grid_summary.csv", index=False)
    print("\nwrote grid_summary.csv")
