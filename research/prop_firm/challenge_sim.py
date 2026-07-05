"""PROP-FIRM CHALLENGE SIM — can the mini v5 book pass, and at what risk scale?
(2026-07-05, user commission: "find the best way to pass prop firms")

Runs the FROZEN mini v5 root book (2018-2026 broker-cost ledger + regenerated
structure trades WITH prices) through a two-phase FTMO-style challenge with HONEST
mark-to-market: floating P&L counts, and the intraday trough is approximated from
each open trade's DAILY ADVERSE EXTREME (low for longs, high for shorts) summed
across the book — conservative: assumes all adverse extremes hit simultaneously,
which for this correlated momentum book is close to true on risk-off days.

Rules modeled (defaults = FTMO-style; per-firm variants pluggable):
  phase1 target +10% (on CLOSED balance), phase2 +5%, no time limit,
  max daily loss 5%  (anchor = max(balance, equity) at prev close - FTMO-style),
  max total loss 10% (STATIC on initial balance, equity incl. floating;
                      TRAILING variant available),
  funded: same loss rules, 30-day payout cycle, positive balance pays out
  split*profit and balance resets to initial (FTMO-style), fee refunded with
  the first payout.

Sizing note: risk is % of INITIAL balance (no compounding inside a phase) — the
scale knob multiplies every module's frozen risk_pct.

Start-date honesty: EVERY trading day 2018-02..2025-12 is a challenge start
(overlapping windows) -> the pass/bust numbers are a distribution over "whenever
you happen to start", not a cherry-picked launch date.

KNOWN OPTIMISMS/PESSIMISMS (stated, not hidden):
 + root era 2018-2026 excludes the 2013-17 drought (pass rates would be worse there)
 + exit-day realized P&L books at day close (a stop hit intraday shows in the
   trough via the adverse extreme, so daily-loss checks still see it)
 - simultaneous-adverse-extreme trough is pessimistic on uncorrelated days
Run: PYTHONUTF8=1 python research/prop_firm/challenge_sim.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

OUT = ROOT / "research" / "prop_firm"
TIER1 = ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim", "USDJPY_Long", "US500_ORB_Long",
         "AUDJPY_Long", "EURUSD_MR_DipFade_Long"]
RISK_OVERRIDE = {"EURUSD_MR_DipFade_Long": 0.5}
NEW_RISK = 0.3
STRUCT = {
    "US500.a": [("US500_BOS_Long", 3, 2, 5.0), ("US500_CHOCH_Long", 3, 0, 5.0)],
    "GBPJPY.a": [("GBPJPY_CHOCH_Long", 8, 0, 5.0), ("GBPJPY_BOS_Long", 8, 2, 7.0)],
    "AUDJPY.a": [("AUDJPY_CHOCH_Long", 8, 0, 5.0)],
}
FULL_COLS = ["symbol", "module", "side", "entry_dt", "exit_dt", "entry_px",
             "stop_dist", "r_net", "risk_pct"]


def structure_trades(sym, specs):
    """verbatim frozen mini_v5 logic (research/mini_v5/mini_v5.py), FULL columns kept"""
    h = pbf.prep_h1(sym).reset_index(drop=True)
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
        hh = h.copy()
        hh["sl_"] = last_sl
        above = cl > last_sh
        cross_up = above & ~np.roll(above, 1)

        def stop_fn(r):
            d = float(r["close"]) - float(r["sl_"])
            return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan

        for name, kk, want, rr in specs:
            if kk != k:
                continue
            sig = pd.Series((state == want) & cross_up, index=hh.index).fillna(False)
            out.extend(pbf.apply_costs(pbf.sim(hh, sig, +1, stop_fn, rr, 0, sym, name,
                                               allow_overlap=False)))
    d = pd.DataFrame(out)
    return d[pd.notna(d["r_net"])]


def build_book():
    cache = OUT / "root_trades_full.csv"
    if cache.exists():
        d = pd.read_csv(cache)
    else:
        book = pd.read_csv(ROOT / "portfolio_trades.csv")
        book = book[book.module.isin(TIER1)].copy()
        book["risk_pct"] = book["module"].map({**MODULE_RISK_PCT, **RISK_OVERRIDE}).fillna(1.0)
        sts = []
        for sym, specs in STRUCT.items():
            st = structure_trades(sym, specs)
            st["risk_pct"] = NEW_RISK
            sts.append(st)
        d = pd.concat([book[FULL_COLS]] + [s[FULL_COLS] for s in sts], ignore_index=True)
        d.to_csv(cache, index=False)
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    ref = d["r_net"].sum()
    print(f"book: {len(d)} trades, sumR {ref:+.1f} "
          f"(mini v5 root ref +3,164.9R is WEIGHTED; raw check only)")
    return d


def daily_bars(symbols):
    bars = {}
    for s in symbols:
        h = pbf.prep_h1(s)
        g = h.groupby(h["dt"].dt.normalize())
        bars[s] = pd.DataFrame({"high": g["high"].max(), "low": g["low"].min(),
                                "close": g["close"].last()})
    return bars


def build_mtm(d, bars):
    """per-day portfolio arrays at scale 1.0 (weighted % of initial balance):
    realized[d], float_close[d], float_worst[d] (worst uses adverse extremes and
    INCLUDES trades that exit that day; float_close excludes them)."""
    days = pd.bdate_range(d["entry_dt"].min().normalize(),
                          d["exit_dt"].max().normalize())
    # include weekend days that actually have bars (Sunday sessions) — use union
    all_days = sorted(set(days) | {dt for s in bars for dt in bars[s].index})
    idx = {dt: i for i, dt in enumerate(all_days)}
    n = len(all_days)
    realized = np.zeros(n)
    f_close = np.zeros(n)
    f_worst = np.zeros(n)
    for t in d.itertuples():
        b = bars[t.symbol]
        w = t.risk_pct                        # % risked per 1R at scale 1.0
        sgn = 1.0 if t.side == "long" else -1.0
        e_day = t.entry_dt.normalize()
        x_day = t.exit_dt.normalize()
        sl = b.loc[(b.index >= e_day) & (b.index <= x_day)]
        realized[idx[x_day]] += t.r_net * w
        for dt, row in sl.iterrows():
            i = idx[dt]
            adverse = row["low"] if sgn > 0 else row["high"]
            fw = sgn * (adverse - t.entry_px) / t.stop_dist
            f_worst[i] += min(fw, 0.0) * w if dt == x_day else fw * w
            if dt < x_day:
                f_close[i] += sgn * (row["close"] - t.entry_px) / t.stop_dist * w
    return np.array(all_days, dtype="datetime64[ns]"), realized, f_close, f_worst


def run_phase(start, scale, target, daily_loss, max_loss, trailing,
              realized, f_close, f_worst, n):
    """returns (outcome, end_index): outcome 'pass'|'fail'|'end'"""
    bal, peak = 0.0, 0.0                       # % of initial balance
    prev_eq = 0.0
    i = start
    while i < n:
        anchor = max(bal, prev_eq)
        worst = bal + f_worst[i] * scale
        if anchor - worst >= daily_loss:
            return "fail", i
        floor = (peak - max_loss) if trailing else (-max_loss)
        if worst <= floor:
            return "fail", i
        bal += realized[i] * scale
        if bal <= floor:
            return "fail", i
        eq = bal + f_close[i] * scale
        peak = max(peak, eq)
        prev_eq = eq
        if target is not None and bal >= target:
            return "pass", i
        i += 1
    return "end", n - 1


def run_funded(start, scale, daily_loss, max_loss, trailing, split,
               realized, f_close, f_worst, n, cycle=21):
    """funded phase, continuous walk: payout every ~21 trading days IF balance>0
    (then balance and DD state reset, FTMO-style). Losing months CARRY — the
    drawdown floor does NOT reset on a negative cycle.
    returns (total_paid_pct_of_balance, months_survived, busted)."""
    paid, months = 0.0, 0
    bal, peak, prev_eq = 0.0, 0.0, 0.0
    i, next_settle = start, start + cycle
    while i < n:
        anchor = max(bal, prev_eq)
        worst = bal + f_worst[i] * scale
        floor = (peak - max_loss) if trailing else (-max_loss)
        if anchor - worst >= daily_loss or worst <= floor:
            return paid, months, True
        bal += realized[i] * scale
        if bal <= floor:
            return paid, months, True
        eq = bal + f_close[i] * scale
        peak = max(peak, eq)
        prev_eq = eq
        if i >= next_settle:
            months += 1
            if bal > 0:
                paid += bal * split
                bal, peak, prev_eq = 0.0, 0.0, 0.0   # payout resets the account
            next_settle = i + cycle
        i += 1
    return paid, months, False


def challenge_grid(tag, days, realized, f_close, f_worst,
                   fee=540.0, balance=100_000.0,
                   target1=10.0, target2=5.0, daily_loss=5.0, max_loss=10.0,
                   trailing=False, split=0.8):
    n = len(realized)
    starts = [i for i in range(n) if days[i] < np.datetime64("2025-10-01")]
    print(f"\n=== {tag}: FTMO-style 10/5 targets, {daily_loss}% daily, "
          f"{max_loss}% {'TRAILING' if trailing else 'static'} max, "
          f"${balance:,.0f} acct, fee ${fee:,.0f} ===")
    print(f"{'scale':>6} {'P(p1)':>7} {'P(p1+2)':>8} {'med days':>9} "
          f"{'P(bust1yr|fund)':>16} {'E[paid$/attempt]':>17} {'EV$':>9}")
    rows = []
    for scale in (0.10, 0.15, 0.20, 0.25, 0.30, 0.40):
        res = {"pass": 0, "fail": 0, "end": 0}
        funded_paid, funded_months, funded_bust = [], [], 0
        days_to_fund = []
        for s in starts:
            o1, i1 = run_phase(s, scale, target1, daily_loss, max_loss, trailing,
                               realized, f_close, f_worst, n)
            if o1 != "pass":
                res[o1] += 1
                continue
            o2, i2 = run_phase(i1 + 1, scale, target2, daily_loss, max_loss, trailing,
                               realized, f_close, f_worst, n)
            if o2 != "pass":
                res["fail" if o2 == "fail" else "end"] += 1
                continue
            res["pass"] += 1
            days_to_fund.append(i2 - s)
            paid, months, busted = run_funded(i2 + 1, scale, daily_loss, max_loss,
                                              trailing, split,
                                              realized, f_close, f_worst, n)
            funded_paid.append(paid)
            funded_months.append(months)
            funded_bust += int(busted and months <= 12)
        tot = sum(res.values())
        p12 = res["pass"] / tot
        e_paid = (np.mean(funded_paid) if funded_paid else 0.0) / 100 * balance
        ev = p12 * (e_paid + fee) - fee          # fee refunded on first payout
        bust1yr = funded_bust / max(len(funded_paid), 1)
        md = int(np.median(days_to_fund)) if days_to_fund else -1
        print(f"{scale:>6.2f} {'-':>7} {p12:>8.1%} {md:>9} {bust1yr:>16.1%} "
              f"{e_paid:>17,.0f} {ev:>+9,.0f}")
        rows.append({"tag": tag, "scale": scale, "p_funded": p12,
                     "med_days_to_fund": md, "bust_1yr": bust1yr,
                     "e_paid_usd": e_paid, "ev_usd": ev})
    return rows


def main():
    OUT.mkdir(exist_ok=True)
    d = build_book()
    bars = daily_bars(sorted(d["symbol"].unique()))
    days, realized, f_close, f_worst = build_mtm(d, bars)
    print(f"MTM built: {len(days)} days {pd.Timestamp(days[0]).date()}.."
          f"{pd.Timestamp(days[-1]).date()}")

    all_rows = []
    all_rows += challenge_grid("FULL BOOK / static-DD", days, realized, f_close, f_worst)
    all_rows += challenge_grid("FULL BOOK / trailing-DD", days, realized, f_close,
                               f_worst, trailing=True)

    # gold-core subset: the 2 gold modules carry the deep P&L with fewer concurrent
    # positions (less floating stack) — test whether LESS book passes MORE
    d2 = d[d.module.isin(["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim"])]
    days2, r2, fc2, fw2 = build_mtm(d2.reset_index(drop=True), bars)
    all_rows += challenge_grid("GOLD-CORE / static-DD", days2, r2, fc2, fw2)

    pd.DataFrame(all_rows).to_csv(OUT / "challenge_grid.csv", index=False)
    print(f"\nwrote {OUT / 'challenge_grid.csv'}")


if __name__ == "__main__":
    main()
