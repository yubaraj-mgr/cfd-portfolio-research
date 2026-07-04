"""MINI v5 — FINAL (user order 2026-07-04): the mini portfolio definition is FROZEN at v5.
No roster/weight/stop changes without an explicit user ask + the full gauntlet.
(v6 tested & rejected 2026-07-03; stop audit 2026-07-04 = all stops KEEP.)

Roster: Tier-1 five (live weights) + EURUSD_MR_DipFade_Long at 0.5% (NOT its live
1.079% — root DD blowout at full weight) + US500 BOS/CHOCH k3 rr5 + GBPJPY CHOCH k8 rr5 +
GBPJPY BOS k8 rr7 + AUDJPY CHOCH k8 rr5, all structure at 0.3%. $12K, root + deep.
Read-only. Provenance: verbatim from session scratchpad mini_v3.py (the v3->v4->v5
evolution file); logic parity-verified 9/9 modules on both books (research/stop_audit/).

Reference numbers (baseline 9 costs): root PF 1.49 / +3,164.9R / -35.9% DD / CAGR 125.8%;
deep PF 1.29 / +3,968.5R / -44.3% DD / uw 5.9yr / drought -192.4R."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

TIER1 = ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim", "USDJPY_Long", "US500_ORB_Long",
         "AUDJPY_Long",  # v4: live AUDJPY_Long merged (deep PF 1.11, drought +54R)
         "EURUSD_MR_DipFade_Long"]  # v5: MR family, deep drought +14.9R
RISK_OVERRIDE = {"EURUSD_MR_DipFade_Long": 0.5}  # live 1.079% blows root DD -32 -> -44.6%
NEW_RISK = 0.3
# symbol -> list of (module, k, want_state, rr)
STRUCT = {
    "US500.a": [("US500_BOS_Long", 3, 2, 5.0), ("US500_CHOCH_Long", 3, 0, 5.0)],
    "GBPJPY.a": [("GBPJPY_CHOCH_Long", 8, 0, 5.0), ("GBPJPY_BOS_Long", 8, 2, 7.0)],
    "AUDJPY.a": [("AUDJPY_CHOCH_Long", 8, 0, 5.0)],
}


def structure_trades(sym, specs):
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


def max_dd_r(r):
    c = np.cumsum(np.asarray(r, dtype=float))
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    return float((c - peak[1:]).min()) if len(c) else 0.0


def underwater_yrs(eq):
    ev, ts = eq["equity"].values, eq["exit_dt"].values
    pk, pk_t, longest, under = ev[0], ts[0], 0.0, False
    for i in range(len(ev)):
        if ev[i] >= pk:
            if under:
                longest = max(longest, float((ts[i] - pk_t) / np.timedelta64(1, "D")))
            pk, pk_t, under = ev[i], ts[i], False
        else:
            under = True
    if under:
        longest = max(longest, float((ts[-1] - pk_t) / np.timedelta64(1, "D")))
    return longest / 365.25


D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
COLS = ["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]


def stats(label, d):
    d = d.copy().sort_values("exit_dt").reset_index(drop=True)
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    eq = pbf.portfolio_equity(d, 12000.0, 1.0)
    ev = eq["equity"].values
    peak = np.maximum.accumulate(ev)
    ddpct = float(((ev - peak) / peak).min() * 100)
    yrs = (d["exit_dt"].max() - d["entry_dt"].min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    dr = r[(d.exit_dt >= D0) & (d.exit_dt < D1)]
    yr = d.groupby(d["exit_dt"].dt.year)["r_net"].sum()
    print(f"  {label}: N={len(d):6,}  win={float((r>0).mean()*100):5.1f}%  "
          f"PF={wins/losses:.2f}  sumR={r.sum():+9.1f}  DD={ddpct:6.1f}%  "
          f"CAGR={cagr*100:5.1f}%  minEq=${ev.min():>9,.0f}  uw={underwater_yrs(eq):4.1f}yr  "
          f"drought={dr.sum():+7.1f}R  redyrs={int((yr<0).sum())}/{len(yr)}", flush=True)


def run(tag, book_path):
    sts = []
    for sym, specs in STRUCT.items():
        st = structure_trades(sym, specs)
        st["risk_pct"] = NEW_RISK
        sts.append(st[COLS])
    book = pd.read_csv(book_path)
    book = book[book.module.isin(TIER1)].copy()
    book["risk_pct"] = book["module"].map({**MODULE_RISK_PCT, **RISK_OVERRIDE}).fillna(1.0)
    d = pd.concat([book[COLS]] + sts, ignore_index=True)
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    print("=" * 110, flush=True)
    print(f"{tag}: MINI v5 ($12K; structure at {NEW_RISK}%)", flush=True)
    stats("MINI v4 (5+5)  ", d[~d.module.str.contains("EURUSD_")])
    stats("MINI v5 (6+5)  ", d)
    per = d[d.module.str.contains("_BOS_|_CHOCH_")].groupby("module")["r_net"] \
        .agg(["count", "sum", "mean"]).round(2)
    print(per.to_string(), flush=True)


run("ROOT 2018-2026", ROOT / "portfolio_trades.csv")
pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
run("DEEP 2000/11-2026", ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
