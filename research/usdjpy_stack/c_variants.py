"""
JOB C -- USDJPY_Long STACKING VARIANTS (2026-07-22)
====================================================
QUESTION: USDJPY_Long runs allow_overlap=True, so it opens a NEW position on every
fresh signal bar while earlier ones are still open. The user saw 3 live positions on
consecutive H1 bars with entries inside 0.10% and effectively THE SAME STOP -- i.e.
one adverse move kills all three at once. Are stacked entries genuinely UNIQUE trades,
or one trade in N pieces -- and is the stacking worth it?

METHOD (desk pattern -- pbf is NEVER edited):
  1. DATA GATE: honour research/data_quality/DEEP_DATA_MANIFEST.md clean_from for
     USDJPY, and independently re-measure the H1 file year-by-year.
  2. CAPTURE-WRAP pbf.sim -> grab USDJPY_Long's exact (h, signal, side, stop_fn,
     target_r, max_hold, one_per_day, allow_overlap) as the live builder produces them.
  3. sim_cap() = a VERBATIM copy of pbf.sim with ONE added knob: max_open (stack cap).
     PARITY GATE: sim_cap(inf) must equal pbf.sim(allow_overlap=True) trade-for-trade,
     and sim_cap(1) must equal pbf.sim(allow_overlap=False) trade-for-trade. If either
     fails, everything below is UNTRUSTED and the script says so.
  4. STACK ANATOMY on the uncapped baseline: depth distribution, entry/stop dispersion
     inside a stack, exit-reason agreement, N_eff (variance-based independent-bet count),
     worst simultaneous stop-out.
  5. VARIANTS: cap in {1,2,3,4,6,inf}. n, sumR, avgR, PF, maxDD(R), ret/DD, 3-block
     holdout by ENTRY year (train <=2022 / test 2023-24 / forward >=2025) with the
     desk's MATERIAL-loss rule (block sumR < -5R OR avgR < -0.02R = FAIL).
  6. EQUAL-RISK CONTROL (the decider): a cap takes less total risk, so lower DD is
     NOT an improvement. Scale per-trade risk UP so each cap deploys the SAME risk as
     the uncapped baseline, then compare maxDD and ret/DD at MATCHED risk -- additively
     AND compounded (pbf.portfolio_equity).
  7. BOOK LEVEL (the standing isolated-vs-portfolio trap): splice each variant into the
     other 10 live mini-v5 modules and judge the BOOK's return/maxDD, not USDJPY's.

Usage:  PYTHONUTF8=1 python research/usdjpy_stack/c_variants.py [deep|root|both]
Writes: research/usdjpy_stack/c_variants_out.txt  (full console log)
        research/usdjpy_stack/c_variants_{book}_variants.csv
        research/usdjpy_stack/c_variants_{book}_stacks.csv
        research/usdjpy_stack/c_variants_{book}_book.csv
        research/usdjpy_stack/c_variants_{book}_yearly.csv
"""
import io
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf                      # noqa: E402
from src.strategy.module_meta import MODULE_RISK_PCT       # noqa: E402

OUTD = ROOT / "research" / "usdjpy_stack"
OUTD.mkdir(parents=True, exist_ok=True)
LOG = io.StringIO()

MODULE = "USDJPY_Long"
SYMBOL = "USDJPY.a"
BASE_RISK = MODULE_RISK_PCT.get(MODULE, 0.68)   # % of equity per POSITION
CAPS = [1, 2, 3, 4, 6, 0]                       # 0 = unlimited (live behaviour)
INIT_EQ = 12000.0
REF_TRADES_DEEP = ROOT / "research" / "stop_audit" / "ref_mini_v5_deep_trades.csv"
REF_TRADES_ROOT = ROOT / "research" / "stop_audit" / "ref_mini_v5_root_trades.csv"
_ORIG_DIRS = (pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR)


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n")


def hr(c="-", n=100):
    say(c * n)


# ============================================================================ #
# 3. sim_cap -- VERBATIM pbf.sim + max_open.                                   #
#    Only difference vs pbf.sim: the entry gate reads                          #
#       len(open_positions) >= max_open   instead of   (not allow_overlap and  #
#       open_positions).  max_open=0 -> unlimited.                             #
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
    rows = h.to_dict("records")          # speed only; values identical to .iloc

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

        # --- THE ONLY CHANGED LINE vs pbf.sim -------------------------------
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
    if df.empty:
        return df
    df = df[pd.notna(df["r_net"])].copy()
    df["entry_dt"] = pd.to_datetime(df["entry_dt"])
    df["exit_dt"] = pd.to_datetime(df["exit_dt"])
    return df.sort_values(["exit_dt", "entry_dt"]).reset_index(drop=True)


def dd_r(r_series):
    cum = np.cumsum(r_series.values)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))
    return float((cum - peak[1:]).min())


def compound_dd(trades_df, risk_pct_col_value, initial=INIT_EQ):
    """Compounded equity via pbf.portfolio_equity. Returns (final_eq, maxdd_pct, ret_x)."""
    t = trades_df.copy()
    t["risk_pct"] = risk_pct_col_value if np.isscalar(risk_pct_col_value) else risk_pct_col_value
    eq = pbf.portfolio_equity(t[["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]],
                              initial, risk_pct=1.0)
    if eq.empty:
        return initial, 0.0, 1.0
    e = eq["equity"].values
    peak = np.maximum.accumulate(np.concatenate([[initial], e]))[1:]
    dd = (e - peak) / peak
    return float(e[-1]), float(dd.min() * 100.0), float(e[-1] / initial)


def block_judge(df):
    """3-block holdout on ENTRY year. MATERIAL loss = sumR < -5R OR avgR < -0.02R."""
    y = df["entry_dt"].dt.year
    blocks = {"train<=2022": df[y <= 2022], "test23-24": df[(y >= 2023) & (y <= 2024)],
              "fwd>=2025": df[y >= 2025]}
    out, fails = {}, []
    for k, b in blocks.items():
        s = float(b["r_net"].sum()) if len(b) else 0.0
        a = float(b["r_net"].mean()) if len(b) else 0.0
        bad = (s < -5.0) or (a < -0.02)
        out[k] = dict(n=len(b), sumR=s, avgR=a, fail=bad)
        if bad:
            fails.append(k)
    return out, fails


def label(cap):
    return "UNCAPPED(live)" if cap == 0 else f"cap{cap}"


# ============================================================================ #
# MAIN per book                                                                #
# ============================================================================ #
def run_book(book):
    hr("=")
    say(f"BOOK = {book.upper()}")
    hr("=")

    if book == "deep":
        pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
    else:
        pbf.CANDLE_2018, pbf.SHORT_HUNT, pbf.BTC_DIR = _ORIG_DIRS

    # ---------------- 1. DATA GATE ------------------------------------------
    hr()
    say("[1] DATA-QUALITY GATE (manifest clean_from + independent re-measure)")
    hr()
    man = ROOT / "research" / "data_quality" / "DEEP_DATA_MANIFEST.md"
    for line in man.read_text(encoding="utf-8").splitlines():
        if "USDJPY" in line:
            say("  MANIFEST:", line.strip())
    prov = ROOT / "research" / "dukascopy" / "data" / "USDJPY.a.PROVENANCE.txt"
    if prov.exists():
        for line in prov.read_text(encoding="utf-8").splitlines():
            if line.strip():
                say("  PROVENANCE:", line.strip())

    raw = pbf.load_h1(SYMBOL)
    raw["dt"] = pd.to_datetime(raw["dt"])
    raw["y"] = raw["dt"].dt.year
    zr = (raw["high"] == raw["low"])
    raw["_zr"] = zr
    raw["_d"] = raw["dt"].dt.date
    g = pd.DataFrame({
        "bars": raw.groupby("y").size(),
        "med_bars_day": raw.groupby(["y", "_d"]).size().groupby(level=0).median(),
        "zero_rng_pct": (100.0 * raw.groupby("y")["_zr"].mean()).round(2),
    })
    say(f"  H1 file in use: {len(raw)} bars  {raw['dt'].min()} .. {raw['dt'].max()}")
    say("  year-by-year (bars / median bars-per-day / zero-range %):")
    say("   " + g.to_string().replace("\n", "\n   "))
    dirty = g[(g["med_bars_day"] < 20) | (g["zero_rng_pct"] > 5.0)]
    if len(dirty):
        say("  !! DIRTY YEARS DETECTED (med bars/day < 20 or zero-range > 5%):",
            list(dirty.index))
    else:
        say("  -> No backfill/synthetic signature in ANY year. Full span is usable.")
    say(f"  (total zero-range bars: {zr.sum()} = {100*zr.mean():.3f}%)")

    # ---------------- 2. CAPTURE-WRAP ---------------------------------------
    hr()
    say("[2] CAPTURE-WRAP pbf.sim -> USDJPY_Long builder args (pbf UNTOUCHED)")
    hr()
    CAPT = {}
    _real_sim = pbf.sim

    def _capture(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                 one_per_day=False, allow_overlap=False):
        tr = _real_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                       one_per_day=one_per_day, allow_overlap=allow_overlap)
        CAPT[module] = dict(h=h, signal=signal, side=side, stop_fn=stop_fn,
                            target_r=target_r, max_hold=max_hold, symbol=symbol,
                            one_per_day=one_per_day, allow_overlap=allow_overlap,
                            trades=tr)
        return tr

    pbf.sim = _capture
    t0 = time.time()
    pbf.usdjpy_long()                      # live builder call, unmodified
    pbf.sim = _real_sim
    c = CAPT[MODULE]
    say(f"  captured: side={c['side']} target_r={c['target_r']} max_hold={c['max_hold']} "
        f"one_per_day={c['one_per_day']} allow_overlap={c['allow_overlap']} "
        f"signals={int(c['signal'].sum())} bars={len(c['h'])}  ({time.time()-t0:.0f}s)")
    say(f"  per-position risk (module_meta) = {BASE_RISK}% of equity")

    # ---------------- 3. PARITY GATE ----------------------------------------
    hr()
    say("[3] PARITY GATE: sim_cap must reproduce pbf.sim exactly")
    hr()

    def _run(max_open):
        return sim_cap(c["h"], c["signal"], c["side"], c["stop_fn"], c["target_r"],
                       c["max_hold"], c["symbol"], MODULE,
                       one_per_day=c["one_per_day"], max_open=max_open)

    ref_unl = c["trades"]                                     # pbf allow_overlap=True
    ref_no = _real_sim(c["h"], c["signal"], c["side"], c["stop_fn"], c["target_r"],
                       c["max_hold"], c["symbol"], MODULE,
                       one_per_day=c["one_per_day"], allow_overlap=False)
    mine_unl, mine_1 = _run(0), _run(1)

    def same(a, b):
        if len(a) != len(b):
            return False, f"n {len(a)} vs {len(b)}"
        ka = sorted((t["entry_i"], round(t["entry_px"], 8), round(t["r"], 10), t["reason"]) for t in a)
        kb = sorted((t["entry_i"], round(t["entry_px"], 8), round(t["r"], 10), t["reason"]) for t in b)
        return ka == kb, "exact" if ka == kb else "trade rows differ"

    ok1, m1 = same(mine_unl, ref_unl)
    ok2, m2 = same(mine_1, ref_no)
    say(f"  sim_cap(unlimited) vs pbf.sim(allow_overlap=True) : {'PASS' if ok1 else 'FAIL'} ({m1}) "
        f"n={len(ref_unl)}")
    say(f"  sim_cap(max_open=1) vs pbf.sim(allow_overlap=False): {'PASS' if ok2 else 'FAIL'} ({m2}) "
        f"n={len(ref_no)}")
    TRUSTED = ok1 and ok2
    if not TRUSTED:
        say("  !! PARITY FAILED -- ALL RESULTS BELOW ARE UNTRUSTED.")
        return None

    # ---------------- 4. STACK ANATOMY --------------------------------------
    hr()
    say("[4] STACK ANATOMY on the uncapped (live) baseline -- 'unique trades or one trade in N pieces?'")
    hr()
    base = costed(ref_unl)
    b = base.sort_values("entry_dt").reset_index(drop=True)

    # concurrency depth at each entry + cluster id (cluster = an unbroken run of overlap)
    evts = []
    for i, r in b.iterrows():
        evts.append((r["entry_dt"], 0, i))
        evts.append((r["exit_dt"], 1, i))
    evts.sort(key=lambda x: (x[0], x[1]))
    depth, cid, live = {}, {}, set()
    cur, ncl = 0, 0
    for dt, kind, i in evts:
        if kind == 0:
            if not live:
                ncl += 1
            live.add(i)
            depth[i] = len(live)          # depth INCLUDING this new position
            cid[i] = ncl
        else:
            live.discard(i)
    b["depth"] = b.index.map(depth)
    b["cluster"] = b.index.map(cid)

    dd = b["depth"].value_counts().sort_index()
    say("  Depth-at-entry distribution (how many of THIS module's positions were open incl. the new one):")
    for k, v in dd.items():
        say(f"    depth {k:>2}: {v:>5} entries  ({100*v/len(b):5.1f}%)")
    say(f"  MAX simultaneous positions ever = {int(b['depth'].max())} "
        f"-> {int(b['depth'].max())*BASE_RISK:.2f}% of equity on ONE instrument at once")
    say(f"  {100*(b['depth']>1).mean():.1f}% of all entries are STACKED (depth>1); "
        f"{100*(b['depth']==1).mean():.1f}% are standalone")

    # cluster-level dispersion + agreement
    rows = []
    for k, gg in b.groupby("cluster"):
        n = len(gg)
        ep = gg["entry_px"].values
        sl = gg["sl"].values
        sd = gg["stop_dist"].values
        rows.append(dict(
            cluster=k, n=n, start=gg["entry_dt"].min(), end=gg["exit_dt"].max(),
            entry_spread_pct=100.0 * (ep.max() - ep.min()) / ep.mean(),
            entry_spread_in_R=(ep.max() - ep.min()) / np.median(sd),
            stop_spread_pct=100.0 * (sl.max() - sl.min()) / sl.mean(),
            stop_spread_in_R=(sl.max() - sl.min()) / np.median(sd),
            same_reason=int(gg["reason"].nunique() == 1),
            same_sign=int((gg["r_net"] > 0).nunique() == 1),
            n_sl=int((gg["reason"] == "SL").sum()),
            sumR=float(gg["r_net"].sum()), avgR=float(gg["r_net"].mean()),
        ))
    cl = pd.DataFrame(rows)
    multi = cl[cl.n > 1]
    say(f"  clusters: {len(cl)} total, {len(multi)} multi-leg ({100*len(multi)/len(cl):.1f}%)")
    say("  MULTI-LEG CLUSTER DISPERSION (how far apart the legs really are):")
    for q in (50, 75, 90, 100):
        say(f"    p{q:<3} entry spread = {np.percentile(multi['entry_spread_pct'], q):6.3f}% "
            f"({np.percentile(multi['entry_spread_in_R'], q):5.2f} R) | "
            f"stop spread = {np.percentile(multi['stop_spread_pct'], q):6.3f}% "
            f"({np.percentile(multi['stop_spread_in_R'], q):5.2f} R)")
    say(f"    -> median multi-leg cluster: legs entered within "
        f"{multi['entry_spread_in_R'].median():.2f} R of each other, stops within "
        f"{multi['stop_spread_in_R'].median():.2f} R")
    say(f"  agreement inside a multi-leg cluster: same EXIT REASON {100*multi['same_reason'].mean():.1f}% "
        f"| same P&L SIGN {100*multi['same_sign'].mean():.1f}%")

    # N_eff: variance-based count of independent bets
    v1 = float(b["r_net"].var(ddof=1))
    say("  EFFECTIVE INDEPENDENT BETS per cluster size.")
    say("    N_eff = var(cluster sum) / var(ONE leg).  N_eff = N -> N independent bets;")
    say("    N_eff = N^2 -> the N legs are ONE trade cut into N pieces.")
    say("    Two denominators are shown because big stacks form in higher-vol regimes, so the")
    say("    all-trade variance would OVERSTATE correlation:")
    say("      _all  = variance of every trade in the module (naive)")
    say("      _same = variance of legs that sit in clusters OF THAT SAME SIZE (honest, like-for-like)")
    say("    rho = implied average pairwise correlation between legs, from N_eff = N + N(N-1)*rho.")
    say(f"    {'N':>3} {'clusters':>9} {'var(sum)':>10} {'N_eff_all':>10} {'N_eff_same':>11} "
        f"{'rho_same':>9} {'N':>4} {'N^2':>6}  verdict")
    for n in sorted(multi["n"].unique()):
        sub = cl[cl.n == n]
        if len(sub) < 8:
            continue
        legs = b[b["cluster"].isin(set(sub["cluster"]))]["r_net"]
        v_same = float(legs.var(ddof=1))
        vs = float(sub["sumR"].var(ddof=1))
        ne_all, ne_same = vs / v1, (vs / v_same if v_same > 0 else np.nan)
        rho = (ne_same - n) / (n * (n - 1)) if n > 1 and np.isfinite(ne_same) else np.nan
        vd = ("pieces-of-one" if ne_same > 0.65 * n * n else
              ("mostly-shared" if ne_same > 1.6 * n else "independent-ish"))
        say(f"    {n:>3} {len(sub):>9} {vs:>10.2f} {ne_all:>10.2f} {ne_same:>11.2f} "
            f"{rho:>9.2f} {n:>4} {n*n:>6}  {vd}")

    # worst simultaneous stop-out
    sl_only = b[b["reason"] == "SL"]
    sim_kill = sl_only.groupby("exit_dt").agg(legs=("r_net", "size"), R=("r_net", "sum"))
    worst = sim_kill.sort_values("R").head(5)
    say("  WORST SIMULTANEOUS STOP-OUTS (legs killed on the SAME H1 bar):")
    for dt, r in worst.iterrows():
        say(f"    {dt}  {int(r['legs'])} legs  {r['R']:+.2f}R  "
            f"= {r['R']*BASE_RISK:+.2f}% of equity in one bar")
    say(f"  max legs stopped on one bar = {int(sim_kill['legs'].max())}")
    # same for any exit
    all_kill = b.groupby("exit_dt")["r_net"].agg(["size", "sum"])
    say(f"  worst single-bar total (any reason) = {all_kill['sum'].min():+.2f}R "
        f"({int(all_kill.loc[all_kill['sum'].idxmin(),'size'])} legs) "
        f"= {all_kill['sum'].min()*BASE_RISK:+.2f}% of equity")

    cl.to_csv(OUTD / f"c_variants_{book}_stacks.csv", index=False)

    # ---------------- 5+6. VARIANTS + EQUAL-RISK CONTROL --------------------
    hr()
    say("[5] MODULE-LEVEL VARIANTS (net of pbf costs: spread+commission+swap)")
    hr()
    res = {}
    for cap in CAPS:
        t0 = time.time()
        df = costed(_run(cap) if cap != 0 else ref_unl)
        res[cap] = df
        say(f"  built {label(cap):<15} n={len(df):>5}  ({time.time()-t0:.0f}s)")

    base_df = res[0]
    base_exposure = float((base_df["hold_h"].fillna(0) + 1).sum())     # position-hours
    base_count = float(len(base_df))
    base_sumR = float(base_df["r_net"].sum())

    var_rows = []
    for cap in CAPS:
        df = res[cap]
        r = df["r_net"]
        w, l = r[r > 0], r[r < 0]
        mdd = dd_r(r)
        exposure = float((df["hold_h"].fillna(0) + 1).sum())
        k_expo = base_exposure / exposure if exposure else np.nan     # equal-EXPOSURE scaler
        k_cnt = base_count / len(df) if len(df) else np.nan           # equal-RISK-DEPLOYED scaler
        k_ret = base_sumR / float(r.sum()) if r.sum() else np.nan     # equal-RETURN scaler
        blocks, fails = block_judge(df)
        var_rows.append(dict(
            cap=label(cap), n=len(df), sumR=round(float(r.sum()), 1),
            avgR=round(float(r.mean()), 4),
            pf=round(float(w.sum() / abs(l.sum())), 3) if len(l) else np.inf,
            win_pct=round(100 * float((r > 0).mean()), 1),
            maxDD_R=round(mdd, 1), ret_dd=round(float(r.sum()) / abs(mdd), 3) if mdd else np.nan,
            pos_hours=int(exposure),
            k_equal_exposure=round(k_expo, 3), k_equal_count=round(k_cnt, 3),
            k_equal_return=round(k_ret, 3),
            train_n=blocks["train<=2022"]["n"], train_sumR=round(blocks["train<=2022"]["sumR"], 1),
            train_avgR=round(blocks["train<=2022"]["avgR"], 4),
            test_n=blocks["test23-24"]["n"], test_sumR=round(blocks["test23-24"]["sumR"], 1),
            test_avgR=round(blocks["test23-24"]["avgR"], 4),
            fwd_n=blocks["fwd>=2025"]["n"], fwd_sumR=round(blocks["fwd>=2025"]["sumR"], 1),
            fwd_avgR=round(blocks["fwd>=2025"]["avgR"], 4),
            blocks_failed=",".join(fails) if fails else "NONE",
        ))
    V = pd.DataFrame(var_rows)
    say("")
    say(V[["cap", "n", "sumR", "avgR", "pf", "win_pct", "maxDD_R", "ret_dd", "pos_hours"]]
        .to_string(index=False))
    say("")
    say("  3-BLOCK HOLDOUT by ENTRY year (MATERIAL loss = sumR < -5R OR avgR < -0.02R):")
    say(V[["cap", "train_n", "train_sumR", "train_avgR", "test_n", "test_sumR", "test_avgR",
           "fwd_n", "fwd_sumR", "fwd_avgR", "blocks_failed"]].to_string(index=False))

    hr()
    say("[6] EQUAL-RISK CONTROL -- the decider")
    hr()
    say("  NOTE (stated up front, it is not a loophole): in ADDITIVE weighted-R space a risk")
    say("  scaler k multiplies BOTH sumWR and maxDD_WR, so ret/DD is INVARIANT to k. That means")
    say("  the ret/DD column above IS already the risk-matched comparison. Below we make it")
    say("  concrete two ways: (i) scale each cap to the baseline's RETURN and read off the DD it")
    say("  needs; (ii) scale each cap to the baseline's total risk taken and COMPOUND it, where")
    say("  the scaling is genuinely non-linear.")
    say("")
    eqr_rows = []
    for cap in CAPS:
        df = res[cap]
        row = V[V.cap == label(cap)].iloc[0]
        k_ret, k_expo, k_cnt = row["k_equal_return"], row["k_equal_exposure"], row["k_equal_count"]
        # (i) additive, matched RETURN
        dd_at_equal_ret = row["maxDD_R"] * k_ret * BASE_RISK          # in % of equity units
        # (ii) compounded at three matched-risk conventions
        comp = {}
        for name, k in (("as_is", 1.0), ("eq_exposure", k_expo), ("eq_count", k_cnt),
                        ("eq_return", k_ret)):
            if not np.isfinite(k) or k <= 0:
                comp[name] = (np.nan, np.nan)
                continue
            fe, mdd_pct, _ = compound_dd(df, BASE_RISK * k)
            comp[name] = (fe, mdd_pct)
        eqr_rows.append(dict(
            cap=label(cap),
            risk_per_pos_as_is=BASE_RISK,
            wSumR_as_is=round(row["sumR"] * BASE_RISK, 1),
            wDD_as_is=round(row["maxDD_R"] * BASE_RISK, 2),
            k_eq_return=k_ret, wDD_at_equal_return=round(dd_at_equal_ret, 2),
            k_eq_exposure=k_expo,
            comp_eq_expo_final=round(comp["eq_exposure"][0], 0),
            comp_eq_expo_maxDDpct=round(comp["eq_exposure"][1], 2),
            k_eq_count=k_cnt,
            comp_eq_count_final=round(comp["eq_count"][0], 0),
            comp_eq_count_maxDDpct=round(comp["eq_count"][1], 2),
            comp_as_is_final=round(comp["as_is"][0], 0),
            comp_as_is_maxDDpct=round(comp["as_is"][1], 2),
        ))
    E = pd.DataFrame(eqr_rows)
    say("  (i) ADDITIVE, every variant scaled to the UNCAPPED baseline's RETURN:")
    say("      lower wDD_at_equal_return = better. Baseline row is the reference.")
    say(E[["cap", "wSumR_as_is", "wDD_as_is", "k_eq_return", "wDD_at_equal_return"]].to_string(index=False))
    say("")
    say("  (ii) COMPOUNDED (USDJPY_Long ALONE, $12k, fixed-fractional, lot frozen at entry):")
    say("       eq_exposure = risk scaled so the cap holds the SAME position-hours as uncapped")
    say("       eq_count    = risk scaled so the cap deploys the SAME total risk-per-trade sum")
    say(E[["cap", "comp_as_is_final", "comp_as_is_maxDDpct",
           "k_eq_exposure", "comp_eq_expo_final", "comp_eq_expo_maxDDpct",
           "k_eq_count", "comp_eq_count_final", "comp_eq_count_maxDDpct"]].to_string(index=False))

    V = V.merge(E, on="cap")
    V.to_csv(OUTD / f"c_variants_{book}_variants.csv", index=False)

    # ---------------- 7. BOOK LEVEL ------------------------------------------
    hr()
    say("[7] BOOK LEVEL -- the isolated-vs-portfolio trap (criterion (a))")
    hr()
    REF_TRADES = REF_TRADES_DEEP if book == "deep" else REF_TRADES_ROOT
    if not REF_TRADES.exists():
        say("  ref_mini_v5_deep_trades.csv missing -- book test SKIPPED.")
        book_df = pd.DataFrame()
    else:
        ref = pd.read_csv(REF_TRADES)
        ref["entry_dt"] = pd.to_datetime(ref["entry_dt"])
        ref["exit_dt"] = pd.to_datetime(ref["exit_dt"])
        others = ref[ref.module != MODULE].copy()
        say(f"  other 10 live mini-v5 modules: n={len(others)}, sumR={others.r_net.sum():.1f}, "
            f"span {others.entry_dt.min().date()}..{others.entry_dt.max().date()}")
        say(f"  frozen ref USDJPY_Long row-set: n={(ref.module==MODULE).sum()}, "
            f"sumR={ref[ref.module==MODULE].r_net.sum():.1f} "
            f"(built on the OLD truncated USDJPY file -- see data gate)")
        book_rows = []
        for tag, cap, k in ([("REF-as-frozen", None, 1.0)] +
                            [(label(cp), cp, 1.0) for cp in CAPS] +
                            [(label(cp) + "+eqExpo", cp, None) for cp in CAPS] +
                            [(label(cp) + "+eqCount", cp, None) for cp in CAPS]):
            if cap is None:
                leg = ref[ref.module == MODULE].copy()
            else:
                d = res[cap]
                leg = d[["symbol", "module", "entry_dt", "exit_dt", "r_net"]].copy()
                r = V[V.cap == label(cap)].iloc[0]
                k_use = (1.0 if tag.endswith(label(cap)) else
                         (r["k_eq_exposure"] if tag.endswith("eqExpo") else r["k_eq_count"]))
                leg["risk_pct"] = BASE_RISK * k_use
                k = k_use
            if "risk_pct" not in leg:
                leg["risk_pct"] = BASE_RISK
            bk = pd.concat([others[["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]],
                            leg[["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]]],
                           ignore_index=True).sort_values("exit_dt")
            wr = bk["r_net"] * bk["risk_pct"]
            cum = np.cumsum(wr.values)
            peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))
            mdd = float((cum - peak[1:]).min())
            eq = pbf.portfolio_equity(bk, INIT_EQ, risk_pct=1.0)
            e = eq["equity"].values
            pk = np.maximum.accumulate(np.concatenate([[INIT_EQ], e]))[1:]
            ddp = float(((e - pk) / pk).min() * 100)
            book_rows.append(dict(
                variant=tag, k_risk=round(k, 3), n=len(bk),
                book_wSumR=round(float(wr.sum()), 1), book_wDD=round(mdd, 2),
                book_ret_dd=round(float(wr.sum()) / abs(mdd), 3) if mdd else np.nan,
                comp_final=round(float(e[-1]), 0), comp_mult=round(float(e[-1] / INIT_EQ), 2),
                comp_maxDDpct=round(ddp, 2),
                comp_ret_dd=round((float(e[-1] / INIT_EQ) - 1) / abs(ddp / 100), 2) if ddp else np.nan,
            ))
        book_df = pd.DataFrame(book_rows)
        say("")
        say("  ADDITIVE weighted-R book (risk% x R, no compounding) + COMPOUNDED book ($12k):")
        say(book_df.to_string(index=False))
        book_df.to_csv(OUTD / f"c_variants_{book}_book.csv", index=False)

    # ---------------- yearly regime concentration ---------------------------
    hr()
    say("[8] REGIME CONCENTRATION (criterion (c)) -- per-year USDJPY_Long sumR by cap")
    hr()
    yr = pd.DataFrame({label(cp): res[cp].groupby(res[cp]["entry_dt"].dt.year)["r_net"].sum()
                       for cp in CAPS}).fillna(0.0).round(1)
    yr["cap1_minus_base"] = (yr[label(1)] - yr[label(0)]).round(1)
    say(yr.to_string())
    yr.to_csv(OUTD / f"c_variants_{book}_yearly.csv")

    # ---------------- 9. ERA STABILITY of any cap benefit --------------------
    hr()
    say("[9] IS THE CAP BENEFIT STABLE, OR ONE WINDOW? (criterion (c))")
    hr()
    ERAS = [("2000-2012 early", 2000, 2012), ("2013-2017 drought", 2013, 2017),
            ("2018-2026 modern", 2018, 2026)]
    say("  Module ret/DD computed WITHIN each era (scale-free, so already risk-matched).")
    say(f"  {'era':<20}" + "".join(f"{label(cp):>16}" for cp in CAPS))
    era_tab = {}
    for nm, y0, y1 in ERAS:
        cells, vals = [], {}
        for cp in CAPS:
            d = res[cp]
            s = d[(d["entry_dt"].dt.year >= y0) & (d["entry_dt"].dt.year <= y1)]["r_net"]
            if len(s) < 20:
                cells.append(f"{'n/a':>16}")
                vals[label(cp)] = np.nan
                continue
            m = dd_r(s)
            rd = float(s.sum()) / abs(m) if m else np.nan
            vals[label(cp)] = rd
            cells.append(f"{s.sum():+7.1f}R/{rd:5.2f}".rjust(16))
        era_tab[nm] = vals
        say(f"  {nm:<20}" + "".join(cells))
    say("  (cell = era sumR / era ret-DD)")
    say("")
    best = {nm: max(v, key=lambda k: (v[k] if np.isfinite(v[k]) else -9e9)) for nm, v in era_tab.items()}
    say("  best cap by ret/DD in each era: " + " | ".join(f"{nm}: {b}" for nm, b in best.items()))
    won = [nm for nm, v in era_tab.items()
           if np.isfinite(v.get("cap2", np.nan)) and v["cap2"] > v["UNCAPPED(live)"]]
    say(f"  cap2 beats UNCAPPED on ret/DD in {len(won)}/3 eras: {won}")
    won3 = [nm for nm, v in era_tab.items()
            if np.isfinite(v.get("cap3", np.nan)) and v["cap3"] > v["UNCAPPED(live)"]]
    say(f"  cap3 beats UNCAPPED on ret/DD in {len(won3)}/3 eras: {won3}")
    won1 = [nm for nm, v in era_tab.items()
            if np.isfinite(v.get("cap1", np.nan)) and v["cap1"] > v["UNCAPPED(live)"]]
    say(f"  cap1 beats UNCAPPED on ret/DD in {len(won1)}/3 eras: {won1}")

    # where does the module maxDD actually happen?
    say("")
    say("  Module maxDD window per cap (when the worst R drawdown was made):")
    for cp in CAPS:
        d = res[cp].sort_values("exit_dt")
        cum = np.cumsum(d["r_net"].values)
        pk = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
        u = cum - pk
        j = int(np.argmin(u))
        i0 = int(np.argmax(cum[:j + 1])) if j > 0 else 0
        say(f"    {label(cp):<15} {u[j]:+7.1f}R  from {d['exit_dt'].iloc[i0].date()} "
            f"to {d['exit_dt'].iloc[j].date()}")
    pd.DataFrame(era_tab).to_csv(OUTD / f"c_variants_{book}_eras.csv")

    # ---------------- 10. Is the BOOK difference signal or noise? ------------
    hr()
    say("[10] BOOK-LEVEL SIGNAL-OR-NOISE: rolling windows + drawdown attribution")
    hr()
    if REF_TRADES.exists():
        ref = pd.read_csv(REF_TRADES)
        ref["entry_dt"] = pd.to_datetime(ref["entry_dt"])
        ref["exit_dt"] = pd.to_datetime(ref["exit_dt"])
        others = ref[ref.module != MODULE].copy()

        def book_of(cap, k):
            leg = res[cap][["symbol", "module", "entry_dt", "exit_dt", "r_net"]].copy()
            leg["risk_pct"] = BASE_RISK * k
            o = others[["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]]
            bk = pd.concat([o, leg], ignore_index=True).sort_values("exit_dt")
            bk["wr"] = bk["r_net"] * bk["risk_pct"]
            return bk

        def retdd(bk):
            cum = np.cumsum(bk["wr"].values)
            pk = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
            m = float((cum - pk).min())
            return (float(bk["wr"].sum()) / abs(m)) if m else np.nan, m

        bk_base = book_of(0, 1.0)
        # DD attribution: who actually makes the book's worst drawdown?
        cum = np.cumsum(bk_base["wr"].values)
        pk = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
        u = cum - pk
        j = int(np.argmin(u))
        i0 = int(np.argmax(cum[:j + 1])) if j > 0 else 0
        win = bk_base.iloc[i0:j + 1]
        say(f"  BOOK maxDD window: {win['exit_dt'].iloc[0].date()} .. {win['exit_dt'].iloc[-1].date()} "
            f"({u[j]:.1f} weighted-R)")
        contrib = win.groupby("module")["wr"].sum().sort_values()
        say("  who made that drawdown (weighted-R inside the window):")
        for m_, v_ in contrib.items():
            say(f"    {m_:<24}{v_:+9.1f}  ({100*v_/abs(u[j]):+6.1f}% of the DD)")
        uj = float(contrib.get(MODULE, 0.0))
        say(f"  -> USDJPY_Long is {100*uj/abs(u[j]):+.1f}% of the book's worst drawdown. "
            f"Capping it cannot move what it does not cause.")

        # rolling 10-year windows: does a cap beat uncapped consistently?
        say("")
        yrs = sorted(bk_base["exit_dt"].dt.year.unique())
        for WL in (10, 5):
            if max(yrs) - min(yrs) + 1 < WL + 1:
                continue
            say(f"  Rolling {WL}-year BOOK windows, cap-at-matched-risk vs UNCAPPED (ret/DD):")
            for cap in CAPS:
                if cap == 0:
                    continue
                kk = float(V[V.cap == label(cap)].iloc[0]["k_eq_exposure"])
                bkc = book_of(cap, kk)
                w, tot, deltas = 0, 0, []
                for y0 in yrs:
                    y1 = y0 + WL - 1
                    if y1 > max(yrs):
                        break
                    a = bk_base[(bk_base.exit_dt.dt.year >= y0) & (bk_base.exit_dt.dt.year <= y1)]
                    c2 = bkc[(bkc.exit_dt.dt.year >= y0) & (bkc.exit_dt.dt.year <= y1)]
                    if len(a) < 300 or len(c2) < 300:
                        continue
                    ra, _ = retdd(a)
                    rc, _ = retdd(c2)
                    if not (np.isfinite(ra) and np.isfinite(rc)):
                        continue
                    tot += 1
                    deltas.append(rc - ra)
                    w += int(rc > ra)
                say(f"    {label(cap):<8} k={kk:5.3f}  beats uncapped in {w}/{tot} windows  "
                    f"(mean delta ret/DD {np.mean(deltas) if deltas else float('nan'):+.2f}"
                    f" on a base of ~{retdd(bk_base)[0]:.1f})")
            say(f"    NOTE: {WL}-yr windows overlap heavily -> ~{max(1, (max(yrs)-min(yrs)+1)//WL)} "
                f"independent samples, not {len(yrs)-WL+1}.")
        say("  A real improvement wins most windows AND by a material margin. "
            "~half, or deltas ~0, = path noise.")

    return dict(V=V, book=book_df, cl=cl, base=base)


def verdict(out):
    """Mechanically apply the PRE-REGISTERED decision rule (fixed before results)."""
    hr("=")
    say("PRE-REGISTERED DECISION RULE -- applied mechanically")
    hr("=")
    say("  ADOPT a stack cap ONLY IF ALL of:")
    say("   (a) it improves the BOOK's return/maxDD ratio,")
    say("   (b) it survives the 3-block holdout with no MATERIAL loss,")
    say("   (c) the benefit is not concentrated in one regime/window,")
    say("   (d) it is not a data-quality artifact.")
    say("")
    for bkn, r in out.items():
        if r is None:
            continue
        bd = r["book"]
        if bd.empty:
            continue
        base = float(bd[bd.variant == "UNCAPPED(live)"].iloc[0]["book_ret_dd"])
        say(f"  [{bkn}] BOOK ret/DD at MATCHED risk (equal position-hours) vs uncapped {base:.2f}:")
        for cp in CAPS:
            if cp == 0:
                continue
            row = bd[bd.variant == label(cp) + "+eqExpo"]
            if row.empty:
                continue
            v = float(row.iloc[0]["book_ret_dd"])
            say(f"     {label(cp):<8} {v:6.2f}  ({100*(v-base)/base:+5.1f}%)  "
                f"{'PASS(a)' if v > base else 'FAIL(a)'}")
    say("")
    say("  (b) 3-block holdout: see section [5] per book -- 'blocks_failed' column.")
    say("  (c) see [8]/[9] per-year + per-era stability, and [10] rolling windows.")
    say("  (d) see [1] data gate + the DEEP-vs-ROOT agreement of every table above.")


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "deep"
    books = ["deep", "root"] if which == "both" else [which]
    out = {}
    for bkn in books:
        out[bkn] = run_book(bkn)
    verdict(out)
    (OUTD / "c_variants_out.txt").write_text(LOG.getvalue(), encoding="utf-8")
    print(f"\nWROTE {OUTD / 'c_variants_out.txt'}")


if __name__ == "__main__":
    main()
