"""
PORTFOLIO-IMPACT TEST — does adding ORB-long (USTEC + US500) help the whole book?

Rebuilds the EXACT current Book-C portfolio (same 13 build calls as main()), then adds the
validated ORB-long indices modules (16:00 OR window, breakout 17:00-21:00, RR5, 1.25xATR,
one-per-day) at small risk, and runs the WHOLE book through the real engine
(apply_costs -> portfolio_equity -> compute_stats). Compares baseline vs +ORB.

The key question (given ORB is NEGATIVELY correlated with the book): does it CUT drawdown?
Research only. Nothing is added to the live portfolio.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
import pandas as pd
import portfolio_backtest_full as pbf
from src.data.indicators import atr
from src.strategy.module_meta import MODULE_RISK_PCT
from config import CANDLE_2018

BASE_CAP = 3000.0


def build_baseline():
    t = []
    t += pbf.audjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.audjpy_short(allow_overlap=True, use_filter=False)
    t += pbf.gbpjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.usdjpy_long(allow_overlap=True, use_filter=False)
    t += pbf.usdjpy_short(allow_overlap=True, use_filter=False)
    t += pbf.build_btc_trades(allow_overlap=True)
    t += pbf.build_ustec_trades()
    t += pbf.build_us500_trades()
    t += pbf.build_xauusd_trades()
    t += pbf.eurusd_failed_nr7_short()
    t += pbf.eurusd_mr_dipfade_long()
    t += pbf.usdjpy_mr_dipfade_long()
    t += pbf.usdchf_mr_stretch_short()
    return t


def build_orb(sym):
    h = pbf._read_csv(CANDLE_2018 / f"{sym}_M15.csv")
    h["atr14"] = atr(h, 14); h["date_"] = h["dt"].dt.date
    h["tod"] = h["dt"].dt.hour * 60 + h["dt"].dt.minute
    in_or = (h["tod"] >= 16 * 60) & (h["tod"] < 17 * 60)
    in_bo = (h["tod"] >= 17 * 60) & (h["tod"] < 21 * 60)
    orh = h[in_or].groupby("date_")["high"].max(); h["_orh"] = h["date_"].map(orh)
    sig = in_bo & h["_orh"].notna() & (h["close"] > h["_orh"])
    mod = f"{sym.split('.')[0]}_ORB_Long"
    return pbf.sim(h, sig, +1, lambda r: max(1.25 * float(r["atr14"]), 1e-6),
                   5.0, 20, sym, mod, one_per_day=True, allow_overlap=False)   # 5h hold (intraday)


def run(trades, extra_risk):
    df = pd.DataFrame(pbf.apply_costs([dict(x) for x in trades]))
    rmap = {**MODULE_RISK_PCT, **extra_risk}
    df["risk_pct"] = df["module"].map(rmap).fillna(1.0)
    eq = pbf.portfolio_equity(df, BASE_CAP, 1.0)
    return pbf.compute_stats(df, eq, BASE_CAP)


def row(name, s):
    retdd = s["sum_r"] / abs(s["max_dd_pct"]) if s["max_dd_pct"] else 0
    print(f"  {name:<22}{s['trades']:>7}{s['profit_factor']:>7.2f}{s['sum_r']:>9.0f}"
          f"{s['win_rate_pct']:>7.1f}%{s['max_dd_pct']:>9.1f}%{s['total_return_pct']:>11,.0f}%{retdd:>9.0f}")


print("building baseline book ...", flush=True)
base = build_baseline()
print("building ORB-long USTEC + US500 ...", flush=True)
orb = build_orb("USTEC.a") + build_orb("US500.a")
print(f"  ORB trades: {len(orb)}", flush=True)

print("\n" + "=" * 92)
print("  PORTFOLIO-IMPACT: baseline (Book C)  vs  + ORB-long indices")
print("=" * 92)
print(f"  {'scenario':<22}{'N':>7}{'PF':>7}{'SumR':>9}{'win%':>8}{'MaxDD%':>9}{'TotRet%':>11}{'Ret/DD':>9}")
print("  " + "-" * 88)
row("Baseline (Book C)", run(base, {}))
row("+ ORB @0.10%", run(base + orb, {"USTEC_ORB_Long": 0.10, "US500_ORB_Long": 0.10}))
row("+ ORB @0.25%", run(base + orb, {"USTEC_ORB_Long": 0.25, "US500_ORB_Long": 0.25}))
print("  " + "-" * 88)

# standalone ORB contribution
od = pd.DataFrame(pbf.apply_costs([dict(x) for x in orb]))
print(f"\n  ORB standalone: {len(od)} trades, SumR {od['r_net'].sum():.0f}, "
      f"avgR {od['r_net'].mean():.3f}, win {100*(od['r_net']>0).mean():.1f}%")
print("  Read: if MaxDD% IMPROVES (less negative) and Ret/DD RISES -> the negative correlation is")
print("        doing real work (diversifier). If SumR rises but DD worsens -> it's just more risk.")
