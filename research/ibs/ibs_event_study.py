"""IBS INDEX MEAN-REVERSION (long-only) — Stage-1 study (2026-07-04, edge-research protocol).

Queue item 2 (research/edge_hunt_internet/FINDINGS.md). Mechanism: absorbing forced
end-of-day selling (inventory risk premium) — the opposite side of the momentum book.

STEP-ZERO (done before this script): the 2026-06-28 nonmomentum hunt's MR null tested
H1 rsi14/zscore/bollinger fades via fast_sim (research/nonmomentum_edge_hunt.py:70-75).
Daily-close IBS with a 1-3 day hold was NOT in that grid -> this is a new spec, not a
re-run. The prior "gross-positive, net-negative" H1 result stands as the adjacent prior.

ONE PRE-REGISTERED SPEC (no threshold shopping, written before running):
  IBS = (close - low) / (high - low) on daily bars.
  Entry: long AT the daily close when IBS < 0.2 (conservative next-open entry also reported).
  Exit:  first daily close with IBS > 0.8, else the 3rd close after entry (timeout).
  One position per symbol (no pyramiding). Long only.

COSTS: round-trip spread in price (US500 0.41 / USTEC 0.97 - pbf measured bar-medians;
JPN225 60pts / US30 0.2pts - MT5 bar-spread medians, flagged less trusted) + overnight
swap nights x SWAP_FRAC_NIGHT x entry price (pbf: US500 -8.243e-06, USTEC -2.080e-04
per night long; JPN225/US30 from BB spec converted).

PRE-REGISTERED KILL LINES:
  K1. gross avg/trade < 3x per-trade cost -> KILL (the H1-MR death, replicated on dailies).
  K2. IBS-day forward return must exceed the SAME-HORIZON unconditional drift meaningfully
      -> else it is buy-any-dip index beta, not an inventory premium -> KILL.
  K3. Holdout train<=2022 / test 2023-24 / fwd >=2025: material loss in test or fwd -> KILL.
  K4. Red-year autopsy (2015/2018/2022 + drought 2013-17) reported; veto only per gate rules.

Data: Dukascopy dailies US500/USTEC 2011-2026 (primary); BB dailies JPN225/US30 2020+
(secondary, shallow). Run: PYTHONUTF8=1 python research/ibs/ibs_event_study.py
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")

SPECS = {  # symbol: (path, spread_rt_price, swap_frac_night_long, trusted)
    "US500":  (ROOT/"research/dukascopy/data/US500.a_Daily.csv", 0.41, -8.243e-06, True),
    "USTEC":  (ROOT/"research/dukascopy/data/USTEC.a_Daily.csv", 0.97, -2.080e-04, True),
    "JPN225": (ROOT/"research/ibs/data/JPN225_D1.csv", 60.0, -3.48*0.01/38000, False),
    "US30":   (ROOT/"research/ibs/data/US30_D1.csv", 0.20, -6.18*0.01/44000, False),
}


def load(sym):
    p, spr, swf, trusted = SPECS[sym]
    df = pd.read_csv(p, sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    if "dt" in df.columns:
        df["dt"] = pd.to_datetime(df["dt"])
    else:
        df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    df = df.sort_values("dt").reset_index(drop=True)
    rng = (df["high"] - df["low"])
    df["ibs"] = np.where(rng > 0, (df["close"] - df["low"]) / rng, 0.5)
    return df[["dt", "open", "high", "low", "close", "ibs"]], spr, swf, trusted


def run(sym, entry_mode="close"):
    df, spr, swf, trusted = load(sym)
    n = len(df)
    trades = []
    i = 0
    while i < n - 1:
        if df["ibs"].iloc[i] < 0.2:
            if entry_mode == "close":
                e_px, e_i = df["close"].iloc[i], i
            else:  # next open (conservative)
                e_px, e_i = df["open"].iloc[i + 1], i + 1
            x_i = None
            for j in range(e_i + 1, min(e_i + 4, n)):
                if df["ibs"].iloc[j] > 0.8:
                    x_i = j
                    break
            if x_i is None:
                x_i = min(e_i + 3, n - 1)
            x_px = df["close"].iloc[x_i]
            nights = (df["dt"].iloc[x_i].normalize() - df["dt"].iloc[e_i].normalize()).days
            gross = (x_px - e_px) / e_px * 1e4
            cost = spr / e_px * 1e4 + nights * (-swf) * 1e4  # swap frac negative = cost
            trades.append({"dt_in": df["dt"].iloc[e_i], "dt_out": df["dt"].iloc[x_i],
                           "gross_bp": gross, "cost_bp": cost, "net_bp": gross - cost,
                           "hold_d": x_i - e_i, "year": df["dt"].iloc[x_i].year})
            i = x_i + 1  # no overlap
        else:
            i += 1
    t = pd.DataFrame(trades)

    # unconditional same-horizon benchmark (K2): every day, close -> close 2 bars later
    h = int(round(t["hold_d"].mean())) if len(t) else 2
    bench = (df["close"].shift(-h) / df["close"] - 1).dropna() * 1e4

    return t, bench, spr, trusted


print(f"{'sym':<8}{'n':>5}{'gross':>8}{'cost':>7}{'net':>8}{'t':>7}{'win%':>6}{'hold':>6}{'bench':>8}{'K1 3xcost':>10}")
all_t = {}
for sym in SPECS:
    t, bench, spr, trusted = run(sym)
    all_t[sym] = t
    g, c, nt = t["gross_bp"].mean(), t["cost_bp"].mean(), t["net_bp"].mean()
    tt = nt / (t["net_bp"].std() / np.sqrt(len(t)))
    flag = "PASS" if g >= 3 * c else "FAIL"
    trust = "" if trusted else " (spread untrusted)"
    print(f"{sym:<8}{len(t):>5}{g:>8.1f}{c:>7.1f}{nt:>8.1f}{tt:>7.2f}"
          f"{100*(t['net_bp']>0).mean():>6.1f}{t['hold_d'].mean():>6.2f}{bench.mean():>8.1f}{flag:>10}{trust}")

print("\n--- primary symbols detail (US500, USTEC) ---")
for sym in ["US500", "USTEC"]:
    t = all_t[sym]
    print(f"\n{sym}: holdout blocks (net bp)")
    for tag, m in [("train <=2022", t.year <= 2022), ("test 23-24", t.year.isin([2023, 2024])),
                   ("fwd >=2025", t.year >= 2025)]:
        s = t[m]["net_bp"]
        if len(s):
            print(f"  {tag:<14} n={len(s):4d}  avg {s.mean():+7.1f}bp  sum {s.sum():+9.0f}bp  "
                  f"win {100*(s>0).mean():.0f}%")
    yr = t.groupby("year")["net_bp"].agg(["count", "mean", "sum"])
    print("  yearly: " + "  ".join(f"{y}:{r['sum']:+.0f}bp(n{int(r['count'])})" for y, r in yr.iterrows()))
    red = t[t.year.isin([2015, 2018, 2022])]["net_bp"]
    dr = t[(t.dt_out >= "2013-01-01") & (t.dt_out < "2018-01-01")]["net_bp"]
    print(f"  red years (15/18/22): n={len(red)} sum {red.sum():+.0f}bp | drought 13-17: n={len(dr)} sum {dr.sum():+.0f}bp")

print("\n--- conservative next-open entry variant ---")
for sym in ["US500", "USTEC"]:
    t, bench, spr, _ = run(sym, entry_mode="open")
    nt = t["net_bp"].mean()
    tt = nt / (t["net_bp"].std() / np.sqrt(len(t)))
    print(f"{sym}: n={len(t)}  net {nt:+.1f}bp  t={tt:+.2f}")
