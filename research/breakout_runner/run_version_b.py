#!/usr/bin/env python
"""Version B (M15 refinement, spec sec 17) vs window-matched Version A.

Uses the APPROVED engine (engine.py) unchanged. For every symbol with genuine M15
coverage, runs B (CM2 @0.25%) and A over the SAME per-symbol window:
    start = max(2018-01-01, sustained-M15 start, usable-H1 start)
so the A-vs-B comparison is apples-to-apples. Also runs portfolio A/B over the
common M15 window (2020-06-17+). Outputs use the _m15win suffix so the earlier
full-window artifacts are not overwritten.

Feed-basis honesty: for symbols whose M15 came from the BlackBull terminal the H1
data is a DIFFERENT feed (Dukascopy / deep-WTI); the median H1-close basis between
the two feeds is measured and reported per symbol.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E

OUT = E.OUT
SPEC_START = pd.Timestamp("2018-01-01")
END = pd.Timestamp("2026-12-31")
COST, RISK = "CM2", 0.25


def sustained_m15_start(m15: pd.DataFrame) -> pd.Timestamp:
    """First timestamp from which >=90% of the next 400 bar-gaps are exactly 15min
    (same trim logic as engine._trim_nonhourly_head, M15 flavor)."""
    dt = m15["dt"].reset_index(drop=True)
    gap = dt.diff().dt.total_seconds().fillna(900.0).values
    is15 = (gap == 900.0).astype(float)
    frac = pd.Series(is15[::-1]).rolling(400, min_periods=1).mean().values[::-1]
    ok = np.where(frac >= 0.9)[0]
    if len(ok) == 0:
        raise ValueError("no sustained M15 stretch")
    return dt.iloc[int(ok[0])]


def feed_basis(sd: dict, m15: pd.DataFrame, start: pd.Timestamp) -> dict:
    """Median |H1 close(BB-M15 resampled) - H1 close(engine feed)| over the window."""
    m = m15[m15["dt"] >= start]
    key = m["dt"].dt.floor("h")
    h1c = m.groupby(key)["c"].last().rename("c_m15")
    h1 = sd["h1"][sd["h1"]["dt"] >= start]
    j = h1.set_index("dt")["c"].rename("c_h1").to_frame().join(h1c, how="inner").dropna()
    if len(j) == 0:
        return {"n": 0}
    d = (j["c_m15"] - j["c_h1"]).abs()
    atr = E._atr_sma(h1["h"], h1["l"], h1["c"], 14).median()
    return {"n": int(len(j)), "median_abs_close_diff": round(float(d.median()), 5),
            "p90_abs_close_diff": round(float(d.quantile(0.9)), 5),
            "median_h1_atr": round(float(atr), 5),
            "basis_over_atr": round(float(d.median() / atr), 4) if atr > 0 else None}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    p = E.Params()
    all_summ = {}
    sgs, m15s, starts = {}, {}, {}

    for sym in E.TIE_ORDER:
        sd = E.load_symbol(sym)
        sg = E.compute_signals(sd, p)
        m15 = E.load_m15(sym)
        if m15 is None:
            print(f"-> {sym}: NO M15 data, skipped")
            continue
        m15_from = sustained_m15_start(m15)
        h1_from = sd["h1"]["dt"].iloc[0]
        start = max(SPEC_START, m15_from, h1_from)
        src = "dukascopy-disk" if (E.DUKA / f"{E.DATA_SYMBOL[sym]}_M15.csv").exists() \
              else "blackbull-pull"
        basis = feed_basis(sd, m15, start) if src == "blackbull-pull" else {"same_feed": True}
        sgs[sym], m15s[sym], starts[sym] = sg, m15, start
        cov = {"m15_source": src, "m15_raw_range": [str(m15["dt"].iloc[0]), str(m15["dt"].iloc[-1])],
               "m15_sustained_from": str(m15_from), "h1_usable_from": str(h1_from),
               "h1_end": str(sd["h1"]["dt"].iloc[-1]), "window_start": str(start),
               "trim_note": sd["trim_note"], "feed_basis": basis}
        print(f"-> {sym}: window {start.date()} .. h1-end {sd['h1']['dt'].iloc[-1].date()} "
              f"(m15 {src})")

        entry = {"coverage": cov}
        for ver in ("B", "A"):
            res = E.simulate_symbol(sym, sg, p, ver, COST, RISK, start, END,
                                    m15 if ver == "B" else None)
            df = E.trades_frame(res["trades"])
            stem = f"{sym}_{ver}_{COST}_{RISK}pct_m15win"
            df.to_csv(OUT / f"trades_{stem}.csv", index=False)
            meta = {"version": ver, "cost": COST, "risk_pct": RISK, "symbol": sym,
                    "start": str(start.date()), "end": str(END.date()),
                    "window_matched_to_m15": True, "params": E.asdict(p)}
            summ = E.summarize(df, res, COST, RISK, meta)
            (OUT / f"summary_{stem}.json").write_text(
                json.dumps(summ, indent=2, default=str), encoding="utf-8")
            entry[ver] = summ
            r = summ.get("r_cm2", {})
            print(f"   {ver}: signals={summ['n_signals']} trades={summ['n_trades']} "
                  f"skips_m15={summ['skips_m15']} sumR_cm2={r.get('sum_r', 0)} "
                  f"pf={r.get('pf')} wr={r.get('win_rate')}")
        all_summ[sym] = entry

    # portfolio A/B over the common M15 window
    pstart = pd.Timestamp("2020-06-17")
    for ver in ("B", "A"):
        res = E.simulate_portfolio(sgs, p, ver, COST, RISK, pstart, END, m15s)
        df = E.trades_frame(res["trades"])
        stem = f"PORTFOLIO_{ver}_{COST}_{RISK}pct_m15win"
        df.to_csv(OUT / f"trades_{stem}.csv", index=False)
        meta = {"version": ver, "cost": COST, "risk_pct": RISK,
                "symbols": list(sgs), "start": str(pstart.date()), "end": str(END.date()),
                "window_matched_to_m15": True, "params": E.asdict(p)}
        summ = E.summarize(df, res, COST, RISK, meta)
        (OUT / f"summary_{stem}.json").write_text(
            json.dumps(summ, indent=2, default=str), encoding="utf-8")
        all_summ[f"PORTFOLIO_{ver}"] = summ
        r = summ.get("r_cm2", {})
        print(f"-> PORTFOLIO {ver}: signals={summ['n_signals']} trades={summ['n_trades']} "
              f"sumR_cm2={r.get('sum_r', 0)} pf={r.get('pf')}")

    (OUT / "summary_AB_m15win.json").write_text(
        json.dumps(all_summ, indent=2, default=str), encoding="utf-8")
    print("-> wrote", OUT / "summary_AB_m15win.json")


if __name__ == "__main__":
    main()
