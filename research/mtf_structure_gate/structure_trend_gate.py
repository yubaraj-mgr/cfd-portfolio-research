# -*- coding: utf-8 -*-
"""STUDY 3 (PRE-REGISTERED, research/PREREG_3GAPS_2026-07-12.md) — D1 EMA200 trend-
alignment gate on the 5 LIVE structure modules (US500_BOS/CHOCH, GBPJPY_BOS/CHOCH,
AUDJPY_CHOCH). Verified against portfolio_backtest_full.py: build_structure_trades has
ZERO daily trend filter today — this is the genuinely open piece of "does the book need
more MTF trend alignment" (gold/AUDJPY_Long/USDJPY_Long already have one; US500_ORB had
one tried and it was catastrophic [[orb-regime-filter-null]]).

Research-only reimplementation (does NOT modify pbf.build_structure_trades — the live
source stays untouched per the edge-research skill's golden rule). The k-pivot signal
logic below is copied VERBATIM from build_structure_trades; the ONLY addition is the
optional D1 gate AND-ed onto the signal before simulation.

Isolated-vs-portfolio trap check: compares (a) each module standalone gated vs ungated,
(b) the FULL BOOK with gated structure trades swapped in vs the book as-is (ungated,
i.e. today's live truth) — the exact methodology that caught gold-fast-trend-gate-null.

Run: PYTHONUTF8=1 python research/mtf_structure_gate/structure_trend_gate.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

STRUCT_SPECS = {
    "US500.a":  [("US500_BOS_Long", 3, 2, 5.0), ("US500_CHOCH_Long", 3, 0, 5.0)],
    "GBPJPY.a": [("GBPJPY_CHOCH_Long", 8, 0, 5.0), ("GBPJPY_BOS_Long", 8, 2, 7.0)],
    "AUDJPY.a": [("AUDJPY_CHOCH_Long", 8, 0, 5.0)],
}
RISK_PCT = 0.30  # frozen mini-v5 weight for all 5 structure modules


def build_one(sym, specs, gate):
    """Verbatim copy of pbf.build_structure_trades' per-symbol logic (deep data), with
    an optional D1 EMA200 bull gate AND-ed onto the entry signal. gate in
    {None, 'bos_only', 'both'}: which signal types require d1_close > d1_ema200."""
    h = pbf.prep_d1  # noqa: F841  (imported for clarity; not used directly below)
    hh = pbf.load_h1 if False else None
    # deep data load (same convention as sr_break_gold.py / multispeed.py for gold;
    # here we need the deep Dukascopy file directly since prep_h1 loads the shorter
    # CANDLE_2018-era live dataset, not the 26yr deep history the drought test needs).
    def load_deep_h1(symbol):
        df = pd.read_csv(ROOT / f"research/dukascopy/data/{symbol}_H1.csv", sep=None, engine="python")
        df.columns = [c.strip("<>").lower() for c in df.columns]
        df["dt"] = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str),
                                  format="%Y.%m.%d %H:%M:%S")
        for c in ("open", "high", "low", "close"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.sort_values("dt").reset_index(drop=True)
        df["atr14"] = pbf._atr(df, 14)
        df["date_"] = df["dt"].dt.date
        return df

    def load_deep_d1(symbol):
        df = pd.read_csv(ROOT / f"research/dukascopy/data/{symbol}_Daily.csv", sep=None, engine="python")
        df.columns = [c.strip("<>").lower() for c in df.columns]
        df["dt"] = pd.to_datetime(df["date"].astype(str), format="%Y.%m.%d")
        for c in ("open", "high", "low", "close"):
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df = df.sort_values("dt").reset_index(drop=True)
        df["ema200"] = df["close"].ewm(span=200, adjust=False, min_periods=200).mean()
        df["date_"] = df["dt"].dt.date
        return df

    h = load_deep_h1(sym)
    d = load_deep_d1(sym)
    d_lookup = d.set_index("date_")["ema200"].copy()
    d_lookup.index = [(pd.Timestamp(dt) + pd.Timedelta(days=1)).date() for dt in d_lookup.index]
    full_idx = pd.date_range(pd.Timestamp(min(d_lookup.index)), pd.Timestamp(max(d_lookup.index)), freq="D")
    d_lookup = d_lookup.reindex([x.date() for x in full_idx]).ffill()
    d_close_lookup = d.set_index("date_")["close"].copy()
    d_close_lookup.index = [(pd.Timestamp(dt) + pd.Timedelta(days=1)).date() for dt in d_close_lookup.index]
    d_close_lookup = d_close_lookup.reindex([x.date() for x in full_idx]).ffill()
    h["d1_ema200"] = h["date_"].map(d_lookup)
    h["d1_close"] = h["date_"].map(d_close_lookup)
    bull = (h["d1_close"] > h["d1_ema200"]).fillna(False)

    hi_, lo_, cl = h["high"].values, h["low"].values, h["close"].values
    n = len(h)
    out = []
    for k in sorted({k for _, k, _, _ in specs}):
        is_ph = np.zeros(n, bool)
        is_pl = np.zeros(n, bool)
        for i in range(k, n - k):
            w_hi = hi_[i - k:i + k + 1]
            w_lo = lo_[i - k:i + k + 1]
            if hi_[i] == w_hi.max() and (w_hi == hi_[i]).sum() == 1:
                is_ph[i] = True
            if lo_[i] == w_lo.min() and (w_lo == lo_[i]).sum() == 1:
                is_pl[i] = True
        last_sh = np.full(n, np.nan)
        last_sl = np.full(n, np.nan)
        state = np.full(n, np.nan)
        sh, sl = [], []
        for j in range(n):
            i = j - k
            if i >= 0:
                if is_ph[i]:
                    sh.append(hi_[i])
                if is_pl[i]:
                    sl.append(lo_[i])
            if sh:
                last_sh[j] = sh[-1]
            if sl:
                last_sl[j] = sl[-1]
            if len(sh) >= 2 and len(sl) >= 2:
                state[j] = int(sh[-1] > sh[-2]) + int(sl[-1] > sl[-2])
        hh_ = h.copy()
        hh_["sl_"] = last_sl
        above = cl > last_sh
        cross_up = above & ~np.roll(above, 1)

        def stop_fn(r):
            d_ = float(r["close"]) - float(r["sl_"])
            return max(d_, float(r["atr14"])) if not np.isnan(d_) else np.nan

        for name, kk, want, rr in specs:
            if kk != k:
                continue
            sig = pd.Series((state == want) & cross_up, index=hh_.index).fillna(False)
            is_bos = want == 2  # continuation signal; CHOCH = reversal (want == 0)
            if gate == "both" or (gate == "bos_only" and is_bos):
                sig = sig & bull
            out.extend(pbf.sim(hh_, sig, +1, stop_fn, rr, 0, sym, name, allow_overlap=False))
    return out


def to_frame(trades):
    t = pd.DataFrame(pbf.apply_costs(trades))
    t = t[pd.notna(t.r_net)].copy()
    t["entry_dt"] = pd.to_datetime(t.entry_dt)
    t["exit_dt"] = pd.to_datetime(t.exit_dt)
    return t


def holdout(t):
    y = t.exit_dt.dt.year
    a, b, f = t[y <= 2022].r_net, t[(y >= 2023) & (y <= 2024)].r_net, t[y >= 2025].r_net
    if len(a) < 30 or len(b) < 15 or len(f) < 8:
        return "MINSAMPLE"
    ok = (a.mean() > 0 and b.sum() > -5 and b.mean() > -0.02 and f.sum() > -5 and f.mean() > -0.02)
    return "PASS" if ok else "FAIL"


def retdd(d):
    eq = d.cumsum()
    dd = (eq - eq.cummax()).min()
    return d.sum(), dd, d.sum() / max(abs(dd), 1e-9)


print("=" * 100)
print("STUDY 3: D1 EMA200 trend gate on the 5 structure modules (deep data)")
all_trades = {"ungated": [], "bos_only": [], "both": []}
for gate_mode in ("ungated", "bos_only", "both"):
    gate_arg = None if gate_mode == "ungated" else gate_mode
    for sym, specs in STRUCT_SPECS.items():
        all_trades[gate_mode].extend(build_one(sym, specs, gate_arg))

print(f"\n{'gate':>10} {'module':>20} {'n':>6} {'avgR':>7} {'PF':>6} {'sumR':>8} "
      f"{'maxDD':>8} {'2013-17':>8}  holdout")
per_module = {}
for gate_mode, trades in all_trades.items():
    t = to_frame(trades)
    for mod in t.module.unique():
        sub = t[t.module == mod]
        r = sub.r_net
        pf = r[r > 0].sum() / max(-r[r <= 0].sum(), 1e-9)
        d = (sub.r_net * RISK_PCT).groupby(sub.exit_dt.dt.normalize()).sum()
        _, dd, _ = retdd(d)
        dr = sub[(sub.exit_dt >= "2013-01-01") & (sub.exit_dt < "2018-01-01")].r_net.sum()
        surv = holdout(sub)
        print(f"{gate_mode:>10} {mod:>20} {len(sub):>6} {r.mean():>+7.3f} {pf:>6.2f} "
              f"{r.sum():>+8.1f} {dd:>+8.1f} {dr:>+8.1f}  {surv}")
        per_module[(gate_mode, mod)] = sub

print("\n=== STANDALONE gated-vs-ungated deltas (avgR, maxDD) ===")
mods_all = sorted({m for (_, m) in per_module})
for mod in mods_all:
    u = per_module.get(("ungated", mod))
    b = per_module.get(("bos_only", mod))
    both = per_module.get(("both", mod))
    if u is None:
        continue
    du = (u.r_net * RISK_PCT).groupby(u.exit_dt.dt.normalize()).sum()
    _, dd_u, _ = retdd(du)
    line = f"  {mod:>20}: ungated avgR {u.r_net.mean():+.3f} maxDD {dd_u:+.1f}"
    for tag, x in (("bos_only", b), ("both", both)):
        if x is not None and len(x):
            dx = (x.r_net * RISK_PCT).groupby(x.exit_dt.dt.normalize()).sum()
            _, dd_x, _ = retdd(dx)
            line += f"  | {tag} avgR {x.r_net.mean():+.3f} maxDD {dd_x:+.1f} n={len(x)}(was {len(u)})"
    print(line)

# ---- FULL PORTFOLIO impact (isolated-vs-portfolio trap check) ----
print("\n=== FULL PORTFOLIO: book-as-is vs book with GATED structure trades swapped in ===")
ref = pd.read_csv(ROOT / "research/stop_audit/ref_mini_v5_deep_trades.csv", parse_dates=["entry_dt", "exit_dt"])
struct_mods = set(mods_all)
book_other = ref[~ref.module.isin(struct_mods)]
other_d = (book_other.r_net * book_other.risk_pct).groupby(book_other.exit_dt.dt.normalize()).sum()
book_asis_d = (ref.r_net * ref.risk_pct).groupby(ref.exit_dt.dt.normalize()).sum()  # = book with UNGATED structure
sumR0, dd0, rd0 = retdd(book_asis_d)
print(f"  book AS-IS (ungated structure, today's live truth): sumR {sumR0:+.1f}  maxDD {dd0:+.1f}  ret/DD {rd0:.2f}")
for gate_mode in ("bos_only", "both"):
    t = to_frame(all_trades[gate_mode])
    gated_d = (t.r_net * RISK_PCT).groupby(t.exit_dt.dt.normalize()).sum()
    idx = other_d.index.union(gated_d.index)
    combo = other_d.reindex(idx, fill_value=0.0) + gated_d.reindex(idx, fill_value=0.0)
    sumR, dd, rd = retdd(combo)
    tag = "SEAT (better both)" if (rd > rd0 and dd > dd0) else "NO (worse on at least one axis)"
    print(f"  book + {gate_mode:>9} structure : sumR {sumR:+.1f}  maxDD {dd:+.1f}  ret/DD {rd:.2f}  -> {tag}")

print("\nVERDICT rule (pre-registered): deploy ONLY if gated beats ungated on BOTH the")
print("standalone module (maxDD/avgR) AND the full book (maxDD/ret-per-DD) without")
print("cutting book SumR >5%. Any other outcome = revert, do not redeploy.")
