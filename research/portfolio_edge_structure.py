"""
portfolio_edge_structure.py — classify the live book by UNDERLYING EDGE (not name/asset)
and quantify edge-concentration vs the 2013-2017 drought.

The point: the book has 21 modules but only ~3 underlying edges, and ONE of them (momentum)
is ~95% of the engine. That single-edge concentration is WHY a momentum-hostile regime
(2013-2017) droughts the whole book at once — they're the same bet in different costumes.

Run: python research/portfolio_edge_structure.py   (uses the DEEP book, which has the drought)
"""
import pathlib
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")

# Each module mapped to (EDGE family, sub-recipe). EDGE = what actually makes it money.
EDGE = {
    # MOMENTUM — "price that's moving keeps moving" (trend-continuation + breakout, both sides)
    "AUDJPY_Long":            ("MOMENTUM", "trend-follow long (JPY)"),
    "GBPJPY_Long":            ("MOMENTUM", "trend-follow long (JPY)"),
    "USDJPY_Long":            ("MOMENTUM", "trend-follow long (JPY)"),
    "AUDJPY_Short":           ("MOMENTUM", "trend-follow short (JPY)"),
    "USDJPY_Short":           ("MOMENTUM", "trend-follow short (JPY)"),
    "USTEC_D1EMA50_Reclaim":  ("MOMENTUM", "dip-buy in uptrend (EMA reclaim)"),
    "XAUUSD_EMA20_Reclaim":   ("MOMENTUM", "dip-buy in uptrend (EMA reclaim)"),
    "BTC_EMA50_Long":         ("MOMENTUM", "dip-buy in uptrend (EMA reclaim)"),
    "USTEC_ORB_Long":         ("MOMENTUM", "range/vol breakout (ORB)"),
    "US500_ORB_Long":         ("MOMENTUM", "range/vol breakout (ORB)"),
    "XAUUSD_InsideBreakout":  ("MOMENTUM", "range/vol breakout (inside-day)"),
    "BTC_Momentum_Long":      ("MOMENTUM", "range/vol breakout (D1 surge)"),
    "USTEC_NR7_Short":        ("MOMENTUM", "vol breakout short (NR7)"),
    "US500_NR7_Short":        ("MOMENTUM", "vol breakout short (NR7)"),
    "BTC_D1Bear_Short":       ("MOMENTUM", "breakdown short (D1 bear)"),
    # MEAN-REVERSION — "stretched price snaps back" (the genuine anti-momentum edge)
    "EURUSD_MR_DipFade_Long":      ("MEAN-REVERSION", "fade the dip"),
    "USDJPY_MR_DipFade_Long":      ("MEAN-REVERSION", "fade the dip"),
    "USDCHF_MR_StretchFade_Short": ("MEAN-REVERSION", "fade the stretch"),
    "EURUSD_FailedNR7_Short":      ("MEAN-REVERSION", "fade failed breakout"),
    # SWEEP / REVERSAL — "stop-run then reverse"
    "US500_PDL_Sweep":        ("SWEEP/REVERSAL", "sweep prior-low then reclaim"),
    "BTC_PDL_Sweep_Long":     ("SWEEP/REVERSAL", "sweep prior-low then reclaim"),
    # (commodity-crash short = WTI_Donchian55_Short is a SEPARATE 2nd edge, added 2026-06-28,
    #  not in the 21-module book backtest — it trades a different instrument/feed)
}


def main():
    t = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv")
    t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    t["edge"] = t.module.map(lambda m: EDGE.get(m, ("?", "?"))[0])
    dr = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]

    print("=" * 80); print("LIVE BOOK BY UNDERLYING EDGE (the diversification reality check)"); print("=" * 80)
    print(f"{'edge family':18}{'#mods':>6}{'%mods':>7}{'#trades':>9}{'%trd':>6}{'fullSumR':>10}{'%P&L':>6}{'DROUGHT':>9}")
    tot_r = t.r_net.sum()
    for e in ["MOMENTUM", "MEAN-REVERSION", "SWEEP/REVERSAL"]:
        mods = [m for m, (ee, _) in EDGE.items() if ee == e]
        tr = t[t.edge == e]; drr = dr[dr.edge == e]
        print(f"{e:18}{len(mods):>6}{len(mods)/len(EDGE)*100:>6.0f}%{len(tr):>9}"
              f"{len(tr)/len(t)*100:>5.0f}%{tr.r_net.sum():>+10.0f}{tr.r_net.sum()/tot_r*100:>5.0f}%{drr.r_net.sum():>+9.1f}")
    print("-" * 80)
    print(f"{'TOTAL':18}{len(EDGE):>6}{100:>6}%{len(t):>9}{100:>5}%{tot_r:>+10.0f}{100:>5}%{dr.r_net.sum():>+9.1f}")

    print("\nMOMENTUM sub-recipes (the 'same edge, different costume' breakdown):")
    sub = {}
    for m, (e, s) in EDGE.items():
        if e == "MOMENTUM":
            sub.setdefault(s, []).append(m.split("_")[0])
    for s, ms in sub.items():
        print(f"   {s:34} x{len(ms):<2} ({', '.join(ms)})")
    print("\nVERDICT: ~3 edges, not 21 strategies. Momentum ~95% of P&L and ~96% of the drought bleed.")
    print("Instrument-diversified, NOT edge-diversified -> one regime kills the whole book together.")


if __name__ == "__main__":
    main()
