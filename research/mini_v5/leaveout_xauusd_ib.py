"""LEAVE-OUT BACKTEST: MINI v5 book WITHOUT XAUUSD_InsideBreakout, both eras.

Falsify-first cut analysis: build the frozen v5 book exactly as
research/mini_v5/mini_v5_report.py does (TIER1 rows from the era ledger with
MODULE_RISK_PCT weights + EURUSD_MR_DipFade_Long override 0.5 + the 5 structure
longs rebuilt live via pbf.build_structure_trades() at 0.3%), then score the
book twice per era: WITH all 11 modules (reconciliation gate vs the frozen v5
reference numbers) and WITHOUT XAUUSD_InsideBreakout (rows dropped).

Run:  set PYTHONUTF8=1  &&  python research/mini_v5/leaveout_xauusd_ib.py
"""
import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

# -- v5 book definition (mirrors mini_v5.py / mini_v5_report.py; freeze lives there) --
TIER1 = ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim", "USDJPY_Long",
         "US500_ORB_Long", "AUDJPY_Long", "EURUSD_MR_DipFade_Long"]
RISK_OVERRIDE = {"EURUSD_MR_DipFade_Long": 0.5}
NEW_RISK = 0.3
COLS = ["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
DROP = "XAUUSD_InsideBreakout"

# Frozen v5 reference numbers (reconciliation gate for the WITH variant)
REF = {
    "ROOT": {"PF": 1.49, "sumR": 3164.9, "DD": -35.9, "CAGR": 126.0},
    "DEEP": {"PF": 1.29, "sumR": 3968.5, "DD": -44.3, "CAGR": None},
}


def build_book(book_path):
    """The full v5 ledger for one era: frozen TIER1 trades from book_path + the
    5 structure longs rebuilt live from whatever data dirs pbf points at now."""
    st = pd.DataFrame(pbf.apply_costs(pbf.build_structure_trades()))
    st = st[pd.notna(st["r_net"])].copy()
    st["risk_pct"] = NEW_RISK
    book = pd.read_csv(book_path)
    book = book[book.module.isin(TIER1)].copy()
    book["risk_pct"] = book["module"].map({**MODULE_RISK_PCT, **RISK_OVERRIDE}).fillna(1.0)
    d = pd.concat([book[COLS], st[COLS]], ignore_index=True)
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    return d.sort_values("exit_dt").reset_index(drop=True)


def max_underwater_years(eq):
    """Longest consecutive stretch with equity below its running peak, in years:
    days from the peak date to the recovery date (or to the last point if the
    curve never recovers), / 365.25."""
    max_days = 0
    peak = -np.inf
    peak_dt = None
    underwater = False
    for dt_, e in zip(eq["exit_dt"], eq["equity"]):
        if e >= peak:
            if underwater and peak_dt is not None:  # recovery point closes the stretch
                max_days = max(max_days, (dt_ - peak_dt).days)
            peak, peak_dt, underwater = e, dt_, False
        else:
            underwater = True
            max_days = max(max_days, (dt_ - peak_dt).days)  # ongoing / never-recovered
    return max_days / 365.25


def portfolio_stats(d):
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
    return {
        "N": int(len(d)), "PF": float(wins / losses), "sumR": float(r.sum()),
        "DD": ddpct, "CAGR": float(cagr * 100),
        "finalEq": float(ev[-1]), "minEq": float(ev.min()),
        "drought": float(dr.sum()),
        "redyrs": int((yr < 0).sum()), "totyrs": int(len(yr)),
        "maxUWyrs": float(max_underwater_years(eq)),
    }


def reconcile(tag, s):
    """Compare the WITH-variant against the frozen refs; flag >~1% deviations."""
    ref = REF[tag]
    out = {}
    for k, refv in ref.items():
        if refv is None:
            out[k] = {"ref": None, "got": round(s[k], 2), "ok": None}
            continue
        got = s[k]
        tol = abs(refv) * 0.011 + 1e-9  # ~1%
        ok = abs(got - refv) <= tol
        out[k] = {"ref": refv, "got": round(got, 2), "ok": bool(ok)}
        if not ok:
            print(f"  !!! RECONCILIATION MISMATCH {tag} {k}: ref {refv} vs got {got:.2f}")
    return out


def fmt(s):
    return (f"N {s['N']:>5} | PF {s['PF']:.2f} | sumR {s['sumR']:+9.1f} | "
            f"DD {s['DD']:6.1f}% | CAGR {s['CAGR']:7.1f}% | finalEq {s['finalEq']:>15,.0f} | "
            f"minEq {s['minEq']:>9,.0f} | drought {s['drought']:+8.1f}R | "
            f"red {s['redyrs']}/{s['totyrs']} | maxUW {s['maxUWyrs']:.2f}y")


def main():
    results = {}

    print("=== ROOT 2018-2026: building v5 book (structure rebuild, takes a while) ...", flush=True)
    d_root = build_book(ROOT / "portfolio_trades.csv")
    print(f"ROOT book built: {len(d_root)} trades, {d_root.module.nunique()} modules", flush=True)
    s_with = portfolio_stats(d_root)
    s_wo = portfolio_stats(d_root[d_root.module != DROP].reset_index(drop=True))
    print("ROOT WITH    : " + fmt(s_with), flush=True)
    print("ROOT WITHOUT : " + fmt(s_wo), flush=True)
    rec_root = reconcile("ROOT", s_with)
    results["ROOT"] = {"with": s_with, "without": s_wo, "reconcile": rec_root}

    print("\n=== DEEP 2000/11-2026: repointing pbf at Dukascopy data, rebuilding ...", flush=True)
    pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
    d_deep = build_book(ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv")
    print(f"DEEP book built: {len(d_deep)} trades, {d_deep.module.nunique()} modules", flush=True)
    s_with = portfolio_stats(d_deep)
    s_wo = portfolio_stats(d_deep[d_deep.module != DROP].reset_index(drop=True))
    print("DEEP WITH    : " + fmt(s_with), flush=True)
    print("DEEP WITHOUT : " + fmt(s_wo), flush=True)
    rec_deep = reconcile("DEEP", s_with)
    results["DEEP"] = {"with": s_with, "without": s_wo, "reconcile": rec_deep}

    print("\nJSON_RESULTS " + json.dumps(results), flush=True)


if __name__ == "__main__":
    main()
