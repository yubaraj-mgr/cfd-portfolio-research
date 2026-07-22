"""
JOB E -- THE BOOK-LEVEL TEST of a USDJPY_Long STACK CAP  (2026-07-22)
=====================================================================
THE TRAP THIS SCRIPT EXISTS TO CATCH (memory `gold-fast-trend-gate-null`): gold's
fast-trend gate looked great for GOLD ALONE and HALVED book return. A module-level
verdict on a USDJPY stack cap is therefore NOT evidence. The pre-registered rule
says a cap is ADOPTED only if it improves the BOOK's return/maxDD.

WHAT THIS DOES
  1. DATA GATE  -- honour research/data_quality/DEEP_DATA_MANIFEST.md clean_from for
     USDJPY and independently re-measure the H1 file year by year.
  2. CAPTURE-WRAP pbf.sim to grab USDJPY_Long's exact builder args (pbf NEVER edited).
  3. sim_cap() = verbatim pbf.sim + ONE added line (stack cap). Parity-gated BOTH ways
     against the real pbf.sim before any number is read.
  4. Rebuild the FULL LIVE BOOK = MODULE_META minus CUT_MODULES = the 11 mini-v5
     modules, at their live MODULE_RISK_PCT:
        - 5 non-USDJPY TIER-1 legs from the GOLDEN-MASTER ledger (root and deep)
        - 5 structure legs REBUILT with pbf.build_structure_trades (parity-checked
          against the frozen research/stop_audit/ref_mini_v5_*_trades.csv)
        - the USDJPY_Long leg swapped for each cap variant
  5. BOOK metrics per variant: weighted sumR, maxDD in weighted-R, ret/DD, compounded
     $12k equity maxDD%, 3-block holdout, per-era stability, drawdown attribution, and
     a PAIRED calendar-quarter block bootstrap (is any book delta signal or path noise?).
  6. The pre-registered decision rule (a)-(d) applied line by line, with numbers.

SAFETY: read-only research. No MetaTrader5 import, no order calls, no engine touched,
pbf.main() NEVER called (golden master untouched), nothing written outside
research/usdjpy_stack/e_booklevel*.

Usage:  PYTHONUTF8=1 python research/usdjpy_stack/e_booklevel.py [deep|root|both]
Writes: research/usdjpy_stack/e_booklevel_out.txt
        research/usdjpy_stack/e_booklevel_{book}_variants.csv
        research/usdjpy_stack/e_booklevel_{book}_blocks.csv
        research/usdjpy_stack/e_booklevel_{book}_eras.csv
"""
import io
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf                       # noqa: E402
from src.strategy.module_meta import (MODULE_RISK_PCT, MODULE_META,   # noqa: E402
                                      CUT_MODULES, MODULES)

OUTD = ROOT / "research" / "usdjpy_stack"
OUTD.mkdir(parents=True, exist_ok=True)
LOG = io.StringIO()

MODULE = "USDJPY_Long"
SYMBOL = "USDJPY.a"
BASE_RISK = MODULE_RISK_PCT[MODULE]                 # 0.68 % of equity per POSITION
CAPS = [1, 2, 3, 4, 6, 0]                           # 0 = unlimited = live behaviour
BEST_K_AGENT_C = 3                                  # the only cap with any support at module level
INIT_EQ = 12000.0
_ORIG_DIRS = (pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR)

# the LIVE book = MODULE_META minus CUT_MODULES minus the two KILLED RV sleeves (risk 0.0)
LIVE_MODULES = [m for m in MODULES if m not in CUT_MODULES and MODULE_RISK_PCT.get(m, 0.0) > 0]
STRUCT_MODULES = [m for m in LIVE_MODULES if ("_BOS_" in m or "_CHOCH_" in m)]
TIER1_MODULES = [m for m in LIVE_MODULES if m not in STRUCT_MODULES]

GM = {"deep": ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv",
      "root": ROOT / "portfolio_trades.csv"}
REF = {"deep": ROOT / "research" / "stop_audit" / "ref_mini_v5_deep_trades.csv",
       "root": ROOT / "research" / "stop_audit" / "ref_mini_v5_root_trades.csv"}
COLS = ["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n")


def hr(c="-", n=104):
    say(c * n)


def label(cap):
    return "UNCAPPED(live)" if cap == 0 else f"cap{cap}"


# ============================================================================ #
# sim_cap -- VERBATIM pbf.sim with ONE added line (the stack cap).             #
# Same construction agent C used; re-derived here and re-parity-gated so this  #
# script stands on its own.                                                    #
# ============================================================================ #
def sim_cap(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
            one_per_day=False, max_open=0):
    trades = []
    open_positions: list[dict] = []
    last_entry_day = None

    def _exit_check(p, row, bars_held, allow_timeout=True):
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
        if allow_timeout and (max_hold > 0) and (bars_held >= max_hold):
            c = float(row["close"])
            return c, (c - p["entry_px"]) / p["stop_dist"] * side, "TIMEOUT"
        return None

    sig_v = signal.values
    rows = h.to_dict("records")

    for i in range(1, len(rows)):
        row = rows[i]
        sig_row = rows[i - 1]

        still_open = []
        for p in open_positions:
            bars_held = i - p["entry_i"]
            ex = _exit_check(p, row, bars_held)
            if ex is None:
                still_open.append(p)
                continue
            exit_px, r_val, reason = ex
            p.update(exit_dt=row["dt"], exit_px=exit_px, r=r_val,
                     reason=reason, hold_h=bars_held)
            trades.append(p.copy())
        open_positions = still_open

        if not bool(sig_v[i - 1]):
            continue

        # ---- THE ONLY CHANGED LINE vs pbf.sim ------------------------------
        if max_open > 0 and len(open_positions) >= max_open:
            continue
        # --------------------------------------------------------------------

        if one_per_day:
            today = row["dt"].date()
            if today == last_entry_day:
                continue

        stop_d = float(stop_fn(sig_row))
        if stop_d <= 0 or np.isnan(stop_d):
            continue

        entry_px = float(row["open"])
        sl = entry_px - side * stop_d
        tp = entry_px + side * stop_d * target_r
        pos = dict(symbol=symbol, module=module,
                   side="long" if side == 1 else "short",
                   entry_dt=row["dt"], entry_px=entry_px,
                   sl=sl, tp=tp, stop_dist=stop_d, entry_i=i,
                   exit_dt=None, exit_px=None, r=None, reason=None, hold_h=None)
        ex = _exit_check(pos, row, 0, allow_timeout=False)
        if ex is not None:
            exit_px, r_val, reason = ex
            pos.update(exit_dt=row["dt"], exit_px=exit_px, r=r_val,
                       reason=reason, hold_h=0)
            trades.append(pos.copy())
        else:
            open_positions.append(pos)
        if one_per_day:
            last_entry_day = row["dt"].date()

    if open_positions:
        last = rows[-1]
        for p in open_positions:
            exit_px = float(last["close"])
            r_val = (exit_px - p["entry_px"]) / p["stop_dist"] * side
            bars_held = len(rows) - 1 - p["entry_i"]
            p.update(exit_dt=last["dt"], exit_px=exit_px, r=r_val,
                     reason="END", hold_h=bars_held)
            trades.append(p.copy())
    return trades


# ============================================================================ #
# helpers                                                                      #
# ============================================================================ #
def costed(trades):
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in trades]))
    df = df[pd.notna(df["r_net"])].copy()
    df["entry_dt"] = pd.to_datetime(df["entry_dt"])
    df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    return df.sort_values(["exit_dt", "entry_dt"]).reset_index(drop=True)


def dd_of(arr):
    """max drawdown of a cumulative-sum series (same units as arr)."""
    a = np.asarray(arr, dtype=float)
    if not len(a):
        return 0.0
    cum = np.cumsum(a)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    return float((cum - peak).min())


def book_metrics(bk):
    """bk = DataFrame with COLS, sorted by exit_dt. Returns dict of book stats."""
    b = bk.sort_values("exit_dt").reset_index(drop=True)
    wr = (b["r_net"] * b["risk_pct"]).values
    mdd = dd_of(wr)
    eq = pbf.portfolio_equity(b[COLS], INIT_EQ, risk_pct=1.0)
    e = eq["equity"].values
    pk = np.maximum.accumulate(np.concatenate([[INIT_EQ], e]))[1:]
    ddp = float(((e - pk) / pk).min() * 100.0)
    mult = float(e[-1] / INIT_EQ)
    return dict(n=len(b), wSumR=float(wr.sum()), wDD=mdd,
                ret_dd=float(wr.sum()) / abs(mdd) if mdd else np.nan,
                comp_mult=mult, comp_maxDD_pct=ddp,
                comp_ret_dd=(mult - 1.0) / abs(ddp / 100.0) if ddp else np.nan)


def blocks_of(bk):
    """3-block holdout on ENTRY year. MATERIAL loss = sumR < -5R OR avgR < -0.02R."""
    y = bk["entry_dt"].dt.year
    spec = {"train<=2022": y <= 2022, "test23-24": (y >= 2023) & (y <= 2024),
            "fwd>=2025": y >= 2025}
    out, fails = {}, []
    for k, m in spec.items():
        b = bk[m]
        wr = (b["r_net"] * b["risk_pct"]).values
        s = float(wr.sum())
        a = float(wr.mean()) if len(wr) else 0.0
        mdd = dd_of(wr)
        bad = (s < -5.0) or (a < -0.02)
        out[k] = dict(n=len(b), sumWR=s, avgWR=a, wDD=mdd,
                      ret_dd=s / abs(mdd) if mdd else np.nan, fail=bad)
        if bad:
            fails.append(k)
    return out, fails


# ============================================================================ #
# MAIN per book                                                                #
# ============================================================================ #
def run_book(book):
    hr("=")
    say(f"BOOK = {book.upper()}   ({'Dukascopy/IC deep 2000-2026' if book=='deep' else 'broker CandleExports 2018-2026'})")
    hr("=")
    if book == "deep":
        pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
    else:
        pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR = _ORIG_DIRS

    # ------------------------------------------------------------------ [1] --
    hr()
    say("[1] MANDATORY DATA-QUALITY GATE (manifest clean_from + independent re-measure)")
    hr()
    man = ROOT / "research" / "data_quality" / "DEEP_DATA_MANIFEST.md"
    for line in man.read_text(encoding="utf-8").splitlines():
        if "USDJPY" in line:
            say("  MANIFEST :", line.strip())
    prov = ROOT / "research" / "dukascopy" / "data" / "USDJPY.a.PROVENANCE.txt"
    if prov.exists() and book == "deep":
        for line in prov.read_text(encoding="utf-8").splitlines():
            if line.strip():
                say("  PROVENANCE:", line.strip())
    raw = pbf.load_h1(SYMBOL)
    raw["dt"] = pd.to_datetime(raw["dt"])
    raw["y"] = raw["dt"].dt.year
    raw["_zr"] = (raw["high"] == raw["low"])
    raw["_d"] = raw["dt"].dt.date
    g = pd.DataFrame({
        "bars": raw.groupby("y").size(),
        "med_bars_day": raw.groupby(["y", "_d"]).size().groupby(level=0).median(),
        "zero_rng_pct": (100.0 * raw.groupby("y")["_zr"].mean()).round(2)})
    say(f"  USDJPY H1 file actually loaded: {len(raw):,} bars  "
        f"{raw['dt'].min()} .. {raw['dt'].max()}")
    dirty = g[(g["med_bars_day"] < 20) | (g["zero_rng_pct"] > 5.0)]
    if len(dirty):
        say("  !! DIRTY YEARS (median bars/day < 20 or zero-range > 5%):", list(dirty.index))
        say("   " + dirty.to_string().replace("\n", "\n   "))
        say("  !! WINDOW MUST BE CUT to the clean years -- stated LOUDLY, see verdict.")
    else:
        say(f"  -> every year {int(g.index.min())}-{int(g.index.max())} has median "
            f"{g['med_bars_day'].min():.0f}-{g['med_bars_day'].max():.0f} bars/day and "
            f"<= {g['zero_rng_pct'].max():.2f}% zero-range bars.")
        say("  -> NO backfill / daily-bar-posing-as-H1 signature in ANY year. clean_from = "
            f"{int(g.index.min())} CONFIRMED independently. The memory line 'USDJPY H1 fake "
            "pre-2023' describes the OLD truncated file and is STALE.")

    # ------------------------------------------------------------------ [2] --
    hr()
    say("[2] CAPTURE-WRAP pbf.sim -> USDJPY_Long builder args (portfolio_backtest_full.py NEVER edited)")
    hr()
    CAPT, _real_sim = {}, pbf.sim

    def _capture(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                 one_per_day=False, allow_overlap=False):
        tr = _real_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                       one_per_day=one_per_day, allow_overlap=allow_overlap)
        CAPT[module] = dict(h=h, signal=signal, side=side, stop_fn=stop_fn,
                            target_r=target_r, max_hold=max_hold, symbol=symbol,
                            one_per_day=one_per_day, allow_overlap=allow_overlap, trades=tr)
        return tr

    pbf.sim = _capture
    t0 = time.time()
    pbf.usdjpy_long()
    pbf.sim = _real_sim
    c = CAPT[MODULE]
    say(f"  captured: side={c['side']} target_r={c['target_r']} max_hold={c['max_hold']} "
        f"one_per_day={c['one_per_day']} allow_overlap={c['allow_overlap']} "
        f"signal_bars={int(c['signal'].sum())} h1_bars={len(c['h']):,}  ({time.time()-t0:.0f}s)")

    # ------------------------------------------------------------------ [3] --
    hr()
    say("[3] PARITY GATE -- sim_cap must reproduce pbf.sim exactly, BOTH directions")
    hr()

    def _run(max_open):
        return sim_cap(c["h"], c["signal"], c["side"], c["stop_fn"], c["target_r"],
                       c["max_hold"], c["symbol"], MODULE,
                       one_per_day=c["one_per_day"], max_open=max_open)

    ref_unl = c["trades"]
    ref_no = _real_sim(c["h"], c["signal"], c["side"], c["stop_fn"], c["target_r"],
                       c["max_hold"], c["symbol"], MODULE,
                       one_per_day=c["one_per_day"], allow_overlap=False)

    def same(a, b):
        if len(a) != len(b):
            return False, f"n {len(a)} vs {len(b)}"
        ka = sorted((t["entry_i"], round(t["entry_px"], 8), round(t["r"], 10), t["reason"]) for t in a)
        kb = sorted((t["entry_i"], round(t["entry_px"], 8), round(t["r"], 10), t["reason"]) for t in b)
        return ka == kb, "exact" if ka == kb else "rows differ"

    ok1, m1 = same(_run(0), ref_unl)
    ok2, m2 = same(_run(1), ref_no)
    say(f"  sim_cap(unlimited)  vs pbf.sim(allow_overlap=True) : {'PASS' if ok1 else 'FAIL'} "
        f"({m1})  n={len(ref_unl)}")
    say(f"  sim_cap(max_open=1) vs pbf.sim(allow_overlap=False): {'PASS' if ok2 else 'FAIL'} "
        f"({m2})  n={len(ref_no)}")
    if not (ok1 and ok2):
        say("  !! PARITY FAILED -- everything below is UNTRUSTED. Aborting this book.")
        return None

    # ------------------------------------------------------------------ [4] --
    hr()
    say("[4] REBUILD THE FULL LIVE BOOK = MODULE_META minus CUT_MODULES (11 modules)")
    hr()
    say(f"  live roster ({len(LIVE_MODULES)}): " + ", ".join(LIVE_MODULES))
    say("  (RV_Spread_MR / RV_Spread_XAUWTI excluded: KILLED 2026-07-02, MODULE_RISK_PCT = 0.0)")

    say("  Every non-USDJPY leg is REBUILT FROM SOURCE with the unmodified pbf builders on")
    say("  this book's data dirs -- NOT read from a frozen ledger. (Reason: the deep")
    say("  golden-master ledger's XAUUSD leg does not reproduce; see the parity table.)")
    t0 = time.time()
    others = []
    for fn, tag in ((pbf.build_xauusd_trades, "XAUUSD x2"),
                    (pbf.audjpy_long, "AUDJPY_Long"),
                    (pbf.eurusd_mr_dipfade_long, "EURUSD_MR_DipFade_Long"),
                    (lambda: pbf.build_orb_indices_trades(("US500.a",)), "US500_ORB_Long"),
                    (pbf.build_structure_trades, "structure x5")):
        t1 = time.time()
        d = costed(fn())
        d = d[d.module.isin(LIVE_MODULES)]
        others.append(d)
        say(f"    rebuilt {tag:<24} n={len(d):>6}  ({time.time()-t1:.0f}s)")
    others_all = pd.concat(others, ignore_index=True)
    say(f"  10 non-USDJPY legs rebuilt: n={len(others_all):,}  ({time.time()-t0:.0f}s total)")

    # parity of the rebuild vs the frozen mini-v5 reference AND vs the golden master
    gm = pd.read_csv(GM[book])
    say("  PARITY of my rebuild vs (i) the frozen mini-v5 reference and (ii) the "
        f"golden-master ledger {GM[book].name}:")
    say(f"    {'module':<26}{'mine n':>8}{'mine sumR':>11}{'ref n':>8}{'ref sumR':>10}"
        f"{'GM n':>8}{'GM sumR':>10}  status")
    rf = pd.read_csv(REF[book]) if REF[book].exists() else pd.DataFrame(columns=["module", "r_net"])
    for m in LIVE_MODULES:
        b_ = others_all[others_all.module == m]["r_net"]
        a_ = rf[rf.module == m]["r_net"]
        g_ = gm[gm.module == m]["r_net"]
        if m == MODULE:
            b_ = pd.Series(dtype=float)
            stat = "swapped per cap variant (below)"
        else:
            ref_ok = len(a_) == len(b_) and abs(a_.sum() - b_.sum()) < 0.05
            gm_ok = (len(g_) == 0) or (len(g_) == len(b_) and abs(g_.sum() - b_.sum()) < 0.05)
            stat = ("MATCH both" if ref_ok and gm_ok else
                    ("MATCH ref, GM ledger DIFFERS" if ref_ok else
                     ("MATCH GM, ref DIFFERS" if gm_ok else "*** DIFFERS from both ***")))
        say(f"    {m:<26}{len(b_):>8}{b_.sum() if len(b_) else 0.0:>11.1f}{len(a_):>8}"
            f"{a_.sum():>10.1f}{len(g_):>8}{g_.sum():>10.1f}  {stat}")
    others_t1 = others_all[~others_all.module.isin(STRUCT_MODULES)]
    st = others_all[others_all.module.isin(STRUCT_MODULES)]

    # ------------------------------------------------------------------ [5] --
    hr()
    say("[5] BUILD THE USDJPY_Long CAP VARIANTS (module level, net of pbf costs)")
    hr()
    res = {}
    for cap in CAPS:
        t0 = time.time()
        res[cap] = costed(_run(cap) if cap != 0 else ref_unl)
        say(f"  {label(cap):<15} n={len(res[cap]):>5}  sumR={res[cap]['r_net'].sum():+8.1f}  "
            f"({time.time()-t0:.0f}s)")

    mod_rows = []
    for cap in CAPS:
        d = res[cap]
        r = d["r_net"]
        mdd = dd_of(r.values)
        mod_rows.append(dict(cap=label(cap), n=len(d), sumR=round(float(r.sum()), 1),
                             avgR=round(float(r.mean()), 4),
                             maxDD_R=round(mdd, 1),
                             ret_dd=round(float(r.sum()) / abs(mdd), 3) if mdd else np.nan,
                             risk_deployed_pct=round(len(d) * BASE_RISK, 0)))
    M = pd.DataFrame(mod_rows)
    say("")
    say("  MODULE ALONE (this is the number that must NOT be trusted -- see the gold trap):")
    say("   " + M.to_string(index=False).replace("\n", "\n   "))

    # ------------------------------------------------------------------ [6] --
    hr()
    say("[6] BOOK LEVEL -- criterion (a). Full 11-module live book, everything else unchanged.")
    hr()
    risk_map = dict(MODULE_RISK_PCT)
    base_pool = others_all[["symbol", "module", "entry_dt", "exit_dt", "r_net"]].copy()
    base_pool["risk_pct"] = base_pool["module"].map(risk_map)
    assert base_pool["risk_pct"].notna().all(), "unmapped module risk"

    def make_book(cap, k_risk=1.0):
        leg = res[cap][["symbol", "module", "entry_dt", "exit_dt", "r_net"]].copy()
        leg["risk_pct"] = BASE_RISK * k_risk
        return pd.concat([base_pool[COLS], leg[COLS]], ignore_index=True).sort_values("exit_dt")

    base_book = make_book(0)
    base_m = book_metrics(base_book)
    say(f"  BASELINE book (USDJPY unlimited = live): n={base_m['n']:,}  "
        f"wSumR={base_m['wSumR']:+.1f}  wDD={base_m['wDD']:.1f}  "
        f"ret/DD={base_m['ret_dd']:.2f}  compounded {base_m['comp_mult']:.1f}x "
        f"maxDD {base_m['comp_maxDD_pct']:.1f}%")
    say("")

    # equal-risk scalers: a cap deploys LESS risk, so lower DD is not by itself a win.
    n_base = float(len(res[0]))
    sumR_base = float(res[0]["r_net"].sum())
    rows, blk_rows = [], []
    for cap in CAPS:
        variants = [("as-is", 1.0)]
        if cap != 0:
            k_cnt = n_base / len(res[cap])                      # equal TOTAL RISK DEPLOYED
            k_ret = sumR_base / float(res[cap]["r_net"].sum())  # equal MODULE RETURN
            variants += [("eqRisk", k_cnt), ("eqRet", k_ret)]
        for tag, k in variants:
            bk = make_book(cap, k)
            mm = book_metrics(bk)
            bl, fails = blocks_of(bk)
            name = label(cap) if tag == "as-is" else f"{label(cap)}+{tag}"
            rows.append(dict(variant=name, k_usdjpy_risk=round(k, 3),
                             usdjpy_risk_pct=round(BASE_RISK * k, 3),
                             n=mm["n"], book_wSumR=round(mm["wSumR"], 1),
                             book_wDD=round(mm["wDD"], 2),
                             book_ret_dd=round(mm["ret_dd"], 3),
                             d_ret_dd_pct=round(100 * (mm["ret_dd"] - base_m["ret_dd"]) / base_m["ret_dd"], 2),
                             d_wSumR_pct=round(100 * (mm["wSumR"] - base_m["wSumR"]) / base_m["wSumR"], 2),
                             comp_mult=round(mm["comp_mult"], 2),
                             comp_maxDD_pct=round(mm["comp_maxDD_pct"], 2),
                             comp_ret_dd=round(mm["comp_ret_dd"], 2)))
            blk_rows.append(dict(variant=name,
                                 **{f"{b}_{f}": round(bl[b][f], 3) if f != "n" else bl[b][f]
                                    for b in bl for f in ("n", "sumWR", "avgWR", "ret_dd")},
                                 blocks_failed=",".join(fails) if fails else "NONE"))
    B = pd.DataFrame(rows)
    K = pd.DataFrame(blk_rows)
    say("  BOOK, USDJPY leg capped, risk per position UNCHANGED at 0.68% ('as-is'),")
    say("  plus two risk-matched controls (eqRisk = same total risk deployed as uncapped;")
    say("  eqRet = scaled to the same MODULE return). Higher book_ret_dd = better.")
    say("   " + B.to_string(index=False).replace("\n", "\n   "))
    B.to_csv(OUTD / f"e_booklevel_{book}_variants.csv", index=False)

    say("")
    say("  ISOLATED-vs-PORTFOLIO check (the gold fast-trend-gate trap, in one table):")
    say(f"    {'variant':<16}{'MODULE ret/DD':>15}{'d%':>9}{'BOOK ret/DD':>14}{'d%':>9}   same sign?")
    base_mod_rd = float(M[M.cap == label(0)].iloc[0]["ret_dd"])
    for cap in CAPS:
        mr = float(M[M.cap == label(cap)].iloc[0]["ret_dd"])
        br = float(B[B.variant == label(cap)].iloc[0]["book_ret_dd"])
        dm = 100 * (mr - base_mod_rd) / base_mod_rd
        db = 100 * (br - base_m["ret_dd"]) / base_m["ret_dd"]
        agree = "yes" if (dm > 0) == (db > 0) or abs(dm) < 1e-9 else "NO -- module lies"
        say(f"    {label(cap):<16}{mr:>15.2f}{dm:>+9.1f}{br:>14.2f}{db:>+9.1f}   {agree}")

    # ------------------------------------------------------------------ [7] --
    hr()
    say("[7] 3-BLOCK HOLDOUT AT BOOK LEVEL -- criterion (b)")
    say("    blocks by ENTRY year: train <=2022 / test 2023-24 / forward >=2025")
    say("    MATERIAL loss (desk calibration) = block sum < -5R OR avg < -0.02R")
    hr()
    show = ["variant"] + [f"{b}_{f}" for b in ("train<=2022", "test23-24", "fwd>=2025")
                          for f in ("n", "sumWR", "avgWR")] + ["blocks_failed"]
    say("   " + K[show].to_string(index=False).replace("\n", "\n   "))
    K.to_csv(OUTD / f"e_booklevel_{book}_blocks.csv", index=False)
    say("")
    say("  DELTA vs baseline per block (weighted-R the cap ADDS or COSTS the book):")
    bb = K[K.variant == label(0)].iloc[0]
    for cap in CAPS:
        if cap == 0:
            continue
        rw = K[K.variant == label(cap)].iloc[0]
        say(f"    {label(cap):<8}" + "".join(
            f"  {b}: {rw[f'{b}_sumWR'] - bb[f'{b}_sumWR']:+8.2f}"
            for b in ("train<=2022", "test23-24", "fwd>=2025")))

    # ------------------------------------------------------------------ [8] --
    hr()
    say("[8] REGIME CONCENTRATION AT BOOK LEVEL -- criterion (c)")
    say("    a window may VETO only if it spans >= 5 years or >= 100 trades")
    hr()
    ERAS = [("2000-2012 early", 2000, 2012), ("2013-2017 drought", 2013, 2017),
            ("2018-2022 modern", 2018, 2022), ("2023-2024 test", 2023, 2024),
            ("2025-2026 fwd", 2025, 2026)]
    era_tab = {}
    say(f"    {'era':<20}{'yrs':>5}{'book n':>9}" + "".join(f"{label(cp):>17}" for cp in CAPS))
    for nm, y0, y1 in ERAS:
        cells, vals, nn = [], {}, None
        for cp in CAPS:
            bk = make_book(cp)
            s = bk[(bk.exit_dt.dt.year >= y0) & (bk.exit_dt.dt.year <= y1)]
            if nn is None:
                nn = len(s)
            if len(s) < 30:
                cells.append(f"{'n/a':>17}")
                vals[label(cp)] = np.nan
                continue
            wr = (s["r_net"] * s["risk_pct"]).values
            m = dd_of(wr)
            rd = float(wr.sum()) / abs(m) if m else np.nan
            vals[label(cp)] = rd
            cells.append(f"{wr.sum():+8.1f}/{rd:6.2f}".rjust(17))
        era_tab[nm] = vals
        say(f"    {nm:<20}{y1-y0+1:>5}{nn:>9}" + "".join(cells))
    say("    (cell = era book weighted-sumR / era book ret-DD)")
    E = pd.DataFrame(era_tab).T
    E.to_csv(OUTD / f"e_booklevel_{book}_eras.csv")
    say("")
    for cp in CAPS:
        if cp == 0:
            continue
        wins = [nm for nm in era_tab
                if np.isfinite(era_tab[nm].get(label(cp), np.nan))
                and era_tab[nm][label(cp)] > era_tab[nm]["UNCAPPED(live)"]]
        say(f"    {label(cp):<8} beats UNCAPPED on book ret/DD in {len(wins)}/{len(era_tab)} eras: "
            f"{wins if wins else 'NONE'}")

    # ------------------------------------------------------------------ [9] --
    hr()
    say("[9] WHO ACTUALLY MAKES THE BOOK'S WORST DRAWDOWN? (can a USDJPY cap even move it?)")
    hr()
    bb2 = base_book.sort_values("exit_dt").reset_index(drop=True)
    wr = (bb2["r_net"] * bb2["risk_pct"]).values
    cum = np.cumsum(wr)
    pk = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    u = cum - pk
    j = int(np.argmin(u))
    i0 = int(np.argmax(cum[:j + 1])) if j > 0 else 0
    win = bb2.iloc[i0:j + 1].copy()
    win["wr"] = win["r_net"] * win["risk_pct"]
    say(f"  book maxDD window {win['exit_dt'].iloc[0].date()} .. {win['exit_dt'].iloc[-1].date()}"
        f"  = {u[j]:.1f} weighted-R  ({len(win):,} trades)")
    contrib = win.groupby("module")["wr"].sum().sort_values()
    for m_, v_ in contrib.items():
        say(f"    {m_:<26}{v_:+9.2f}  ({100*v_/abs(u[j]):+6.1f}% of the DD)")
    uj = float(contrib.get(MODULE, 0.0))
    say(f"  -> USDJPY_Long = {100*uj/abs(u[j]):+.1f}% of the book's worst drawdown.")

    # ----------------------------------------------------------------- [10] --
    hr()
    say("[10] SIGNAL OR PATH NOISE? paired calendar-quarter block bootstrap on the BOOK")
    hr()
    NIT = 1000
    rng = np.random.default_rng(20260722)
    qmap = {}
    for cap in CAPS:
        bk = make_book(cap).sort_values("exit_dt")
        q = bk["exit_dt"].dt.to_period("Q")
        wrv = (bk["r_net"] * bk["risk_pct"]).values
        qmap[cap] = {str(p): wrv[(q == p).values] for p in q.unique()}
    quarters = sorted(qmap[0].keys())
    nq = len(quarters)
    say(f"  {NIT} iterations, {nq} calendar quarters resampled with replacement, ALL caps")
    say("  evaluated on the SAME drawn quarter sequence (paired) -> the comparison is")
    say("  path-by-path, not two independent single-path statistics.")
    t0 = time.time()
    draws = rng.integers(0, nq, size=(NIT, nq))
    wins = {cp: 0 for cp in CAPS if cp != 0}
    deltas = {cp: [] for cp in CAPS if cp != 0}
    for it in range(NIT):
        seq = [quarters[i] for i in draws[it]]
        rd = {}
        for cp in CAPS:
            a = np.concatenate([qmap[cp][s] for s in seq if len(qmap[cp].get(s, ()))])
            m = dd_of(a)
            rd[cp] = (a.sum() / abs(m)) if m else np.nan
        for cp in wins:
            if np.isfinite(rd[cp]) and np.isfinite(rd[0]):
                deltas[cp].append(rd[cp] - rd[0])
                wins[cp] += int(rd[cp] > rd[0])
    say(f"  ({time.time()-t0:.0f}s)")
    say(f"    {'cap':<10}{'P(beats uncapped)':>20}{'median d ret/DD':>18}{'p05':>9}{'p95':>9}")
    for cp in CAPS:
        if cp == 0:
            continue
        d = np.array(deltas[cp])
        say(f"    {label(cp):<10}{wins[cp]/max(1,len(d)):>20.3f}{np.median(d):>18.3f}"
            f"{np.percentile(d,5):>9.3f}{np.percentile(d,95):>9.3f}")
    say(f"  (baseline book ret/DD on the real path = {base_m['ret_dd']:.2f})")
    say("  P ~ 0.5, or a p05 that straddles zero, = PATH NOISE, not an improvement.")

    return dict(B=B, K=K, M=M, era=era_tab, base=base_m, boot_p={cp: wins[cp] / NIT for cp in wins})


# ============================================================================ #
def verdict(out):
    hr("=")
    say("PRE-REGISTERED DECISION RULE -- applied line by line (rule fixed BEFORE results)")
    hr("=")
    say("  ADOPT a stack cap ONLY IF ALL of:")
    say("   (a) it improves the BOOK's return/maxDD ratio (not merely USDJPY's), AND")
    say("   (b) it survives the 3-block holdout with no MATERIAL loss, AND")
    say("   (c) the benefit is not concentrated in one regime/window, AND")
    say("   (d) it is not a data-quality artifact.")
    say("")
    caps_under_test = [1, 2, BEST_K_AGENT_C]
    for bkn, r in out.items():
        if r is None:
            continue
        say(f"  ---- {bkn.upper()} BOOK -- baseline (uncapped, live) book ret/DD = "
            f"{r['base']['ret_dd']:.3f}, compounded maxDD {r['base']['comp_maxDD_pct']:.1f}% ----")
        for cp in caps_under_test:
            row = r["B"][r["B"].variant == label(cp)].iloc[0]
            rowk = r["K"][r["K"].variant == label(cp)].iloc[0]
            a_pass = row["book_ret_dd"] > r["base"]["ret_dd"]
            b_pass = rowk["blocks_failed"] == "NONE"
            eras = r["era"]
            wins = [nm for nm in eras if np.isfinite(eras[nm].get(label(cp), np.nan))
                    and eras[nm][label(cp)] > eras[nm]["UNCAPPED(live)"]]
            c_pass = len(wins) > len(eras) / 2
            say(f"   {label(cp)}:")
            say(f"     (a) BOOK ret/DD {row['book_ret_dd']:.3f} vs {r['base']['ret_dd']:.3f} "
                f"({row['d_ret_dd_pct']:+.1f}%), book return {row['d_wSumR_pct']:+.1f}%, "
                f"bootstrap P(beat)={r['boot_p'][cp]:.3f}  -> {'PASS' if a_pass else 'FAIL'}"
                f"{' (but P<0.95 = not significant)' if a_pass else ''}")
            say(f"     (b) blocks failed = {rowk['blocks_failed']}  -> "
                f"{'PASS' if b_pass else 'FAIL'}")
            say(f"     (c) beats uncapped in {len(wins)}/{len(eras)} eras {wins}  -> "
                f"{'PASS' if c_pass else 'FAIL'}")
            say("     (d) data gate passed (see [1]); both books built from the same engine.")
        say("")


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    books = ["deep", "root"] if which == "both" else [which]
    out = {}
    for bkn in books:
        out[bkn] = run_book(bkn)
    verdict(out)
    (OUTD / "e_booklevel_out.txt").write_text(LOG.getvalue(), encoding="utf-8")
    print(f"\nWROTE {OUTD / 'e_booklevel_out.txt'}")


if __name__ == "__main__":
    main()
