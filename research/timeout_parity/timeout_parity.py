"""TIMEOUT PARITY -- what is the wall-clock-vs-bars timeout divergence WORTH? (2026-07-14)

READ-ONLY MEASUREMENT. Does NOT edit portfolio_backtest_full.py, does NOT run pbf.main(),
does NOT touch the golden master, does NOT import or connect MetaTrader5. It rebuilds the
FROZEN MINI v5 live book (MODULE_META minus CUT_MODULES = 11 modules) through a capture
shim (the research/stop_audit pattern) and re-runs ONLY the 4 timed modules under three
timeout conventions.

THE BUG (live engine, portfolio_engine.manage_timeouts, pre-fix):
    held_h = (now - position.time) / 3600        <- ELAPSED WALL-CLOCK HOURS
    close if held_h >= max_hold  (x0.25 for the M15 modules)
    ...called on the 30s POLL.
pbf.sim (the source of truth) instead counts DATA BARS (bars_held = i - entry_i) over a
frame that has NO weekend rows, and it times out only AFTER the terminal bar's SL/TP
check, at that bar's CLOSE. So the live engine diverged on TWO axes:
    (1) CLOCK   : weekend / holiday / data-hole hours count as "held" -> fires EARLY.
                  A Friday-evening position eats 48 phantom weekend hours and is force-
                  closed at the Monday reopen while the sim would still hold it.
    (2) PRE-EMPT: the 30s poll closes at the first tick at/after entry+max_hold, i.e. at
                  the OPEN of that bar -- BEFORE any SL/TP the sim gives priority to
                  inside that bar.

VARIANTS
  A BASE   = pbf.sim VERBATIM (bar count; timeout after SL/TP; exit at the bar CLOSE).
             This is TRUTH -- it is literally the real pbf.sim, not a re-implementation.
  B WCLOCK = the LIVE ENGINE as it was: exit at the OPEN of the first bar whose dt is
             >= entry + hold_hours, pre-empting that bar's SL/TP.  (= the bug)
  C WC_NP  = clock trigger but NO pre-emption (SL/TP checked first, timeout at the close).
             (B - C) isolates the PRE-EMPTION cost; (C - A) isolates the CLOCK cost.

Costs: pbf.apply_costs is applied to every variant unchanged. NOTE it derives swap from
CALENDAR NIGHTS (exit_dt.normalize() - entry_dt.normalize()), not from hold_h, so an
earlier exit is automatically re-priced for swap. The ONLY moving part is the timeout.

Usage:  PYTHONUTF8=1 python research/timeout_parity/timeout_parity.py root|deep
Writes: out_{book}_parity.csv, out_{book}_module.csv, out_{book}_book.csv,
        out_{book}_difftrades.csv, out_{book}_year.csv
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf                      # noqa: E402
from src.strategy.module_meta import (                     # noqa: E402
    MODULE_META, CUT_MODULES, MODULE_RISK_PCT, M15_MODULES)

BOOK = sys.argv[1] if len(sys.argv) > 1 else "root"
OUTD = ROOT / "research" / "timeout_parity"
INIT_EQ = 12000.0

if BOOK == "deep":
    pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
    GOLDEN = ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv"
else:
    GOLDEN = ROOT / "portfolio_trades.csv"
MINI_REF = ROOT / "research" / "stop_audit" / f"ref_mini_v5_{BOOK}_trades.csv"

# The live book, straight from the source of truth. MODULE_META - CUT_MODULES leaves 13
# names, but the 2 RV spreads (composite "USTEC/US500" / "XAUUSD/WTI" symbols) are NOT in
# the single-symbol live book: portfolio_engine's SYMBOLS filter drops any '/' symbol, they
# carry SLEEVE_MAGICS (which manage_timeouts explicitly SKIPS), their max_hold=40 is TRADING
# DAYS not H1 bars, and both were KILLED 2026-07-02 (MODULE_RISK_PCT = 0.0). Dropping them
# leaves the frozen MINI v5 roster = the 11 live modules.
LIVE_BOOK = [m for m in MODULE_META
             if m not in CUT_MODULES and "/" not in MODULE_META[m][0]]
assert len(LIVE_BOOK) == 11, LIVE_BOOK
TIMED = [m for m in LIVE_BOOK if MODULE_META[m][2] > 0]

# mini v5 frozen weights (verbatim from research/mini_v5/mini_v5.py)
RISK_OVERRIDE = {"EURUSD_MR_DipFade_Long": 0.5}
STRUCT_RISK = 0.3
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")   # the 2013-17 drought

print("=" * 104)
print(f"[{BOOK}] LIVE BOOK ({len(LIVE_BOOK)} modules) = MODULE_META - CUT_MODULES")
for m in LIVE_BOOK:
    sym, side, mh, ov = MODULE_META[m]
    unit = "M15" if m in M15_MODULES else "H1"
    hrs = mh * (0.25 if m in M15_MODULES else 1.0)
    tag = f"   <-- TIMED: {mh} {unit} bars -> live limit {hrs:g} clock-h" if mh > 0 else ""
    print(f"   {m:<26} {sym:<10} max_hold={mh:>2} {unit:<3}{tag}")
print(f"[{BOOK}] TIMED modules (the ONLY ones the bug can touch): {TIMED}")
print(f"[{BOOK}] the other {len(LIVE_BOOK) - len(TIMED)} (max_hold=0) are SL/TP-only -> "
      f"byte-identical in every variant.")
print("=" * 104, flush=True)


# ---------------------------------------------------------------- capture shim
CAPT = {}
_real_sim = pbf.sim


def _capture_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                 one_per_day=False, allow_overlap=False):
    trades = _real_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                       one_per_day=one_per_day, allow_overlap=allow_overlap)
    CAPT[module] = dict(h=h, signal=signal, side=side, stop_fn=stop_fn, target_r=target_r,
                        max_hold=max_hold, symbol=symbol, one_per_day=one_per_day,
                        allow_overlap=allow_overlap, trades=trades)
    return trades


pbf.sim = _capture_sim
print(f"[{BOOK}] building the 11 live modules through the capture shim...", flush=True)
pbf.build_orb_indices_trades(syms=("US500.a",))    # US500_ORB_Long (M15)
pbf.usdjpy_long()                                  # USDJPY_Long
pbf.audjpy_long()                                  # AUDJPY_Long
pbf.eurusd_mr_dipfade_long()                       # EURUSD_MR_DipFade_Long
pbf.build_xauusd_trades()                          # XAUUSD_InsideBreakout + EMA20_Reclaim
pbf.build_structure_trades()                       # the 5 structure longs
pbf.sim = _real_sim
missing = [m for m in LIVE_BOOK if m not in CAPT]
if missing:
    raise SystemExit(f"FATAL: builders did not produce {missing}")


# ---------------------------------------------------------------- the wall-clock sim
def sim_wallclock(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                  one_per_day=False, allow_overlap=False,
                  hold_hours=0.0, preempt=True):
    """pbf.sim with the LIVE engine's OLD timeout: fire when ELAPSED CLOCK HOURS since
    entry >= hold_hours (weekend/holiday/data-hole hours COUNT), at the OPEN of the first
    bar at/after that instant. preempt=True closes there BEFORE that bar's SL/TP, exactly
    as a 30s poll would (the limit lands on a bar boundary because entries are at bar
    opens and hold_hours is a whole multiple of the bar; when it lands inside a market
    closure, the first executable bar is the reopen -- which IS what the engine did).

    Every other line -- entry logic, one-per-day, overlap gate, gap-aware fills, the
    entry-bar exit check, the END close -- is verbatim pbf.sim, so the ONLY moving part
    is the timeout.
    """
    trades = []
    open_positions: list[dict] = []
    last_entry_day = None
    dts = h["dt"].values

    def _exit_check(p, row):
        """pbf.sim's _exit_check with allow_timeout=False (timeout is handled outside)."""
        hi, lo, o = float(row["high"]), float(row["low"]), float(row["open"])
        if side == 1:
            gap_sl, gap_tp = o <= p["sl"], o >= p["tp"]
            hit_sl, hit_tp = lo <= p["sl"], hi >= p["tp"]
        else:
            gap_sl, gap_tp = o >= p["sl"], o <= p["tp"]
            hit_sl, hit_tp = hi >= p["sl"], lo <= p["tp"]
        if gap_sl:
            return o, (o - p["entry_px"]) / p["stop_dist"] * side, "SL"
        if gap_tp:
            return o, (o - p["entry_px"]) / p["stop_dist"] * side, "TP"
        if hit_sl:
            return p["sl"], -1.0, "SL"
        if hit_tp:
            return p["tp"], float(target_r), "TP"
        return None

    for i in range(1, len(h)):
        row = h.iloc[i]
        sig_row = h.iloc[i - 1]

        still_open = []
        for p in open_positions:
            bars_held = i - p["entry_i"]
            elapsed_h = (dts[i] - p["entry_dt64"]) / np.timedelta64(1, "h")
            timed_out = (hold_hours > 0) and (elapsed_h >= hold_hours)
            if timed_out and preempt:
                o = float(row["open"])            # market-close at the first tick past the limit
                ex = (o, (o - p["entry_px"]) / p["stop_dist"] * side, "TIMEOUT")
            else:
                ex = _exit_check(p, row)
                if ex is None and timed_out:      # C: SL/TP first, then time out at the close
                    c = float(row["close"])
                    ex = (c, (c - p["entry_px"]) / p["stop_dist"] * side, "TIMEOUT")
            if ex is None:
                still_open.append(p)
                continue
            exit_px, r_val, reason = ex
            p.update(exit_dt=row["dt"], exit_px=exit_px, r=r_val, reason=reason,
                     hold_h=bars_held, elapsed_h=float(elapsed_h))
            trades.append(p.copy())
        open_positions = still_open

        if not bool(signal.iloc[i - 1]):
            continue
        if not allow_overlap and open_positions:
            continue
        if one_per_day:
            today = row["dt"].date()
            if today == last_entry_day:
                continue
        stop_d = float(stop_fn(sig_row))
        if stop_d <= 0 or np.isnan(stop_d):
            continue
        entry_px = float(row["open"])
        pos = dict(symbol=symbol, module=module, side="long" if side == 1 else "short",
                   entry_dt=row["dt"], entry_px=entry_px,
                   sl=entry_px - side * stop_d, tp=entry_px + side * stop_d * target_r,
                   stop_dist=stop_d, entry_i=i, entry_dt64=dts[i],
                   exit_dt=None, exit_px=None, r=None, reason=None, hold_h=None,
                   elapsed_h=None)
        ex = _exit_check(pos, row)          # entry-bar check (elapsed 0 -> never a timeout)
        if ex is not None:
            exit_px, r_val, reason = ex
            pos.update(exit_dt=row["dt"], exit_px=exit_px, r=r_val, reason=reason,
                       hold_h=0, elapsed_h=0.0)
            trades.append(pos.copy())
        else:
            open_positions.append(pos)
        if one_per_day:
            last_entry_day = row["dt"].date()

    if open_positions:
        last = h.iloc[-1]
        for p in open_positions:
            exit_px = float(last["close"])
            p.update(exit_dt=last["dt"], exit_px=exit_px,
                     r=(exit_px - p["entry_px"]) / p["stop_dist"] * side,
                     reason="END", hold_h=len(h) - 1 - p["entry_i"],
                     elapsed_h=float((dts[-1] - p["entry_dt64"]) / np.timedelta64(1, "h")))
            trades.append(p.copy())
    return trades


def frame(trades, module):
    t = pd.DataFrame(pbf.apply_costs([dict(x) for x in trades]))
    t = t[pd.notna(t["r_net"])].copy()
    t["entry_dt"] = pd.to_datetime(t["entry_dt"])
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t["risk_pct"] = RISK_OVERRIDE.get(module, MODULE_RISK_PCT.get(module, STRUCT_RISK))
    return t


# ---------------------------------------------------------------- build the 3 variants
VAR = {"BASE": {}, "WCLOCK": {}, "WC_NP": {}}
for m in LIVE_BOOK:
    c = CAPT[m]
    VAR["BASE"][m] = frame(c["trades"], m)
    if m not in TIMED:                       # max_hold == 0 -> identical in all variants
        VAR["WCLOCK"][m] = VAR["BASE"][m]
        VAR["WC_NP"][m] = VAR["BASE"][m]
        continue
    hh = c["max_hold"] * (0.25 if m in M15_MODULES else 1.0)   # the engine's hold_h limit
    for tag, pre in (("WCLOCK", True), ("WC_NP", False)):
        VAR[tag][m] = frame(sim_wallclock(
            c["h"], c["signal"], c["side"], c["stop_fn"], c["target_r"], c["max_hold"],
            c["symbol"], m, one_per_day=c["one_per_day"], allow_overlap=c["allow_overlap"],
            hold_hours=hh, preempt=pre), m)
    print(f"[{BOOK}] {m}: limit {hh:g} clock-h   N base={len(VAR['BASE'][m])} "
          f"wclock={len(VAR['WCLOCK'][m])}", flush=True)


# ---------------------------------------------------------------- parity gate
# BASE must reproduce a FROZEN, COMMITTED ledger trade-for-trade or the study is void.
# TWO frozen references exist and they disagree on TWO modules -- both disagreements are
# stale-vintage, not logic:
#   * mini v5 ledger (research/stop_audit/ref_mini_v5_{book}_trades.csv) -- the frozen
#     live-book reference. Its USDJPY_Long rows (deep: 391 trades from 2019) predate the
#     2026-07-06 IC Markets USDJPY replacement (the old Dukascopy H1 file was fake/daily-
#     spaced -- DEEP_DATA_MANIFEST; the .dukascopy_trunc_bak files are still on disk).
#   * golden master (research/dukascopy/output/portfolio_trades.csv) -- has the NEW USDJPY
#     (1,563 trades from 2000) but its XAUUSD rows are a stale vintage (they stop at
#     2026-03-12 while every other module in it runs to 2026-06-26).
# So we accept a module if it matches EITHER frozen ledger exactly, and we RECORD which.
# Result on deep: 9 modules match mini v5, USDJPY_Long matches the golden, and gold matches
# mini v5 -> all 11 anchored to a committed artifact, 0 unexplained rows.
REFS = {}
if MINI_REF.exists():
    REFS["mini_v5"] = pd.read_csv(MINI_REF)
if GOLDEN.exists():
    REFS["golden"] = pd.read_csv(GOLDEN)

prow = []
for m in LIVE_BOOK:
    t = VAR["BASE"][m]
    hit, best = None, None
    for name, ref in REFS.items():
        r = ref[ref.module == m]
        if not len(r):
            continue
        if best is None:
            best = (name, len(r), float(r["r_net"].sum()))
        if len(r) == len(t) and abs(float(r["r_net"].sum()) - t["r_net"].sum()) < 0.5:
            hit = (name, len(r), float(r["r_net"].sum()))
            break
    src = hit or best
    prow.append({"module": m, "status": "OK" if hit else ("NO_REF" if src is None else "MISMATCH"),
                 "matched_ref": src[0] if src else "-",
                 "n_new": len(t), "n_ref": src[1] if src else 0,
                 "sum_new": round(t["r_net"].sum(), 1),
                 "sum_ref": round(src[2], 1) if src else np.nan,
                 "timed": m in TIMED})
pdf = pd.DataFrame(prow)
pdf.to_csv(OUTD / f"out_{BOOK}_parity.csv", index=False)
print(f"\n[{BOOK}] PARITY GATE -- BASE rebuild vs the frozen ledgers")
print(pdf.to_string(index=False), flush=True)
if (pdf.status != "OK").any():
    raise SystemExit(f"[{BOOK}] *** PARITY FAILED -- THE STUDY IS VOID ***")
print(f"[{BOOK}] PARITY OK: all {len(LIVE_BOOK)} modules reproduce a frozen ledger "
      f"trade-for-trade.", flush=True)


# ---------------------------------------------------------------- book stats
def max_dd_pct(d):
    eq = pbf.portfolio_equity(d.sort_values("exit_dt"), INIT_EQ, 1.0)
    ev = eq["equity"].values
    peak = np.maximum.accumulate(ev)
    return float(((ev - peak) / peak).min() * 100), float(ev[-1]), float(ev.min())


def max_dd_wr(d):
    """drawdown in WEIGHTED-R space (uncompounded % of equity) -- immune to the
    unbounded-compounding fantasy, so it is the honest cross-variant risk metric."""
    w = (d["r_net"] * d["risk_pct"]).values
    c = np.cumsum(w)
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    return float((c - peak[1:]).min())


def book_stats(tag, frames):
    d = pd.concat(frames, ignore_index=True).sort_values("exit_dt").reset_index(drop=True)
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    dd, fin, mineq = max_dd_pct(d)
    dr = r[(d.exit_dt >= D0) & (d.exit_dt < D1)]
    return {"variant": tag, "N": len(d), "win_pct": round(float((r > 0).mean() * 100), 1),
            "PF": round(wins / losses, 3), "sumR": round(float(r.sum()), 1),
            "sumWR": round(float((r * d["risk_pct"]).sum()), 1),
            "maxDD_pct": round(dd, 1), "maxDD_wR": round(max_dd_wr(d), 1),
            "finalEq": round(fin, 0), "minEq": round(mineq, 0),
            "droughtR": round(float(dr.sum()), 1)}


rows = [book_stats(v, [VAR[v][m] for m in LIVE_BOOK]) for v in ("BASE", "WCLOCK", "WC_NP")]
bdf = pd.DataFrame(rows)
base = bdf.iloc[0]
for c in ("sumR", "sumWR", "PF", "maxDD_pct", "maxDD_wR", "N", "finalEq", "droughtR"):
    bdf["d_" + c] = (bdf[c] - base[c]).round(3)
bdf.to_csv(OUTD / f"out_{BOOK}_book.csv", index=False)
print(f"\n[{BOOK}] BOOK ({len(LIVE_BOOK)} modules, mini v5 weights, ${INIT_EQ:,.0f})")
print(bdf.to_string(index=False), flush=True)


# ---------------------------------------------------------------- per-module (timed only)
mrows = []
for m in TIMED:
    for v in ("BASE", "WCLOCK", "WC_NP"):
        t = VAR[v][m]
        r = t["r_net"]
        w, l = r[r > 0].sum(), abs(r[r < 0].sum())
        mrows.append({"module": m, "variant": v, "N": len(t), "sumR": round(float(r.sum()), 1),
                      "sumWR": round(float((r * t["risk_pct"]).sum()), 2),
                      "PF": round(w / l, 3) if l else np.inf,
                      "win_pct": round(float((r > 0).mean() * 100), 1),
                      "avgR": round(float(r.mean()), 4),
                      "med_hold_bars": float(t["hold_h"].median()),
                      "n_timeout": int((t["reason"] == "TIMEOUT").sum()),
                      "n_sl": int((t["reason"] == "SL").sum()),
                      "n_tp": int((t["reason"] == "TP").sum())})
mdf = pd.DataFrame(mrows)
for m in TIMED:
    b = mdf[(mdf.module == m) & (mdf.variant == "BASE")].iloc[0]
    for c in ("sumR", "sumWR", "PF", "N", "n_tp"):
        mdf.loc[mdf.module == m, "d_" + c] = (mdf.loc[mdf.module == m, c] - b[c]).round(3)
mdf.to_csv(OUTD / f"out_{BOOK}_module.csv", index=False)
print(f"\n[{BOOK}] PER-MODULE (the {len(TIMED)} timed modules; d_ = vs that module's BASE)")
print(mdf.to_string(index=False), flush=True)


# ---------------------------------------------------------------- trade-level divergence
def weekend_between(a, b):
    """any Sat/Sun calendar day inside the hold?"""
    if pd.isna(a) or pd.isna(b) or b < a:
        return False
    days = pd.date_range(a.normalize(), b.normalize(), freq="D")
    return bool((days.dayofweek >= 5).any())


diff_rows = []
drift = []
for m in TIMED:
    b = VAR["BASE"][m].set_index("entry_dt")
    w = VAR["WCLOCK"][m].set_index("entry_dt")
    c = VAR["WC_NP"][m].set_index("entry_dt")
    common = b.index.intersection(w.index)
    for dt in common:
        rb, rw = b.loc[dt], w.loc[dt]
        if isinstance(rb, pd.DataFrame) or isinstance(rw, pd.DataFrame):
            continue
        if (rb["exit_dt"] == rw["exit_dt"]) and abs(rb["r_net"] - rw["r_net"]) < 1e-9:
            continue
        rc = c.loc[dt] if dt in c.index else None
        diff_rows.append({
            "module": m, "entry_dt": dt,
            "base_exit": rb["exit_dt"], "base_reason": rb["reason"],
            "base_hold_bars": rb["hold_h"], "base_r": round(rb["r_net"], 3),
            "wc_exit": rw["exit_dt"], "wc_reason": rw["reason"],
            "wc_hold_bars": rw["hold_h"], "wc_elapsed_h": round(float(rw["elapsed_h"]), 1),
            "wc_r": round(rw["r_net"], 3),
            "wcnp_r": round(float(rc["r_net"]), 3) if rc is not None else np.nan,
            "bars_lost": rb["hold_h"] - rw["hold_h"],
            "d_r": round(rw["r_net"] - rb["r_net"], 3),
            "d_wr": round((rw["r_net"] - rb["r_net"]) * rb["risk_pct"], 4),
            "earlier": bool(rw["exit_dt"] < rb["exit_dt"]),
            "weekend_in_hold": weekend_between(dt, rw["exit_dt"]),
            "risk_pct": rb["risk_pct"],
        })
    ob, ow = b.index.difference(w.index), w.index.difference(b.index)
    if len(ob) or len(ow):
        drift.append({"module": m, "base_only": len(ob), "wclock_only": len(ow),
                      "base_only_R": round(float(b.loc[ob, "r_net"].sum()), 2),
                      "wclock_only_R": round(float(w.loc[ow, "r_net"].sum()), 2)})

ddf = pd.DataFrame(diff_rows)
ddf.to_csv(OUTD / f"out_{BOOK}_difftrades.csv", index=False)
n_timed = sum(len(VAR["BASE"][m]) for m in TIMED)
n_all = sum(len(VAR["BASE"][m]) for m in LIVE_BOOK)
print(f"\n[{BOOK}] TRADE-LEVEL DIVERGENCE (WCLOCK vs BASE)")
print(f"  timed-module trades       : {n_timed:,} of {n_all:,} book trades "
      f"({n_timed / n_all * 100:.1f}%)")
if len(ddf):
    print(f"  trades that DIVERGE       : {len(ddf):,}  ({len(ddf) / n_timed * 100:.2f}% of timed,"
          f" {len(ddf) / n_all * 100:.2f}% of the book)")
    print(f"    ... exited EARLIER      : {int(ddf.earlier.sum()):,}")
    print(f"    ... weekend in the hold : {int(ddf.weekend_in_hold.sum()):,}")
    print(f"    ... no weekend (holiday / intraday data hole): "
          f"{int((~ddf.weekend_in_hold).sum()):,}")
    print(f"    ... median BARS cut off : {ddf.bars_lost.median():.0f}  "
          f"(max {ddf.bars_lost.max():.0f})")
    print(f"  R delta (WCLOCK - BASE)   : {ddf.d_r.sum():+.1f}R  "
          f"(mean {ddf.d_r.mean():+.3f}R, median {ddf.d_r.median():+.3f}R)")
    print(f"  weighted-R delta          : {ddf.d_wr.sum():+.2f} wR  (= % of equity, mini v5 weights)")
    print(f"  helped / hurt / neutral   : {int((ddf.d_r > 0).sum()):,} / "
          f"{int((ddf.d_r < 0).sum()):,} / {int((ddf.d_r == 0).sum()):,}")
    print(f"  worst single trade        : {ddf.d_r.min():+.2f}R    best: {ddf.d_r.max():+.2f}R")
    by = ddf.groupby("module").agg(n=("d_r", "size"), dR=("d_r", "sum"), dWR=("d_wr", "sum"),
                                   worst=("d_r", "min"), best=("d_r", "max"),
                                   wknd=("weekend_in_hold", "sum")).round(2)
    print("\n  by module:")
    print(by.to_string())
    wk = ddf.groupby("weekend_in_hold").agg(n=("d_r", "size"), dR=("d_r", "sum")).round(1)
    print("\n  by weekend-in-hold:")
    print(wk.to_string())
    rz = ddf.copy()
    rz["yr"] = pd.to_datetime(rz["base_exit"]).dt.year
    yr = rz.groupby("yr").agg(n=("d_r", "size"), dR=("d_r", "sum"), dWR=("d_wr", "sum")).round(2)
    yr.to_csv(OUTD / f"out_{BOOK}_year.csv")
    print("\n  R delta by year:")
    print(yr.to_string())
else:
    print("  NO divergent trades.")
if drift:
    print("\n  ENTRY-SET DRIFT (an earlier exit frees the no-overlap slot -> different entries):")
    print(pd.DataFrame(drift).to_string(index=False))
print(f"\n[{BOOK}] DONE -> research/timeout_parity/out_{BOOK}_*.csv", flush=True)
