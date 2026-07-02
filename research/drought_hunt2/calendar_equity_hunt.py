"""Drought Hunt 2 -- calendar/structural equity effects on US500/USTEC.
Pre-registered in CALENDAR_EQUITY_FINDINGS.md BEFORE this script was run.
Honesty: calendar windows are known in advance (exchange + Fed calendars) -> no lookahead;
entries at bar OPEN (or the owned market-on-close convention where stated), entry-day stop
check, gap fills at OPEN, ATR from CLOSED bars only (shift 1). Costs pessimistic per CAGE.
ASCII-only output (cp1252 console).
"""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / "research" / "dukascopy" / "data"
OUT = ROOT / "research" / "drought_hunt2"

# ---------------- cost model (pre-registered, pessimistic) ----------------
SPREAD_PTS = {"US500.a": 1.12, "USTEC.a": 2.0}   # max(BB universe snapshot, duka nonzero median)
SWAP_ANNUAL = 0.0618                              # 6.18% p.a. financing, charged on notional
STOP_ATR_MULT = 3.0                               # disaster stop = 3 x daily ATR14 (owned convention)

DROUGHT = (pd.Timestamp("2013-01-01"), pd.Timestamp("2017-12-31"))
CHOP = (pd.Timestamp("2011-09-01"), pd.Timestamp("2012-12-31"))
MODERN = (pd.Timestamp("2018-01-01"), pd.Timestamp("2026-12-31"))
BLOCKS = [("B1_2011-2016", "2011-09-01", "2016-12-31"),
          ("B2_2017-2021", "2017-01-01", "2021-12-31"),
          ("B3_2022-2026", "2022-01-01", "2026-12-31")]

# ---------------- FOMC scheduled announcement dates (statement day) ----------------
# Source: federalreserve.gov/monetarypolicy/fomccalendars.htm (2021-2026) +
# fomchistorical2011..2020.htm, fetched 2026-07-02. Unscheduled conference calls and
# notation votes EXCLUDED (not known in advance). 2020-03-17/18 was CANCELLED
# (publicly, on 2020-03-15, before the pre-drift entry) -> excluded.
FOMC = """
2011-09-21 2011-11-02 2011-12-13
2012-01-25 2012-03-13 2012-04-25 2012-06-20 2012-08-01 2012-09-13 2012-10-24 2012-12-12
2013-01-30 2013-03-20 2013-05-01 2013-06-19 2013-07-31 2013-09-18 2013-10-30 2013-12-18
2014-01-29 2014-03-19 2014-04-30 2014-06-18 2014-07-30 2014-09-17 2014-10-29 2014-12-17
2015-01-28 2015-03-18 2015-04-29 2015-06-17 2015-07-29 2015-09-17 2015-10-28 2015-12-16
2016-01-27 2016-03-16 2016-04-27 2016-06-15 2016-07-27 2016-09-21 2016-11-02 2016-12-14
2017-02-01 2017-03-15 2017-05-03 2017-06-14 2017-07-26 2017-09-20 2017-11-01 2017-12-13
2018-01-31 2018-03-21 2018-05-02 2018-06-13 2018-08-01 2018-09-26 2018-11-08 2018-12-19
2019-01-30 2019-03-20 2019-05-01 2019-06-19 2019-07-31 2019-09-18 2019-10-30 2019-12-11
2020-01-29 2020-04-29 2020-06-10 2020-07-29 2020-09-16 2020-11-05 2020-12-16
2021-01-27 2021-03-17 2021-04-28 2021-06-16 2021-07-28 2021-09-22 2021-11-03 2021-12-15
2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14
2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13
2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18
2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10
2026-01-28 2026-03-18 2026-04-29 2026-06-17
""".split()
FOMC = pd.to_datetime(FOMC)


def us_dst(d):
    """US DST: 2nd Sunday of March .. 1st Sunday of November (2007+ rule)."""
    y = d.year
    mar = pd.Timestamp(y, 3, 1)
    dst_start = mar + pd.Timedelta(days=(6 - mar.dayofweek) % 7 + 7)   # 2nd Sunday Mar
    nov = pd.Timestamp(y, 11, 1)
    dst_end = nov + pd.Timedelta(days=(6 - nov.dayofweek) % 7)         # 1st Sunday Nov
    return dst_start <= d.normalize() < dst_end


def load_daily(sym):
    df = pd.read_csv(DATA / f"{sym}_Daily.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    df = df[df.dt.dt.dayofweek < 5].sort_values("dt").reset_index(drop=True)  # weekdays only
    pc = df["close"].shift(1)
    tr = pd.concat([(df.high - df.low), (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr14"] = tr.rolling(14, min_periods=14).mean().shift(1)  # CLOSED bars only
    return df


def load_h1(sym):
    df = pd.read_csv(DATA / f"{sym}_H1.csv")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y.%m.%d %H:%M:%S")
    df = df.sort_values("dt").reset_index(drop=True)
    return df


def swap_r(entry_px, nights, stop):
    return nights * entry_px * SWAP_ANNUAL / 360.0 / stop


def sim_daily_window(d, i_entry, i_exit, sym, entry_at_open=True):
    """Long from day i_entry (open or close) to day i_exit close, 3xATR14 disaster stop.
    Honest: entry-day stop check, gap fills at open. Returns trade dict or None."""
    atr = d.atr14.iloc[i_entry]
    if np.isnan(atr) or atr <= 0:
        return None
    stop = STOP_ATR_MULT * atr
    epx = float(d.open.iloc[i_entry]) if entry_at_open else float(d.close.iloc[i_entry])
    sl = epx - stop
    j0 = i_entry if entry_at_open else i_entry + 1
    for j in range(j0, i_exit + 1):
        op, lo = float(d.open.iloc[j]), float(d.low.iloc[j])
        if op <= sl:                                   # gapped through stop -> fill at open
            xpx, reason, i_x = op, "SL_GAP", j
            break
        if lo <= sl:
            xpx, reason, i_x = sl, "SL", j
            break
    else:
        xpx, reason, i_x = float(d.close.iloc[i_exit]), "TIME", i_exit
    nights = max((d.dt.iloc[i_x] - d.dt.iloc[i_entry]).days, 0)
    r_gross = (xpx - epx) / stop
    cost = SPREAD_PTS[sym] / stop + swap_r(epx, nights, stop)
    return dict(dt_entry=d.dt.iloc[i_entry], dt_exit=d.dt.iloc[i_x], symbol=sym, side="long",
                entry_px=epx, exit_px=xpx, stop_dist=stop, r_gross=r_gross,
                cost_1x=cost, r_net=r_gross - cost, reason=reason,
                spread_r=SPREAD_PTS[sym] / stop, swap_r=swap_r(epx, nights, stop))


def tom_trades(d, sym, n_last=4, n_first=3):
    """Turn-of-month: open of n_last-th-from-last trading day -> close of n_first-th
    trading day of next month."""
    d = d.dropna(subset=["atr14"]).reset_index(drop=True)
    ym = d.dt.dt.to_period("M")
    groups = {k: g.index.to_list() for k, g in d.groupby(ym)}
    keys = sorted(groups)
    rows = []
    for k, knext in zip(keys[:-1], keys[1:]):
        if (knext - k).n != 1:
            continue
        g, gn = groups[k], groups[knext]
        if len(g) < n_last + 2 or len(gn) < n_first:
            continue
        t = sim_daily_window(d, g[-n_last], gn[n_first - 1], sym)
        if t:
            rows.append(t)
    return pd.DataFrame(rows)


def friday_long(d, sym):
    """OWNED edge replication (overlap guard only): Friday close -> Monday close."""
    d = d.dropna(subset=["atr14"]).reset_index(drop=True)
    rows = []
    for i in range(len(d) - 1):
        if d.dt.iloc[i].dayofweek == 4 and d.dt.iloc[i + 1].dayofweek == 0:
            t = sim_daily_window(d, i, i + 1, sym, entry_at_open=False)
            if t:
                rows.append(t)
    return pd.DataFrame(rows)


def fomc_trades(h, d, sym, entry_shift=0, exit_shift=0):
    """Pre-FOMC drift: open of 12:00 ET bar on day T-1 -> open of 12:00 ET bar on day T
    (always out before any statement; 2011-12 statements could be 12:30 ET).
    Data clock = UTC+2 fixed -> 12:00 ET bar open hour = 18 (US DST) / 19 (winter)."""
    d = d.dropna(subset=["atr14"])
    d = d.set_index(d.dt.dt.normalize())
    hidx = h.set_index("dt")
    rows = []
    for ann in FOMC:
        if ann.normalize() not in d.index:
            continue
        hr = (18 if us_dst(ann) else 19) % 24
        # previous trading day from the daily calendar
        pos = d.index.get_loc(ann.normalize())
        if isinstance(pos, slice) or pos == 0:
            continue
        prev = d.index[pos - 1]
        t_in = prev + pd.Timedelta(hours=hr + entry_shift)
        t_out = ann.normalize() + pd.Timedelta(hours=hr + exit_shift)
        seg = hidx.loc[t_in:t_out]
        if len(seg) < 3 or seg.index[0] != t_in or seg.index[-1] != t_out:
            continue  # missing bars -> skip (no fabricated fills)
        atr = d.atr14.loc[prev]
        if np.isnan(atr) or atr <= 0:
            continue
        stop = STOP_ATR_MULT * atr
        epx = float(seg.open.iloc[0])
        sl = epx - stop
        xpx, reason, t_x = float(seg.open.iloc[-1]), "TIME", seg.index[-1]
        for tt, row in seg.iloc[:-1].iterrows():  # entry bar included; exit bar open = exit
            if row.open <= sl:
                xpx, reason, t_x = float(row.open), "SL_GAP", tt
                break
            if row.low <= sl:
                xpx, reason, t_x = sl, "SL", tt
                break
        nights = max((t_x.normalize() - prev).days, 0)
        r_gross = (xpx - epx) / stop
        cost = SPREAD_PTS[sym] / stop + swap_r(epx, nights, stop)
        rows.append(dict(dt_entry=t_in, dt_exit=t_x, symbol=sym, side="long", entry_px=epx,
                         exit_px=xpx, stop_dist=stop, r_gross=r_gross, cost_1x=cost,
                         r_net=r_gross - cost, reason=reason,
                         spread_r=SPREAD_PTS[sym] / stop, swap_r=swap_r(epx, nights, stop)))
    return pd.DataFrame(rows)


# ---------------- metrics ----------------
def seg_sum(t, a, b, col="r_net"):
    m = (t.dt_entry >= pd.Timestamp(a)) & (t.dt_entry <= pd.Timestamp(b))
    return t.loc[m, col].sum(), int(m.sum())


def stress(t, mult):
    return (t.r_gross - t.spread_r * mult - t.swap_r).sum()


def monthly_r(t, dtcol="dt_exit"):
    return t.set_index(pd.to_datetime(t[dtcol]))["r_net"].resample("ME").sum()


def report(t, name, book_m, fri_m=None):
    if t.empty:
        print(f"{name}: NO TRADES")
        return None
    full = t.r_net.sum()
    dr, ndr = seg_sum(t, *DROUGHT)
    ch, _ = seg_sum(t, *CHOP)
    mo, _ = seg_sum(t, *MODERN)
    blocks = {b[0]: round(seg_sum(t, b[1], b[2])[0], 1) for b in BLOCKS}
    s2, s3 = stress(t, 2), stress(t, 3)
    wr = (t.r_net > 0).mean()
    cm = monthly_r(t)
    cb = pd.concat([book_m.rename("b"), cm.rename("c")], axis=1).dropna()
    corr = cb.b.corr(cb.c) if len(cb) > 12 else np.nan
    cf = np.nan
    if fri_m is not None:
        cf_df = pd.concat([fri_m.rename("f"), cm.rename("c")], axis=1).dropna()
        cf = cf_df.f.corr(cf_df.c) if len(cf_df) > 12 else np.nan
    print(f"{name}: n={len(t)} winrate={wr:.2f} FULL={full:+.1f}R | drought13-17={dr:+.1f}R (n={ndr})"
          f" chop11-12={ch:+.1f}R modern18-26={mo:+.1f}R | blocks={blocks} | 2x={s2:+.1f}R 3x={s3:+.1f}R"
          f" | corr_book={corr:+.2f} corr_friday={cf:+.2f}")
    return dict(name=name, n=len(t), winrate=wr, full=full, drought=dr, chop=ch, modern=mo,
                blocks=blocks, s2=s2, s3=s3, corr_book=corr, corr_friday=cf)


def weekend_component(t, d):
    """Sum of Fri-close -> Mon-close moves (in R) inside each trade's hold window."""
    dd = d.dropna(subset=["atr14"]).reset_index(drop=True)
    out = []
    for _, tr in t.iterrows():
        m = (dd.dt >= tr.dt_entry) & (dd.dt <= tr.dt_exit)
        seg = dd[m].reset_index(drop=True)
        w = 0.0
        for i in range(len(seg) - 1):
            if seg.dt.iloc[i].dayofweek == 4 and seg.dt.iloc[i + 1].dayofweek == 0:
                w += (seg.close.iloc[i + 1] - seg.close.iloc[i]) / tr.stop_dist
        out.append(w)
    return np.array(out)


def main():
    book = pd.read_csv(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
    book["exit_dt"] = pd.to_datetime(book["exit_dt"])
    book_m = book.set_index("exit_dt")["r_net"].resample("ME").sum()

    results = {}
    for sym in ["US500.a", "USTEC.a"]:
        d = load_daily(sym)
        h = load_h1(sym)
        fri = friday_long(d, sym)
        fri_m = monthly_r(fri)
        print(f"\n==== {sym} ====  (FRIDAY-LONG owned replication: {fri.r_net.sum():+.1f}R n={len(fri)})")

        # ---- H1 TOM: base + full +/-1 grid (robustness, verdict on BASE) ----
        print("-- H1 turn-of-month --")
        for nl in (3, 4, 5):
            for nf in (2, 3, 4):
                t = tom_trades(d, sym, nl, nf)
                tag = f"TOM_{sym}_last{nl}_first{nf}" + ("_BASE" if (nl, nf) == (4, 3) else "")
                r = report(t, tag, book_m, fri_m)
                results[tag] = (t, r)
                if (nl, nf) == (4, 3):
                    wc = weekend_component(t, d)
                    print(f"   BASE weekend-strip: total={t.r_net.sum():+.1f}R weekend_part={wc.sum():+.1f}R "
                          f"stripped={t.r_net.sum() - wc.sum():+.1f}R")
                    # H3a subset: quarter-boundary months vs others (no new params)
                    qm = t[t.dt_entry.dt.month.isin([3, 6, 9, 12])]
                    nq = t[~t.dt_entry.dt.month.isin([3, 6, 9, 12])]
                    print(f"   H3a quarter-end TOM: {qm.r_net.sum():+.1f}R (n={len(qm)}) vs "
                          f"non-quarter: {nq.r_net.sum():+.1f}R (n={len(nq)})")

        # ---- H2 FOMC: base + shifts ----
        print("-- H2 pre-FOMC drift --")
        for es, xs, tag in [(0, 0, "BASE"), (-1, 0, "entryM1"), (1, 0, "entryP1"), (0, -1, "exitM1"), (0, 1, "exitP1_FLAG2011-12")]:
            t = fomc_trades(h, d, sym, es, xs)
            r = report(t, f"FOMC_{sym}_{tag}", book_m, fri_m)
            results[f"FOMC_{sym}_{tag}"] = (t, r)

        # ---- H3b quarter-bounce conditional ----
        print("-- H3b quarter-rebalance bounce (long first 3 td of new quarter if prior qtr > +5%) --")
        dd = d.dropna(subset=["atr14"]).reset_index(drop=True)
        q = dd.dt.dt.to_period("Q")
        qgroups = {k: g.index.to_list() for k, g in dd.groupby(q)}
        qkeys = sorted(qgroups)
        rows = []
        for k, knext in zip(qkeys[:-1], qkeys[1:]):
            g, gn = qgroups[k], qgroups[knext]
            if len(gn) < 3 or len(g) < 10:
                continue
            qret = dd.close.iloc[g[-1]] / dd.close.iloc[g[0]] - 1
            if qret > 0.05:
                t = sim_daily_window(dd, gn[0], gn[2], sym)
                if t:
                    rows.append(t)
        t = pd.DataFrame(rows)
        r = report(t, f"QBOUNCE_{sym}_gt5pct", book_m, fri_m)
        results[f"QBOUNCE_{sym}"] = (t, r)

        # recent ATR for deployability
        print(f"   deployability inputs: last close={d.close.iloc[-1]:.0f} "
              f"ATR14 recent={d.atr14.iloc[-1]:.0f} stop3x={3*d.atr14.iloc[-1]:.0f} pts")

    # save base trades for possible survivors
    for key, fname in [("TOM_US500.a_last4_first3_BASE", "trades_TOM_US500.csv"),
                       ("TOM_USTEC.a_last4_first3_BASE", "trades_TOM_USTEC.csv"),
                       ("FOMC_US500.a_BASE", "trades_FOMC_US500.csv"),
                       ("FOMC_USTEC.a_BASE", "trades_FOMC_USTEC.csv")]:
        t = results[key][0]
        if not t.empty:
            t[["dt_entry", "dt_exit", "symbol", "side", "r_net"]].to_csv(OUT / fname, index=False)
    print("\nsaved base trade CSVs to research/drought_hunt2/")


if __name__ == "__main__":
    main()
