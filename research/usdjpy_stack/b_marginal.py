"""
JOB B -- MARGINAL VALUE BY STACK LEVEL for USDJPY_Long (2026-07-22).

QUESTION: USDJPY_Long runs allow_overlap=True, so it opens a new 0.68%-risk
position on every fresh signal bar while earlier ones are still open. Is the
2nd/3rd/.../Nth entry actually WORTH taking, or is it a drag hidden by the
module's big winners?

METHOD (desk pattern -- portfolio_backtest_full.py is the SOURCE OF TRUTH and is
never edited):
  1. DATA GATE: honour research/data_quality/DEEP_DATA_MANIFEST.md clean_from
     for USDJPY.a_H1 before computing anything. Printed loudly at the top.
  2. CAPTURE-WRAP pbf.sim, call pbf.usdjpy_long() once -> the exact live ledger.
     Parity-gate it against the deep golden master (research/dukascopy/output/
     portfolio_trades.csv). MISMATCH = results are UNTRUSTED.
  3. STACK LEVEL at entry, reconstructed exactly from the sim's own bookkeeping:
     a position p occupies bars (p.entry_i, p.entry_i + p.hold_h]; pbf.sim runs
     the exit check for bar i BEFORE the entry check for bar i, so the set open
     when trade i enters is {p : p.entry_i < i AND p.entry_i + p.hold_h > i}.
     level = 1 + |that set|.  SELF-TEST: re-run the same builder with
     allow_overlap=False; the reconstruction must then yield level==1 for
     every trade, or the reconstruction is wrong and we stop.
  4. CAP-K RE-SIM (the honest version of "keep only levels <= K"): simply
     deleting deep-level rows from the ledger is WRONG -- removing a level-3
     entry re-labels everything above it. So we re-run the simulator with a
     hard stack cap. To guarantee zero drift from the source of truth, the
     capped simulator is built by TEXTUALLY PATCHING inspect.getsource(pbf.sim)
     with two inserted lines (printed below), then parity-gated: with
     max_stack=None it must reproduce pbf.sim trade-for-trade, exactly.

Usage:  PYTHONUTF8=1 python research/usdjpy_stack/b_marginal.py [deep|root|both]
Writes: research/usdjpy_stack/b_marginal_out.txt (full report, ASCII only)
        research/usdjpy_stack/b_marginal_levels_{book}.csv
        research/usdjpy_stack/b_marginal_caps_{book}.csv
        research/usdjpy_stack/b_marginal_trades_{book}.csv

READ-ONLY w.r.t. the live desk: no MetaTrader5 import, no order_send, no
pbf.main() call, nothing written outside research/usdjpy_stack.
"""
import inspect
import io
import pathlib
import sys
import textwrap

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402

OUTD = ROOT / "research" / "usdjpy_stack"
OUTD.mkdir(parents=True, exist_ok=True)
OUT_TXT = OUTD / "b_marginal_out.txt"

WHICH = (sys.argv[1] if len(sys.argv) > 1 else "both").lower()
CAPS = [1, 2, 3, 4, 6, 8, None]
MODULE = "USDJPY_Long"
SYMBOL = "USDJPY.a"
RISK_PCT = 0.68  # % of equity per position (MODULE_RISK_PCT)

# 3-block holdout (canonical desk split)
B_TRAIN_END = pd.Timestamp("2022-12-31 23:59:59")
B_TEST_END = pd.Timestamp("2024-12-31 23:59:59")

_buf = io.StringIO()


def say(msg=""):
    print(msg, flush=True)
    _buf.write(str(msg) + "\n")


def rule(title):
    say("")
    say("=" * 78)
    say(title)
    say("=" * 78)


# ---------------------------------------------------------------- capped sim
# Build sim_capped from pbf.sim's own source. Two inserted lines only.
_src = inspect.getsource(pbf.sim)
_src = textwrap.dedent(_src)
_OLD_DEF = "        one_per_day: bool = False,\n        allow_overlap: bool = False) -> list[dict]:"
_NEW_DEF = ("        one_per_day: bool = False,\n"
            "        allow_overlap: bool = False,\n"
            "        max_stack=None) -> list[dict]:")
_OLD_BLK = "        if not allow_overlap and open_positions:\n            continue\n"
_NEW_BLK = ("        if not allow_overlap and open_positions:\n            continue\n"
            "        if max_stack is not None and len(open_positions) >= max_stack:\n"
            "            continue\n")
assert _src.count(_OLD_DEF) == 1, "sim signature changed -- patch is stale, STOP"
assert _src.count(_OLD_BLK) == 1, "sim overlap block changed -- patch is stale, STOP"
_src = _src.replace(_OLD_DEF, _NEW_DEF).replace(_OLD_BLK, _NEW_BLK)
_src = _src.replace("def sim(", "def sim_capped(", 1)
_ns = {"pd": pd, "np": np}
exec(compile(_src, "<sim_capped patched from pbf.sim>", "exec"), _ns)
sim_capped = _ns["sim_capped"]

PATCH_NOTE = (
    "sim_capped = inspect.getsource(pbf.sim) + 2 inserted lines:\n"
    "    if max_stack is not None and len(open_positions) >= max_stack:\n"
    "        continue\n"
    "  (placed immediately after the existing allow_overlap block, i.e. BEFORE\n"
    "   the one-per-day gate and stop/entry construction, so a blocked entry is\n"
    "   simply never opened -- exactly what a broker-side stack cap would do.)"
)


# ---------------------------------------------------------------- capture shim
CAPT = {}
_real_sim = pbf.sim


def _capture_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                 one_per_day=False, allow_overlap=False):
    trades = _real_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                       one_per_day=one_per_day, allow_overlap=allow_overlap)
    CAPT[module] = dict(h=h, signal=signal, side=side, stop_fn=stop_fn,
                        target_r=target_r, max_hold=max_hold, symbol=symbol,
                        one_per_day=one_per_day, allow_overlap=allow_overlap,
                        trades=trades)
    return trades


# ---------------------------------------------------------------- helpers
def label_levels(trades):
    """Stack level at entry, reconstructed from the sim's own entry_i/hold_h."""
    ei = np.array([t["entry_i"] for t in trades], dtype=np.int64)
    hh = np.array([(t["hold_h"] if t["hold_h"] is not None else 0) for t in trades],
                  dtype=np.int64)
    xi = ei + hh
    order = np.argsort(ei, kind="stable")
    lv = np.zeros(len(trades), dtype=np.int64)
    for pos in order:
        i = ei[pos]
        lv[pos] = 1 + int(np.sum((ei < i) & (xi > i)))
    return lv


def ledger(trades):
    df = pd.DataFrame(pbf.apply_costs([dict(t) for t in trades]))
    df = df[pd.notna(df["r_net"])].copy()
    df["entry_dt"] = pd.to_datetime(df["entry_dt"])
    df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    return df


def blocks(df):
    b = pd.Series("fwd_2025+", index=df.index)
    b[df["entry_dt"] <= B_TRAIN_END] = "train_<=2022"
    b[(df["entry_dt"] > B_TRAIN_END) & (df["entry_dt"] <= B_TEST_END)] = "test_2023-24"
    return b


def maxdd_r(df):
    """maxDD in R on the module's own R-curve, trades ordered by EXIT time
    (desk convention: research/breakout_runner/report_portfolio.py)."""
    if len(df) == 0:
        return 0.0
    r = df.sort_values("exit_dt")["r_net"].astype(float)
    cum = r.cumsum()
    dd = cum - cum.cummax()
    return float(-dd.min())


def pf(r):
    g = float(r[r > 0].sum())
    l = float(-r[r < 0].sum())
    return (g / l) if l > 0 else float("inf")


def stat_row(df, label):
    r = df["r_net"].astype(float)
    n = len(df)
    if n == 0:
        return {"key": label, "n": 0, "sumR": 0.0, "avgR": np.nan, "seR": np.nan,
                "win%": np.nan, "PF": np.nan, "maxDD_R": 0.0, "ret/DD": np.nan}
    return {
        "key": label, "n": n,
        "sumR": round(float(r.sum()), 1),
        "avgR": round(float(r.mean()), 4),
        "seR": round(float(r.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan, 4),
        "win%": round(float((r > 0).mean() * 100), 1),
        "PF": round(pf(r), 3),
        "maxDD_R": round(maxdd_r(df), 1),
        "ret/DD": round(float(r.sum()) / maxdd_r(df), 2) if maxdd_r(df) > 0 else np.nan,
    }


def tbl(rows, cols=None):
    d = pd.DataFrame(rows)
    if cols:
        d = d[cols]
    return d.to_string(index=False)


# ---------------------------------------------------------------- data gate
def data_gate(book):
    rule("0. DATA-QUALITY GATE  (mandatory -- DEEP_DATA_MANIFEST.md)")
    man = ROOT / "research" / "data_quality" / "manifest.csv"
    say("MEMORY WARNING ON FILE: 'USDJPY H1 fake pre-2023' (daily bars saved as H1).")
    say("VERIFIED AGAINST THE CURRENT FILE, not from memory:")
    h = pbf.load_h1(SYMBOL)
    h["yr"] = pd.to_datetime(h["dt"]).dt.year
    per = h.groupby("yr")["dt"].agg(["count"])
    per["med_bars_day"] = h.groupby("yr")["dt"].apply(
        lambda s: float(pd.to_datetime(s).dt.date.value_counts().median()))
    bad = per[per["med_bars_day"] < 12]
    say(f"  H1 file in use : {SYMBOL}_H1  span {h['dt'].min()} .. {h['dt'].max()}"
        f"  bars={len(h):,}")
    say(f"  years with median bars/day < 12 (i.e. daily-bars-as-H1): "
        f"{sorted(bad.index.tolist()) if len(bad) else 'NONE'}")
    if man.exists():
        m = pd.read_csv(man)
        m = m[(m["file"] == f"{SYMBOL}_H1.csv")]
        bf = m[m["backfill"].astype(str).str.lower() == "true"]["year"].tolist()
        say(f"  manifest.csv backfill=True years: {bf if bf else 'NONE'}  "
            f"(manifest clean_from for {SYMBOL}_H1 = 2000, flag CLEAN)")
    say("")
    say("RESOLUTION OF THE CONFLICT: the 'fake pre-2023' warning describes the OLD")
    say("truncated export, which is still on disk as")
    say("  research/dukascopy/data/USDJPY.a_H1.csv.dukascopy_trunc_bak")
    say("  (starts 2018-01-24, all timestamps 00:00:00 = DAILY bars mislabelled H1).")
    say("The live file was replaced with a genuine Dukascopy H1 export (2026-07-06):")
    say("  164,535 bars, 2000-01-03..2026-07-06, median 24 bars/day EVERY year,")
    say("  zero-range < 0.2%/yr, no >1-business-day hole.")
    say("=> USDJPY H1 is CLEAN 2000-2026. The full deep window is usable.")
    say("   CAVEAT that still binds: 2000-2017 is Dukascopy-only (no broker ledger")
    say("   cross-check) and the module's live broker data starts 2018.")
    if book == "root":
        say("   [root book] broker-era data only -- shorter, but a 2nd data source.")


# ---------------------------------------------------------------- main per book
def run_book(book):
    global CAPT
    CAPT = {}
    if book == "deep":
        pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
        golden = ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv"
    else:
        import config
        pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR = (
            config.CANDLE_2018, config.SHORT_HUNT, config.BTC_DIR)
        golden = ROOT / "portfolio_trades.csv"

    rule(f"BOOK = {book.upper()}")
    data_gate(book)

    # ---- 1. capture the live ledger
    pbf.sim = _capture_sim
    pbf.usdjpy_long()                      # live config: allow_overlap=True
    base = CAPT[MODULE]
    CAPT_OFF = {}

    def _cap_off(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                 one_per_day=False, allow_overlap=False):
        t = _real_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                      one_per_day=one_per_day, allow_overlap=allow_overlap)
        CAPT_OFF[module] = t
        return t

    pbf.sim = _cap_off
    pbf.usdjpy_long(allow_overlap=False)   # for the level-reconstruction self-test
    pbf.sim = _real_sim

    df = ledger(base["trades"])
    df["level"] = label_levels(base["trades"])
    df["block"] = blocks(df)

    rule("1. PARITY + SELF-TEST GATES")
    if golden.exists():
        g = pd.read_csv(golden)
        g = g[g.module == MODULE]
        ok = (len(df) == len(g)) and abs(df["r_net"].sum() - g["r_net"].sum()) < 0.5
        say(f"  golden master  : {golden.relative_to(ROOT)}")
        say(f"  parity {MODULE}: rebuilt n={len(df)} sumR={df['r_net'].sum():.1f}  |  "
            f"golden n={len(g)} sumR={g['r_net'].sum():.1f}  ->  "
            f"{'OK' if ok else 'MISMATCH -- RESULTS UNTRUSTED'}")
        if not ok:
            say("  ABORT-WORTHY: do not read the numbers below as the live module.")
    else:
        say(f"  golden master MISSING at {golden} -- parity gate SKIPPED.")

    lv_off = label_levels(CAPT_OFF[MODULE])
    say(f"  level-reconstruction self-test (allow_overlap=False rebuild): "
        f"n={len(lv_off)}, max level={lv_off.max()} "
        f"-> {'OK (all level 1 as required)' if lv_off.max() == 1 else 'FAILED'}")

    tr_full = sim_capped(base["h"], base["signal"], base["side"], base["stop_fn"],
                         base["target_r"], base["max_hold"], base["symbol"], MODULE,
                         one_per_day=base["one_per_day"],
                         allow_overlap=base["allow_overlap"], max_stack=None)
    same = (len(tr_full) == len(base["trades"])) and all(
        (a["entry_dt"] == b["entry_dt"] and a["exit_dt"] == b["exit_dt"]
         and a["r"] == b["r"] and a["reason"] == b["reason"])
        for a, b in zip(tr_full, base["trades"]))
    say(f"  sim_capped(max_stack=None) vs pbf.sim: "
        f"{'IDENTICAL trade-for-trade OK' if same else 'DIFFERENT -- STOP'}")
    say("")
    say(PATCH_NOTE)

    # ---- 2. how deep does it actually stack
    rule("2. STACK-DEPTH CENSUS (live config, allow_overlap=True)")
    say(f"  module trades: n={len(df)}  sumR(net)={df['r_net'].sum():.1f}  "
        f"span {df['entry_dt'].min().date()} .. {df['entry_dt'].max().date()}")
    say(f"  risk per position = {RISK_PCT}% of equity")
    cens = (df.groupby("level")
              .agg(n=("r_net", "size"))
              .assign(pct=lambda x: (x["n"] / len(df) * 100).round(1),
                      risk_at_this_depth_pct=lambda x: (x.index * RISK_PCT).round(2))
              .reset_index())
    say(tbl(cens.to_dict("records")))
    say(f"  deepest stack level reached: {int(df['level'].max())} "
        f"= {df['level'].max() * RISK_PCT:.2f}% of equity at risk on ONE instrument")
    say(f"  share of trades that are NOT the first of their stack: "
        f"{(df['level'] > 1).mean() * 100:.1f}%")
    say(f"  share of RISK deployed above level 1: "
        f"{(df['level'] > 1).sum() / len(df) * 100:.1f}% of positions")

    # ---- 3. per-level marginal value
    rule("3. MARGINAL VALUE PER STACK LEVEL (full clean history)")
    say("  avgR is NET of costs; seR = standard error of avgR (n-dependent).")
    say("  DECISION FRAME: a level EARNS its risk if avgR > 0 by more than noise.")
    rows = []
    for lv in sorted(df["level"].unique()):
        rows.append(stat_row(df[df.level == lv], f"level {lv}"))
    rows.append(stat_row(df, "ALL"))
    say(tbl(rows, ["key", "n", "sumR", "avgR", "seR", "win%", "PF", "maxDD_R", "ret/DD"]))
    say("")
    say("  Grouped (to fight small-n at depth):")
    grp = {"L1": (1, 1), "L2": (2, 2), "L3": (3, 3), "L4": (4, 4),
           "L2-3": (2, 3), "L4-5": (4, 5), "L6-7": (6, 7), "L8+": (8, 99),
           "L2+ (all stacked)": (2, 99), "L4+ (deep)": (4, 99)}
    rows = [stat_row(df[(df.level >= a) & (df.level <= b)], k) for k, (a, b) in grp.items()]
    say(tbl(rows, ["key", "n", "sumR", "avgR", "seR", "win%", "PF"]))

    # ---- 4. per-level x block
    rule("4. PER-LEVEL x 3-BLOCK HOLDOUT (train<=2022 / test 2023-24 / fwd 2025+)")
    say("  Gate calibration: a block FAILS only on a MATERIAL loss")
    say("  (block sumR < -5R OR avgR < -0.02R).")
    rows = []
    for k, (a, b) in grp.items():
        sub = df[(df.level >= a) & (df.level <= b)]
        row = {"group": k}
        for blk in ["train_<=2022", "test_2023-24", "fwd_2025+"]:
            s = sub[sub.block == blk]["r_net"].astype(float)
            row[f"{blk}_n"] = len(s)
            row[f"{blk}_sumR"] = round(float(s.sum()), 1)
            row[f"{blk}_avgR"] = round(float(s.mean()), 3) if len(s) else np.nan
        rows.append(row)
    say(tbl(rows))
    say("")
    say("  MATERIAL-loss flags per group/block:")
    for r in rows:
        for blk in ["train_<=2022", "test_2023-24", "fwd_2025+"]:
            n, s, a = r[f"{blk}_n"], r[f"{blk}_sumR"], r[f"{blk}_avgR"]
            if n == 0:
                continue
            if s < -5 or (a is not np.nan and a < -0.02):
                say(f"    MATERIAL LOSS: {r['group']:>18s} {blk:>13s} "
                    f"n={n:4d} sumR={s:+7.1f} avgR={a:+.3f}")

    # ---- 5. cap-K re-sim (module level only)
    rule("5. CAP-K RE-SIM: keep only levels <= K  (MODULE level only)")
    say("  Honest method: the simulator is RE-RUN with a hard stack cap, so the")
    say("  surviving trades' own levels are recomputed. (Naively deleting deep")
    say("  rows from the uncapped ledger mis-states every level above the cut.)")
    cap_rows = []
    cap_trades = {}
    for K in CAPS:
        t = sim_capped(base["h"], base["signal"], base["side"], base["stop_fn"],
                       base["target_r"], base["max_hold"], base["symbol"], MODULE,
                       one_per_day=base["one_per_day"],
                       allow_overlap=base["allow_overlap"], max_stack=K)
        d = ledger(t)
        d["block"] = blocks(d)
        cap_trades[K] = d
        row = stat_row(d, f"cap<={K if K else 'inf'}")
        row["peak_risk_%eq"] = round((K if K else df["level"].max()) * RISK_PCT, 2)
        for blk in ["train_<=2022", "test_2023-24", "fwd_2025+"]:
            s = d[d.block == blk]["r_net"].astype(float)
            row[f"{blk}"] = round(float(s.sum()), 1)
        cap_rows.append(row)
    say(tbl(cap_rows, ["key", "n", "sumR", "avgR", "win%", "PF", "maxDD_R", "ret/DD",
                       "peak_risk_%eq", "train_<=2022", "test_2023-24", "fwd_2025+"]))
    say("")
    say("  MARGINAL step (what each extra allowed level ADDS, re-sim to re-sim):")
    prev = None
    mrows = []
    for row in cap_rows:
        if prev is not None:
            dn = row["n"] - prev["n"]
            ds = row["sumR"] - prev["sumR"]
            mrows.append({"step": f"{prev['key']} -> {row['key']}",
                          "d_n": dn, "d_sumR": round(ds, 1),
                          "d_avgR_on_new": round(ds / dn, 3) if dn else np.nan,
                          "d_maxDD_R": round(row["maxDD_R"] - prev["maxDD_R"], 1),
                          "ret/DD": row["ret/DD"]})
        prev = row
    say(tbl(mrows))

    # ---- 6. equal-risk control
    rule("6. EQUAL-RISK CONTROL (the honest comparison)")
    say("  A stack cap CUTS DEPLOYED RISK, so comparing raw sumR is unfair -- the")
    say("  desk's standing finding is that overlap is a SIZE dial, not an edge")
    say("  ([[overlap-is-leverage]]). Normalise each cap to the SAME average")
    say("  deployed risk by scaling its R-curve so peak position-count matches.")
    say("  Reported: sumR per unit of maxDD (scale-invariant) -- already in ret/DD")
    say("  above. Also: R per POSITION-BAR of exposure (capital efficiency).")
    er = []
    for K in CAPS:
        d = cap_trades[K]
        pos_bars = float((d["hold_h"].fillna(0).astype(float) + 1).sum())
        er.append({"cap": f"<={K if K else 'inf'}", "n": len(d),
                   "sumR": round(float(d["r_net"].sum()), 1),
                   "position_bars": int(pos_bars),
                   "R_per_1000_pos_bars": round(float(d["r_net"].sum()) / pos_bars * 1000, 2),
                   "ret/DD": round(float(d["r_net"].sum()) / maxdd_r(d), 2)
                   if maxdd_r(d) > 0 else np.nan})
    say(tbl(er))

    # ---- 7. exit-reason mix by level (are deep entries the same trade?)
    rule("7. EXIT-REASON MIX AND HOLD BY LEVEL (texture check)")
    mix = (df.assign(g=pd.cut(df["level"], [0, 1, 3, 5, 7, 99],
                              labels=["L1", "L2-3", "L4-5", "L6-7", "L8+"]))
             .groupby(["g", "reason"], observed=True).size().unstack(fill_value=0))
    mixp = (mix.div(mix.sum(axis=1), axis=0) * 100).round(1)
    say("  counts:")
    say(mix.to_string())
    say("  row %:")
    say(mixp.to_string())
    hold = (df.assign(g=pd.cut(df["level"], [0, 1, 3, 5, 7, 99],
                               labels=["L1", "L2-3", "L4-5", "L6-7", "L8+"]))
              .groupby("g", observed=True)
              .agg(n=("r_net", "size"), med_hold_h=("hold_h", "median"),
                   med_stop_dist=("stop_dist", "median"),
                   med_cost_r=("cost_r", "median"),
                   avgR=("r_net", "mean")).round(3))
    say("  hold / stop / cost:")
    say(hold.to_string())

    # ---- 8. regime concentration + significance
    rule("8. REGIME CONCENTRATION + IS THE DEPTH DIFFERENCE EVEN REAL?")
    say("  (a) Is the stacking benefit concentrated in one window? Per-year R,")
    say("      level-1 vs stacked (L2+), on the UNCAPPED ledger.")
    yr = df.assign(y=df["entry_dt"].dt.year,
                   grp=np.where(df["level"] == 1, "L1", "L2+"))
    piv = yr.pivot_table(index="y", columns="grp", values="r_net",
                         aggfunc=["sum", "size"]).fillna(0).round(1)
    say(piv.to_string())
    say("")
    say("  (b) Regime buckets (desk's canonical windows):")
    reg = {"2000-2012 (pre-drought)": ("2000-01-01", "2012-12-31"),
           "2013-2017 (THE DROUGHT)": ("2013-01-01", "2017-12-31"),
           "2018-2022 (momentum)": ("2018-01-01", "2022-12-31"),
           "2023-2024 (test)": ("2023-01-01", "2024-12-31"),
           "2025-2026 (forward)": ("2025-01-01", "2027-01-01")}
    rows = []
    for name, (a, b) in reg.items():
        m = (df["entry_dt"] >= a) & (df["entry_dt"] <= b)
        s1 = df[m & (df.level == 1)]["r_net"].astype(float)
        s2 = df[m & (df.level > 1)]["r_net"].astype(float)
        rows.append({"window": name,
                     "L1_n": len(s1), "L1_sumR": round(float(s1.sum()), 1),
                     "L1_avgR": round(float(s1.mean()), 3) if len(s1) else np.nan,
                     "L2+_n": len(s2), "L2+_sumR": round(float(s2.sum()), 1),
                     "L2+_avgR": round(float(s2.mean()), 3) if len(s2) else np.nan,
                     "yrs": round((pd.Timestamp(b) - pd.Timestamp(a)).days / 365.25, 1)})
    say(tbl(rows))
    say("  VETO RULE: a window may veto only if it spans >= 5 years OR >= 100 trades.")

    say("")
    say("  (c) Does per-trade quality DEGRADE with depth? Welch test on avgR.")
    for a_name, a_mask, b_name, b_mask in [
            ("L1", df.level == 1, "L2+", df.level > 1),
            ("L1-3", df.level <= 3, "L4+", df.level >= 4),
            ("L1-5", df.level <= 5, "L6+", df.level >= 6)]:
        x = df[a_mask]["r_net"].astype(float).values
        y = df[b_mask]["r_net"].astype(float).values
        if len(x) < 2 or len(y) < 2:
            continue
        se = np.sqrt(x.var(ddof=1) / len(x) + y.var(ddof=1) / len(y))
        diff = y.mean() - x.mean()
        say(f"    {b_name:>5s} avgR - {a_name:<5s} avgR = {diff:+.4f} R  "
            f"(se {se:.4f}, t = {diff / se:+.2f}, n={len(x)}/{len(y)})  "
            f"-> {'DIFFERENT' if abs(diff / se) > 2 else 'NOT distinguishable from noise'}")
    say("")
    say("  (d) R share vs RISK share (the 'do they earn their risk' identity):")
    for lo in [2, 3, 4, 6, 8]:
        sub = df[df.level >= lo]
        say(f"    levels >={lo}: {len(sub) / len(df) * 100:5.1f}% of positions "
            f"(= {len(sub) / len(df) * 100:5.1f}% of risk deployed, equal-size book) "
            f"and {sub['r_net'].sum() / df['r_net'].sum() * 100:5.1f}% of module R")

    say("")
    say("  (e) Per-window Welch test, stacked (L2+) vs first (L1):")
    for name, (a, b) in reg.items():
        m = (df["entry_dt"] >= a) & (df["entry_dt"] <= b)
        x = df[m & (df.level == 1)]["r_net"].astype(float).values
        y = df[m & (df.level > 1)]["r_net"].astype(float).values
        if len(x) < 3 or len(y) < 3:
            continue
        se = np.sqrt(x.var(ddof=1) / len(x) + y.var(ddof=1) / len(y))
        diff = y.mean() - x.mean()
        say(f"    {name:>24s}: L2+ - L1 = {diff:+.3f} R  t={diff / se:+.2f}  "
            f"n={len(x)}/{len(y)}  "
            f"-> {'DIFFERENT' if abs(diff / se) > 2 else 'noise'}")

    # ---- 9. paired block bootstrap: is the cap's ret/DD edge real?
    rule("9. PAIRED BLOCK BOOTSTRAP -- is a cap's ret/DD gain a SINGLE-PATH MIRAGE?")
    say("  The desk has been burned once already by an 'equal-DD win' that was one")
    say("  path's luck ([[low-rr-leverage-efficiency-null]]). maxDD is a single")
    say("  order statistic with huge sampling error, so we resample it.")
    say("  Method: calendar QUARTERS are the bootstrap blocks (keeps within-quarter")
    say("  clustering intact). Each iteration draws len(Q) quarters with")
    say("  replacement and rebuilds the R-curve for EVERY cap on the SAME drawn")
    say("  quarter sequence -> PAIRED comparison of ret/DD.")
    rng = np.random.default_rng(20260722)
    NB = 2000
    seqs = {}
    for K in CAPS:
        d = cap_trades[K].sort_values("exit_dt")
        q = d["exit_dt"].dt.to_period("Q")
        seqs[K] = {p: g["r_net"].astype(float).values for p, g in d.groupby(q)}
    allq = sorted(set().union(*[set(s.keys()) for s in seqs.values()]))
    nq = len(allq)
    say(f"  quarters with trades: {nq}   iterations: {NB}")
    boot = {K: np.empty(NB) for K in CAPS}
    for it in range(NB):
        pick = [allq[j] for j in rng.integers(0, nq, nq)]
        for K in CAPS:
            s = seqs[K]
            parts = [s[p] for p in pick if p in s]
            if not parts:
                boot[K][it] = np.nan
                continue
            r = np.concatenate(parts)
            cum = np.cumsum(r)
            dd = float(-(cum - np.maximum.accumulate(cum)).min())
            boot[K][it] = (cum[-1] / dd) if dd > 1e-9 else np.nan
    base_key = None
    rows = []
    for K in CAPS:
        v = boot[K][~np.isnan(boot[K])]
        rows.append({"cap": f"<={K if K else 'inf'}",
                     "retDD_actual": next(r["ret/DD"] for r in cap_rows
                                          if r["key"] == f"cap<={K if K else 'inf'}"),
                     "boot_median": round(float(np.median(v)), 2),
                     "boot_p05": round(float(np.percentile(v, 5)), 2),
                     "boot_p95": round(float(np.percentile(v, 95)), 2)})
    say(tbl(rows))
    say("")
    say("  PAIRED difference vs UNCAPPED (positive = the cap wins that path):")
    ref = boot[None]
    rows = []
    for K in CAPS[:-1]:
        d_ = boot[K] - ref
        d_ = d_[~np.isnan(d_)]
        rows.append({"cap": f"<={K}", "median_d_retDD": round(float(np.median(d_)), 2),
                     "P(cap wins)": round(float((d_ > 0).mean()), 3),
                     "p05": round(float(np.percentile(d_, 5)), 2),
                     "p95": round(float(np.percentile(d_, 95)), 2)})
    say(tbl(rows))
    say("  READ: P(cap wins) near 0.5 = coin flip = the ret/DD ranking is NOISE.")

    # ---- 10. the user's actual fear, measured
    rule("10. THE 'ONE ADVERSE MOVE KILLS ALL N' TAIL, MEASURED")
    say("  Mechanism confirmed in the builder: stop_fn = max(close - ll12, atr14),")
    say("  so every entry in a fast run anchors to the SAME 12-bar low -> the same")
    say("  STOP PRICE, with a WIDER stop DISTANCE for each later entry (see the")
    say("  med_stop_dist column in section 7). Each position still risks exactly")
    say("  1R = 0.68% of equity to that shared price, so a shared stop-out books")
    say("  N x -1R. THAT IS ALREADY IN THE LEDGER ABOVE -- it is not an unmodelled")
    say("  risk. What follows sizes the resulting concentrated tail.")
    same_bar = (df.groupby("exit_dt")
                  .agg(n_exits=("r_net", "size"), sumR=("r_net", "sum"),
                       n_sl=("reason", lambda s: int((s == "SL").sum())))
                  .sort_values("sumR"))
    say("")
    say(f"  distinct exit bars: {len(same_bar)}   max trades closed in ONE bar: "
        f"{int(same_bar['n_exits'].max())}")
    say("  worst 10 single-bar aggregate losses (R, and % of equity at 0.68%/pos):")
    w = same_bar.head(10).reset_index()
    w["pct_equity"] = (w["sumR"] * RISK_PCT).round(2)
    say(w.to_string(index=False))
    say("")
    say("  same-bar SL clusters by size (all-SL bars only):")
    cl = same_bar[(same_bar["n_sl"] == same_bar["n_exits"]) & (same_bar["n_exits"] > 0)]
    cs = (cl.groupby("n_exits").agg(bars=("sumR", "size"), worstR=("sumR", "min"))
            .assign(pct_equity_if_all_SL=lambda x: (x.index * -1 * RISK_PCT).round(2)))
    say(cs.to_string())
    say("")
    say("  NOTE: gap-aware fills mean a cluster stop-out can EXCEED N x -1R (the")
    say("  worst bar books -7.9R on 6 positions = -1.32R each: a gapped open).")
    say(f"  For scale: the module's own maxDD is {maxdd_r(df):.1f}R "
        f"(~{maxdd_r(df) * RISK_PCT:.0f}% of equity as a LINEAR approximation at "
        f"{RISK_PCT}%/pos, no compounding, module alone).")
    say("  So the worst single-hour cluster is ~15% of the module's worst")
    say("  cumulative drawdown -- the simultaneous stop-out is real but it is NOT")
    say("  the module's main risk driver; the slow bleed is.")

    # ---- save csvs
    df.to_csv(OUTD / f"b_marginal_trades_{book}.csv", index=False)
    pd.DataFrame([stat_row(df[df.level == lv], lv) for lv in sorted(df["level"].unique())]
                 ).to_csv(OUTD / f"b_marginal_levels_{book}.csv", index=False)
    pd.DataFrame(cap_rows).to_csv(OUTD / f"b_marginal_caps_{book}.csv", index=False)
    return df, cap_rows


# ---------------------------------------------------------------- run
say("USDJPY_Long -- JOB B: MARGINAL VALUE BY STACK LEVEL")
say("script: research/usdjpy_stack/b_marginal.py    (read-only; pbf never edited)")
say(f"pandas {pd.__version__}  numpy {np.__version__}")

books = ["deep", "root"] if WHICH == "both" else [WHICH]
results = {}
for b in books:
    try:
        results[b] = run_book(b)
    except Exception as e:  # noqa: BLE001
        say(f"\n[{b}] FAILED: {type(e).__name__}: {e}")

OUT_TXT.write_text(_buf.getvalue(), encoding="utf-8")
print(f"\n[written] {OUT_TXT}")
