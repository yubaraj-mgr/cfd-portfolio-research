"""WHAT-IF (user): US500-only book — 3 live modules (ORB_Long, NR7_Short, PDL_Sweep)
+ 2 new structure longs (choch_long k3 rr5, bos_long k3 rr5, H1) — $12K, 2% risk/trade.
Root 2018-26 and deep. Read-only research; nothing deployed."""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf

SYM = "US500.a"
RISK = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0


def structure_trades(h):
    hi_, lo_, cl = h["high"].values, h["low"].values, h["close"].values
    n = len(h)
    k = 3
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
    h = h.copy()
    h["sl_"] = last_sl
    above = cl > last_sh
    cross_up = above & ~np.roll(above, 1)

    def stop_fn(r):
        d = float(r["close"]) - float(r["sl_"])
        return max(d, float(r["atr14"])) if not np.isnan(d) else np.nan

    out = []
    for name, want in [("US500_BOS_Long", 2), ("US500_CHOCH_Long", 0)]:
        sig = pd.Series((state == want) & cross_up, index=h.index).fillna(False)
        out.extend(pbf.apply_costs(pbf.sim(h, sig, +1, stop_fn, 5.0, 0, SYM, name,
                                           allow_overlap=False)))
    return pd.DataFrame(out)


EXCLUDE = set(sys.argv[1].split(",")) if len(sys.argv) > 1 else set()


def run(tag, book_path, h):
    st = structure_trades(h)
    st = st[pd.notna(st["r_net"])]
    book = pd.read_csv(book_path)
    book = book[(book.symbol == SYM) & (~book.module.isin(EXCLUDE))].copy()
    cols = ["symbol", "module", "entry_dt", "exit_dt", "r_net"]
    d = pd.concat([book[cols], st[cols]], ignore_index=True)
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    d = d.sort_values("exit_dt").reset_index(drop=True)
    d["risk_pct"] = RISK
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    c = np.cumsum(r.values)
    peak = np.maximum.accumulate(np.concatenate([[0.0], c]))
    ddr = float((c - peak[1:]).min())
    eq = pbf.portfolio_equity(d, 12000.0, 1.0)
    ev = eq["equity"].values
    pk = np.maximum.accumulate(ev)
    ddpct = float(((ev - pk) / pk).min() * 100)
    yrs = (d["exit_dt"].max() - d["entry_dt"].min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1 if ev[-1] > 0 else -1.0
    print("=" * 92)
    print(f"{tag}: US500 ALL-IN (5 modules, $12K, {RISK}%/trade)")
    print(f"  N={len(d):,}  win={float((r>0).mean()*100):.1f}%  PF={wins/losses:.2f}  "
          f"sumR={r.sum():+.1f}  maxDD={ddr:.1f}R / {ddpct:.1f}%")
    print(f"  final ${ev[-1]:,.0f}  CAGR {cagr*100:.1f}%  min equity ${ev.min():,.0f}")
    per = d.groupby("module")["r_net"].agg(["count", "sum", "mean"]).round(2)
    print(per.to_string())
    yr = d.groupby(d["exit_dt"].dt.year)["r_net"].sum().round(1)
    print("  yearly R:", {int(k): float(v) for k, v in yr.items()})


run("ROOT 2018-2026", ROOT / "portfolio_trades.csv", pbf.prep_h1(SYM).reset_index(drop=True))
pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
run("DEEP 2011-2026", ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv",
    pbf.prep_h1(SYM).reset_index(drop=True))
