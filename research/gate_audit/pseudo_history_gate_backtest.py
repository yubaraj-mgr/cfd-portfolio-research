"""
PSEUDO-HISTORY GATE BACKTEST (gate-audit key: "pseudo-history")

Backtests the GAUNTLET ITSELF: regenerate full per-trade histories for the 448
drought-hunt configs (honest engine, spread+swap separated), apply each gate AS OF
an earlier cutoff (end-2017, end-2020) using ONLY pre-cutoff trades, classify every
config PASS / marginal-fail (exactly one gate) / multi-fail, then measure POST-cutoff
out-of-sample performance of each group. The gate is the model; OOS is the target.

Gates operationalized (as-of-cutoff versions of the desk's stack):
  cost1x : pre-cutoff avg r_net (measured spread+comm+swap, 1x) > 0
  cost2x : pre-cutoff avg r at 2x spread (swap 1x) > 0            [the 2x stress gate]
  blocks : pre-cutoff span split into 3 equal calendar blocks; avgR>0 AND n>=8 in ALL
  regime : net sumR > 0 in EVERY regime window pre-cutoff with n>=15
           (windows: 2003-2012 pre-drought, 2013-2017 drought, 2018-2020 for C2)
  dsr    : DSR > 0 across the grid, computed from pre-cutoff moments only (desk's G6)
  dsr95  : DSR >= 0.95 (the desk's OTHER documented threshold) - reported separately
  trade  : n >= 40 pre-cutoff (desk G4, drought-count part folded into regime/blocks)
  corr   : |monthly corr to deep book| < 0.30, pre-cutoff months only (desk G5)

Research only. Writes research/gate_audit/pseudo_history_*.csv. No live change.
ASCII-only prints.
"""
import pathlib, sys, time
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "dukascopy"))
import portfolio_backtest_full as pbf
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments
import drought_hunt_helpers as hh

OUT = ROOT / "research" / "gate_audit"
CACHE = OUT / "pseudo_history_trades.parquet"

ASSETS = ["US500.a", "USTEC.a", "XAUUSD.a", "AUDJPY.a", "GBPJPY.a", "EURUSD.a", "USDCHF.a"]
STOP_K = [1.0, 2.0]; RR = [2.0, 3.0]; HOLD = [0, 48]

CUTOFFS = {"end2017": pd.Timestamp("2018-01-01"), "end2020": pd.Timestamp("2021-01-01")}
DROUGHT0, DROUGHT1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")


def spread_comm_r(symbol, stop_dist):
    return pbf.cost_in_r(symbol, stop_dist)          # (spread + commission) / stop


def swap_r(symbol, side, entry_dt, exit_dt, entry_px, stop_dist):
    sw = pbf.SWAP_FRAC_NIGHT.get(symbol)
    if sw is None or stop_dist <= 0:
        return 0.0
    nights = (pd.Timestamp(exit_dt).normalize() - pd.Timestamp(entry_dt).normalize()).days
    if nights <= 0:
        return 0.0
    frac = sw[0] if side == "long" else sw[1]
    return -(nights * frac * float(entry_px)) / float(stop_dist)


def parity_check():
    """helpers.fast_sim must reproduce pbf.sim (honest engine) exactly."""
    df = hh.load_h1("US500.a")
    o, h, l, c, atr, dt = hh.arrays(df)
    fams = hh.families(df)
    for nm, k, rr, hold in [("don_break_L20", 1.0, 2.0, 0), ("pullback_L", 2.0, 3.0, 48),
                            ("mom_S", 1.0, 2.0, 48)]:
        mask, side = fams[nm]
        m = mask.fillna(False)
        slow = pbf.apply_costs(pbf.sim(df, m, side, lambda r, _k=k: _k * r["atr14"], rr, hold,
                                       "US500.a", nm, allow_overlap=False))
        fast = pbf.apply_costs(hh.fast_sim(o, h, l, c, atr, m.values, dt, side, k, rr, hold,
                                           "US500.a", nm))
        rs, rf = [t["r"] for t in slow], [t["r"] for t in fast]
        if len(rs) != len(rf) or not np.allclose(rs, rf, atol=1e-9):
            raise SystemExit(f"PARITY FAIL {nm}: {len(rs)} vs {len(rf)}")
        print(f"  parity OK {nm:14} N={len(rs)}")


def regenerate():
    rows = []
    for symbol in ASSETS:
        t0 = time.time()
        df = hh.load_h1(symbol)
        o, h, l, c, atr, dt = hh.arrays(df)
        fams = hh.families(df)
        for fname, (mask, side) in fams.items():
            m = mask.fillna(False).values
            for k in STOP_K:
                for rr in RR:
                    for hold in HOLD:
                        cfg = f"{symbol}|{fname}|k{k}|rr{rr}|h{hold}"
                        trades = hh.fast_sim(o, h, l, c, atr, m, dt, side, k, rr, hold,
                                             symbol, cfg)
                        for t in trades:
                            sc = spread_comm_r(symbol, float(t["stop_dist"]))
                            sr_ = swap_r(symbol, t["side"], t["entry_dt"], t["exit_dt"],
                                         t["entry_px"], t["stop_dist"])
                            rows.append((cfg, symbol, fname, "L" if side == 1 else "S",
                                         k, rr, hold, pd.Timestamp(t["entry_dt"]),
                                         pd.Timestamp(t["exit_dt"]), float(t["r"]), sc, sr_))
        print(f"  regenerated {symbol:10} ({time.time()-t0:.1f}s)  rows={len(rows)}")
    tr = pd.DataFrame(rows, columns=["cfg", "asset", "family", "side", "k", "rr", "hold",
                                     "entry_dt", "exit_dt", "r", "spread_r", "swap_r"])
    tr["r1x"] = tr.r - tr.spread_r - tr.swap_r
    tr["r2x"] = tr.r - 2 * tr.spread_r - tr.swap_r
    return tr


def monthly(series_df, rcol="r1x"):
    s = series_df.set_index("exit_dt")[rcol].resample("ME").sum()
    return s


def gates_asof(tr, book_m, cutoff, nt_grid):
    """Return per-config gate booleans + pre/oos stats at a cutoff."""
    pre = tr[tr.exit_dt < cutoff]
    oos = tr[tr.entry_dt >= cutoff]
    out = []
    # DSR needs cross-grid sharpe std first
    stats = {}
    for cfg, g in pre.groupby("cfg"):
        r = g.r1x.values
        if len(r) < 20:
            continue
        sk, ku = skew_kurt(r)
        stats[cfg] = (per_trade_sharpe(r), len(r), sk, ku)
    srstd = float(np.nanstd([v[0] for v in stats.values()], ddof=1))
    nt = len(stats)

    regime_windows = [(pd.Timestamp("2000-01-01"), DROUGHT0),
                      (DROUGHT0, DROUGHT1)]
    if cutoff > DROUGHT1:
        regime_windows.append((DROUGHT1, pd.Timestamp("2021-01-01")))

    for cfg, g in pre.groupby("cfg"):
        r = g.r1x
        n = len(r)
        meta = g.iloc[0]
        if n < 20:
            continue
        # cost gates
        g_cost1 = r.mean() > 0
        g_cost2 = g.r2x.mean() > 0
        # 3 equal calendar blocks over the pre-cutoff span
        t_first = g.exit_dt.min()
        edges = pd.date_range(t_first, cutoff, periods=4)
        blocks_ok = True
        for b0, b1 in zip(edges[:-1], edges[1:]):
            br = g[(g.exit_dt >= b0) & (g.exit_dt < b1)].r1x
            if len(br) < 8 or br.mean() <= 0:
                blocks_ok = False
                break
        # regime windows
        regime_ok = True
        for w0, w1 in regime_windows:
            wr = g[(g.exit_dt >= w0) & (g.exit_dt < w1)].r1x
            if len(wr) >= 15 and wr.sum() <= 0:
                regime_ok = False
                break
        # dsr
        sr, nn, sk, ku = stats[cfg]
        dsr, _ = deflated_sharpe_from_moments(sr, nn, sk, ku, nt_grid, srstd)
        # tradeable
        g_trade = n >= 40
        # corr to deep book (pre-cutoff months)
        cm = monthly(g)
        j = pd.concat([book_m[book_m.index < cutoff].rename("b"), cm.rename("c")], axis=1).dropna()
        corr = float(j["b"].corr(j["c"])) if len(j) > 6 else np.nan
        g_corr = bool(abs(corr) < 0.30) if np.isfinite(corr) else False

        og = oos[oos.cfg == cfg]
        out.append(dict(cfg=cfg, asset=meta.asset, family=meta.family, side=meta.side,
                        k=meta.k, rr=meta.rr, hold=meta.hold,
                        pre_n=n, pre_avg=r.mean(), pre_sum=r.sum(),
                        g_cost1=g_cost1, g_cost2=g_cost2, g_blocks=blocks_ok,
                        g_regime=regime_ok, dsr=dsr, g_dsr=dsr > 0, g_dsr95=dsr >= 0.95,
                        g_trade=g_trade, corr=corr, g_corr=g_corr,
                        oos_n=len(og), oos_avg=og.r1x.mean() if len(og) else np.nan,
                        oos_sum=og.r1x.sum(),
                        oos_t=(og.r1x.mean() / og.r1x.std(ddof=1) * np.sqrt(len(og)))
                              if len(og) > 2 and og.r1x.std(ddof=1) > 0 else np.nan))
    return pd.DataFrame(out)


def group_report(res, gate_cols, label):
    print("\n" + "=" * 100)
    print(f"CUTOFF {label}: {len(res)} configs gated (>=20 pre-cutoff trades)")
    print("=" * 100)
    res["n_fail"] = sum((~res[c]).astype(int) for c in gate_cols)
    res["passer"] = res.n_fail == 0
    passers = res[res.passer]
    print(f"\nPASS-ALL ({len(passers)}): OOS avgR mean {passers.oos_avg.mean():+.4f} "
          f"median {passers.oos_avg.median():+.4f}  pct_OOS_pos {(passers.oos_avg > 0).mean()*100:.0f}%  "
          f"total oosR {passers.oos_sum.sum():+.0f}")
    for c in gate_cols:
        marg = res[(~res[c]) & (res.n_fail == 1)]
        if len(marg) == 0:
            print(f"marginal-fail {c:9}: none")
            continue
        print(f"marginal-fail {c:9} ({len(marg):3}): OOS avgR mean {marg.oos_avg.mean():+.4f} "
              f"median {marg.oos_avg.median():+.4f}  pct_OOS_pos {(marg.oos_avg > 0).mean()*100:.0f}%  "
              f"total oosR {marg.oos_sum.sum():+.0f}")
    multi = res[res.n_fail >= 2]
    print(f"multi-fail (>=2)   ({len(multi):3}): OOS avgR mean {multi.oos_avg.mean():+.4f} "
          f"median {multi.oos_avg.median():+.4f}  pct_OOS_pos {(multi.oos_avg > 0).mean()*100:.0f}%  "
          f"total oosR {multi.oos_sum.sum():+.0f}")
    # per-gate conditional discriminating power: among configs passing all OTHERS
    print("\nPer-gate conditional test (configs passing all OTHER gates; gate X on/off -> OOS):")
    for c in gate_cols:
        others = [x for x in gate_cols if x != c]
        base = res[np.logical_and.reduce([res[x] for x in others])]
        on, off = base[base[c]], base[~base[c]]
        if len(off) == 0:
            print(f"  {c:9}: pass {len(on):3} avgOOS {on.oos_avg.mean():+.4f} | fail-only-this: none")
            continue
        print(f"  {c:9}: pass {len(on):3} avgOOS {on.oos_avg.mean():+.4f} ({(on.oos_avg>0).mean()*100:.0f}% pos) "
              f"| fail {len(off):3} avgOOS {off.oos_avg.mean():+.4f} ({(off.oos_avg>0).mean()*100:.0f}% pos) "
              f"| delta {(on.oos_avg.mean()-off.oos_avg.mean()):+.4f}")
    # dsr95 as alternative
    d95 = res[res.g_dsr95]
    print(f"\nDSR>=0.95 would pass {len(d95)} configs "
          f"(OOS avg {d95.oos_avg.mean():+.4f})" if len(d95) else "\nDSR>=0.95 would pass 0 configs")
    return res


def main():
    print("parity check (helpers.fast_sim vs pbf.sim, honest engine) ...")
    parity_check()
    if CACHE.exists():
        tr = pd.read_parquet(CACHE)
        print(f"loaded cache {CACHE.name}: {len(tr)} trades")
    else:
        print("regenerating 448 config trade histories ...")
        tr = regenerate()
        tr.to_parquet(CACHE, index=False)
        print(f"wrote {CACHE} ({len(tr)} trades, {tr.cfg.nunique()} configs)")

    # sanity vs saved grid (grid was pre-honesty engine; expect close, not exact)
    grid = pd.read_csv(ROOT / "research" / "dukascopy" / "drought_hunt_results.csv")
    full = tr.groupby("cfg").agg(n=("r1x", "size"), avg=("r1x", "mean")).reset_index()
    parts = full.cfg.str.split("|", expand=True)
    full["asset"], full["family"] = parts[0], parts[1]
    full["k"] = parts[2].str[1:].astype(float)
    full["rr"] = parts[3].str[2:].astype(float)
    full["hold"] = parts[4].str[1:].astype(int)
    m = full.merge(grid, on=["asset", "family", "k", "rr", "hold"], suffixes=("_new", "_old"))
    print(f"\nsanity vs saved grid: matched {len(m)}/448; "
          f"corr(avgR_new, avgR_old) = {m.avg.corr(m.avgR):.3f}; "
          f"mean n ratio {(m.n_new / m.n_old).mean():.3f}")

    book = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
    book["exit_dt"] = pd.to_datetime(book["exit_dt"])
    book_m = book.set_index("exit_dt")["r_net"].resample("ME").sum()

    gate_cols = ["g_cost1", "g_cost2", "g_blocks", "g_regime", "g_dsr", "g_trade", "g_corr"]
    nt_grid = 448
    for label, cutoff in CUTOFFS.items():
        res = gates_asof(tr, book_m, cutoff, nt_grid)
        res = group_report(res, gate_cols, label)
        res.round(4).to_csv(OUT / f"pseudo_history_gates_{label}.csv", index=False)
        print(f"\nwrote pseudo_history_gates_{label}.csv")


if __name__ == "__main__":
    main()
