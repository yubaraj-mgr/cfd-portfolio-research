"""
MAE / MFE per-trade excursion analysis  (item A1 of PLATFORM_ANALYTICS_REVIEW.md —
the Myfxbook idea; the one genuinely NEW capability from that study).

  MAE = Maximum Adverse Excursion  = worst the trade ran AGAINST us before it closed.
  MFE = Maximum Favourable Excursion = best the trade ran IN OUR FAVOUR before it closed.
Both measured in R (÷ stop distance), so -1.0R MAE = "touched the stop", +5R MFE =
"reached a 5R target". This validates stop & target placement per module EMPIRICALLY.

It is a DIAGNOSTIC, not an exit rule — so it does NOT violate the settled
`exit-rules-rejected` finding (trailing/BE kill the runners). It *quantifies* that
trade-off (how much heat winners take; how much profit timeouts give back) instead of
meddling with exits.

HOW IT STAYS FAITHFUL: it capture-wraps the source-of-truth `sim()` and measures the
excursion over the EXACT bars sim held the trade ([entry_i, entry_i+hold_h]) in the
EXACT frame sim used (H1 for most, M15 for ORB) — no re-implemented signals, no
re-loaded candles, no timeframe guessing. Touches NO live logic.

Run:  PYTHONUTF8=1 python mae_mfe.py
"""

import contextlib
import io
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf  # noqa: E402  (source of truth)

OUT_MD = ROOT / "outputs" / "mae_mfe_report.md"
OUT_CSV = ROOT / "outputs" / "mae_mfe_trades.csv"

_ROWS = []
_real_sim = pbf.sim


def excursion(highs, lows, entry_i, hold_h, entry_px, stop_dist, side):
    """(mae_R, mfe_R) over the bars [entry_i, entry_i+hold_h] (inclusive). Pure +
    testable — no engine state. mae_R<=0 (adverse), mfe_R>=0 (favourable)."""
    xi = min(int(entry_i) + int(hold_h or 0), len(highs) - 1)
    seg_hi = float(highs[int(entry_i):xi + 1].max())
    seg_lo = float(lows[int(entry_i):xi + 1].min())
    long = side in (1, "long")
    if long:
        return (seg_lo - entry_px) / stop_dist, (seg_hi - entry_px) / stop_dist
    return (entry_px - seg_hi) / stop_dist, (entry_px - seg_lo) / stop_dist


def _wrap(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
          one_per_day=False, allow_overlap=False):
    trades = _real_sim(h, signal, side, stop_fn, target_r, max_hold, symbol, module,
                       one_per_day, allow_overlap)
    highs = h["high"].to_numpy(dtype=float)
    lows = h["low"].to_numpy(dtype=float)
    for t in trades:
        mae, mfe = excursion(highs, lows, t["entry_i"], t["hold_h"],
                             t["entry_px"], t["stop_dist"], side)
        _ROWS.append(dict(symbol=symbol, module=module,
                          side="long" if side == 1 else "short",
                          r=t["r"], reason=t["reason"], hold_h=t["hold_h"],
                          mae_R=mae, mfe_R=mfe))
    return trades


def collect():
    """Run the canonical book with sim wrapped, return the per-trade MAE/MFE frame."""
    _ROWS.clear()
    pbf.sim = _wrap
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            pbf.main()       # builds the whole book; writes identical CSVs (safe)
    finally:
        pbf.sim = _real_sim
    return pd.DataFrame(_ROWS)


def _md_table(df):
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for _, row in df.iterrows():
        out.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in row.values) + " |")
    return "\n".join(out)


def _q(s, p):
    return float(np.percentile(s, p)) if len(s) else float("nan")


def analyse(df):
    win = df[df["r"] > 0]
    loss = df[df["r"] < 0]
    tmo = df[df["reason"] == "TIMEOUT"]
    e_ratio = (df["mfe_R"].mean() / -df["mae_R"].mean()) if df["mae_R"].mean() < 0 else float("nan")

    head = {
        "trades": len(df),
        "e_ratio": e_ratio,                                   # mean MFE / mean |MAE|; >1 = good entries
        "winner_MAE_median": _q(win["mae_R"], 50),            # heat winners take (closer to -1 = tighter)
        "winner_MAE_p10": _q(win["mae_R"], 10),               # the 10% worst-heat winners
        "loser_MFE_median": _q(loss["mfe_R"], 50),            # how far losers were up before dying
        "loser_MFE_p90": _q(loss["mfe_R"], 90),
        "timeout_MFE_median": _q(tmo["mfe_R"], 50),           # profit left on the table by timeouts
        "winners_dip_past_0p75R_pct": float((win["mae_R"] <= -0.75).mean() * 100) if len(win) else float("nan"),
        "losers_up_past_1R_pct": float((loss["mfe_R"] >= 1.0).mean() * 100) if len(loss) else float("nan"),
    }

    rows = []
    for mod, g in df.groupby("module"):
        w, l = g[g["r"] > 0], g[g["r"] < 0]
        tm = g[g["reason"] == "TIMEOUT"]
        er = (g["mfe_R"].mean() / -g["mae_R"].mean()) if g["mae_R"].mean() < 0 else float("nan")
        rows.append({
            "Module": mod, "N": len(g),
            "Win%": round(float((g["r"] > 0).mean() * 100), 1),
            "winMAE_med": round(_q(w["mae_R"], 50), 2),
            "lossMFE_med": round(_q(l["mfe_R"], 50), 2),
            "timeoutMFE_med": round(_q(tm["mfe_R"], 50), 2) if len(tm) else np.nan,
            "eRatio": round(er, 2),
        })
    per_mod = pd.DataFrame(rows).sort_values("N", ascending=False).reset_index(drop=True)
    return head, per_mod


def render(df):
    h, per_mod = analyse(df)
    L = ["# MAE / MFE Excursion Analysis (auto-generated)\n"]
    L.append("_How far trades run against us (MAE) and in our favour (MFE) before they close, in R. "
             "Diagnostic only — validates stops/targets, does NOT change any exit rule._\n")
    L.append(f"**Trades:** {h['trades']}  |  **e-ratio (mean MFE / mean |MAE|):** {h['e_ratio']:.2f}  "
             f"_(>1 = trades move our way more than against — good entries)_\n")

    L.append("## What it says (portfolio)\n")
    L.append(f"- **Stops:** winners' MAE median **{h['winner_MAE_median']:.2f}R** "
             f"(p10 {h['winner_MAE_p10']:.2f}R); **{h['winners_dip_past_0p75R_pct']:.0f}%** of winners "
             f"dipped past −0.75R before winning. Closer to −1 ⇒ the stop sits in noise and is *necessary*; "
             f"well above −1 ⇒ there may be slack.")
    L.append(f"- **Profit-take temptation:** losers' MFE median **{h['loser_MFE_median']:.2f}R** "
             f"(p90 {h['loser_MFE_p90']:.2f}R); **{h['losers_up_past_1R_pct']:.0f}%** of losers were up "
             f"≥ +1R before dying. This is exactly the heat that tempts break-even/trailing stops — and "
             f"the number that the `exit-rules-rejected` study already proved is NOT worth harvesting.")
    L.append(f"- **Money left on the table:** timeouts' MFE median **{h['timeout_MFE_median']:.2f}R** — "
             f"how far time-exit trades were up at their best. High here is the runner give-back; trailing "
             f"would capture some of it but (per the study) at the cost of the 1:7 tail.\n")

    L.append("## Per-module (winMAE_med = heat winners take; lossMFE_med = how far losers got first; "
             "timeoutMFE_med = give-back; eRatio>1 = good entries)\n")
    L.append(_md_table(per_mod) + "\n")
    return "\n".join(L), h, per_mod


def main():
    df = collect()
    if df.empty:
        print("No trades captured — check portfolio_backtest_full.main() ran.")
        sys.exit(2)
    md, h, per_mod = render(df)
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(md, encoding="utf-8")
    df.to_csv(OUT_CSV, index=False)

    print("MAE / MFE EXCURSION ANALYSIS (capture-wrapped from the source-of-truth engine)")
    print(f"  trades={h['trades']}  e-ratio={h['e_ratio']:.2f}  (mean MFE / mean |MAE|)")
    print(f"  winners' MAE median  = {h['winner_MAE_median']:.2f}R  "
          f"({h['winners_dip_past_0p75R_pct']:.0f}% dipped past -0.75R)")
    print(f"  losers'  MFE median  = {h['loser_MFE_median']:.2f}R  "
          f"({h['losers_up_past_1R_pct']:.0f}% were up >= +1R first)")
    print(f"  timeouts' MFE median = {h['timeout_MFE_median']:.2f}R  (runner give-back)")
    print(f"Saved → {OUT_MD}")
    print(f"Saved → {OUT_CSV}")


if __name__ == "__main__":
    main()
