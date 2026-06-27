"""
Squeeze — stage 2: redundancy/correlation vs the live book + portfolio impact.
Run AFTER squeeze_research.py (reads squeeze_pooled.csv to pick the config).

Mirrors the ORB validation gates (research/github_hunt): a thin edge only earns a
slot if it is genuinely ADDITIVE (low/negative monthly-R correlation with the book)
and improves portfolio drawdown — not just adds R. Research only; live book untouched.

Usage:
    python research/squeeze/squeeze_portfolio_impact.py                # auto-pick best surviving pooled config
    python research/squeeze/squeeze_portfolio_impact.py 1.5 1.0 3 48   # kc stop rr hold (override)
"""

import sys
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import portfolio_backtest_full as pbf  # noqa: E402
from src.strategy.module_meta import MODULE_RISK_PCT  # noqa: E402
import research.squeeze.squeeze_research as sq  # noqa: E402

OUT = ROOT / "research" / "squeeze"
BASE_CAP = 3000
BASE_RISK = 1.0


def squeeze_trades(kc, stop, rr, hold):
    frames = []
    for symbol in sq.SYMBOLS:
        df = sq.add_squeeze(sq.load_h1(symbol))
        t = sq.run_config(df, symbol, kc, stop, rr, hold)
        if t is not None:
            t["module"] = "SQUEEZE"
            frames.append(t)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def monthly_r(trades):
    t = trades.dropna(subset=["r_net"]).copy()
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    return t.set_index("exit_dt")["r_net"].resample("ME").sum()


def book_stats(trades_df):
    eq = pbf.portfolio_equity(trades_df, BASE_CAP, BASE_RISK)
    st = pbf.compute_stats(trades_df, eq, BASE_CAP)
    rdd = st["total_return_pct"] / abs(st["max_dd_pct"]) if st["max_dd_pct"] < 0 else float("inf")
    return st, rdd


def main():
    # pick config
    if len(sys.argv) >= 5:
        kc, stop, rr, hold = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
    else:
        pool = pd.read_csv(OUT / "squeeze_pooled.csv")
        surv = pool[pool["surv"] == True]  # noqa: E712
        pick = (surv if len(surv) else pool).sort_values("fw", ascending=False).iloc[0]
        kc, stop, rr, hold = float(pick["kc"]), float(pick["stop"]), float(pick["rr"]), int(pick["hold"])
    print(f"Config: kc{kc} stop{stop} RR{rr} hold{hold}")

    sqz = squeeze_trades(kc, stop, rr, hold)
    if sqz.empty:
        print("No squeeze trades for this config.")
        return
    print(f"Squeeze trades (pooled): n={len(sqz)}  avgR={sqz['r_net'].mean():.3f}  "
          f"sumR={sqz['r_net'].sum():.1f}  win={ (sqz['r_net']>0).mean()*100:.1f}%")

    # ── live book ──
    book = pd.read_csv(ROOT / "portfolio_trades.csv")
    book["entry_dt"] = pd.to_datetime(book["entry_dt"]); book["exit_dt"] = pd.to_datetime(book["exit_dt"])
    book["risk_pct"] = book["module"].map(MODULE_RISK_PCT).fillna(BASE_RISK)

    # ── Gate: redundancy / correlation (monthly R, overlapping months) ──
    mb = monthly_r(book)
    ms = monthly_r(sqz)
    j = pd.concat([mb.rename("book"), ms.rename("sqz")], axis=1).dropna()
    corr = float(j["book"].corr(j["sqz"])) if len(j) > 6 else float("nan")
    print(f"\nGate — redundancy: monthly-R corr(squeeze, whole book) = {corr:+.3f}  "
          f"(overlapping months={len(j)})  [<0 = additive diversifier; ~1 = redundant]")

    # ── Gate: portfolio impact at a few small risk levels ──
    base_st, base_rdd = book_stats(book.copy())
    print(f"\nBaseline book: N={base_st['trades']}  PF={base_st['profit_factor']:.2f}  "
          f"SumR={base_st['sum_r']:.0f}  MaxDD={base_st['max_dd_pct']:.1f}%  Ret/DD={base_rdd:.0f}")
    print("\nGate — portfolio impact (squeeze added at risk%):")
    print(f"{'risk%':>6} {'N':>7} {'PF':>6} {'SumR':>7} {'MaxDD%':>8} {'Ret/DD':>7}")
    rows = []
    for rp in [0.10, 0.25, 0.50]:
        s = sqz.copy(); s["risk_pct"] = rp
        combined = pd.concat([book, s], ignore_index=True)
        st, rdd = book_stats(combined)
        rows.append((rp, st["trades"], st["profit_factor"], st["sum_r"], st["max_dd_pct"], rdd))
        print(f"{rp:>6.2f} {st['trades']:>7d} {st['profit_factor']:>6.2f} {st['sum_r']:>7.0f} "
              f"{st['max_dd_pct']:>8.1f} {rdd:>7.0f}")

    pd.DataFrame(rows, columns=["risk_pct", "N", "PF", "SumR", "MaxDD_pct", "RetDD"]).to_csv(
        OUT / "squeeze_portfolio_impact.csv", index=False)
    print("\nVERDICT GUIDE: additive (corr<0) + MaxDD improves as risk rises + Ret/DD up = real")
    print("diversifier (like ORB). If corr~1 or MaxDD worsens, it's leverage/redundant -> reject.")


if __name__ == "__main__":
    main()
