"""
new_portfolio_dollar_curve.py — the MAIN PORTFOLIO dollar curve.

Combines every trade-discrete sleeve into ONE $ equity curve via the pbf per-trade method
(fixed lot at entry, broker max-lot realism), on Dukascopy deep history (2000-2026):
    deep momentum/MR book + crude short + Friday-long + RV(USTEC-US500) + RV(XAU-WTI).
RV spreads are entry-z normalized (r_risk = r_std / (StopZ - |entry_z|)) so their spread-std
returns become real risk-R before they join the curve. Carry is a monthly-return overlay
(~0.30% notional, not trade-discrete) — reported in COMBINED_PORTFOLIO_REPORT.md, not here.

Run:  PYTHONUTF8=1 python research/new_portfolio_dollar_curve.py [initial_capital]
"""
import importlib.util, pathlib, sys, warnings
warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_RISK_PCT


def _imp(name, rel):
    s = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


pbf = _imp("pbf", "portfolio_backtest_full.py")
H = _imp("dh", "research/dukascopy/drought_hunt_helpers.py")
CMD = ROOT / "research/diversifier/commodity_deep_data"
COLS = ["symbol", "module", "entry_dt", "exit_dt", "r_net", "stop_dist", "risk_pct"]
INITIAL = float(sys.argv[1]) if len(sys.argv) > 1 else 12000.0


def bdaily(sym):
    return H.load_h1(sym).set_index("dt")["close"].resample("1D").last().dropna()


def cdaily(name):
    df = pd.read_csv(CMD / f"{name}_Daily.csv"); df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], errors="coerce")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["dt", "close"]).set_index("dt")["close"].sort_index()


def deep_book():
    b = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv", parse_dates=["entry_dt", "exit_dt"])
    b["risk_pct"] = b["module"].map(MODULE_RISK_PCT).fillna(1.0)
    return b[COLS]


def crude():
    w = pd.read_csv(CMD / "WTI_H1.csv"); w.columns = [c.strip("<>").lower() for c in w.columns]
    w["dt"] = pd.to_datetime(w["date"] + " " + w["time"], errors="coerce")
    for c in ["open", "high", "low", "close"]:
        w[c] = pd.to_numeric(w[c], errors="coerce")
    w = w.dropna(subset=["dt", "close"]).sort_values("dt").reset_index(drop=True)
    pc = w["close"].shift(1)
    w["tr"] = pd.concat([(w.high - w.low).abs(), (w.high - pc).abs(), (w.low - pc).abs()], axis=1).max(axis=1)
    w["atr14"] = w["tr"].rolling(14, min_periods=14).mean(); w["dlo55"] = w["low"].rolling(55).min().shift(1)
    cr = pd.DataFrame(H.fast_sim(w.open.values, w.high.values, w.low.values, w.close.values, w.atr14.values,
                                 (w["close"] < w["dlo55"]).fillna(False).values, w.dt.values, -1, 2.0, 2.0, 0, "WTI", "S"))
    cr["entry_dt"] = pd.to_datetime(cr["entry_dt"]); cr["exit_dt"] = pd.to_datetime(cr["exit_dt"])
    cr["r_net"] = cr["r"] - 0.10 / cr["stop_dist"]; cr["risk_pct"] = 0.50
    cr["symbol"] = "WTI"; cr["module"] = "WTI_Donchian55_Short"
    return cr[COLS]


def friday():
    def fri(sym, spr):
        d = H.load_h1(sym).set_index("dt")
        dd = pd.DataFrame({"close": d["close"].resample("1D").last(), "atr": d["atr14"].resample("1D").last()}).dropna()
        dd["ret"] = dd["close"].diff().shift(-1); dd = dd[dd.index.dayofweek == 4].dropna(subset=["ret", "atr"])
        return pd.DataFrame({"symbol": sym, "module": "EQ_Friday_Long", "entry_dt": dd.index,
                             "exit_dt": dd.index + pd.Timedelta(days=3),
                             "r_net": dd["ret"].values / dd["atr"].values - spr / dd["atr"].values,
                             "stop_dist": np.nan, "risk_pct": 0.25})
    return pd.concat([fri("US500.a", 0.5), fri("USTEC.a", 1.5)])[COLS]


def rv_trades(a, b, win, entry, stop, hold, cost, risk, mod, sym):
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var()
    sp = (df["a"] - beta * df["b"]); z = ((sp - sp.rolling(win).mean()) / sp.rolling(win).std())
    sd = sp.rolling(win).std(); idx = df.index
    spv, zv, sdv = sp.values, z.values, sd.values
    out = []; i = win + 1; n = len(spv); pos = None
    while i < n:
        if pos is None:
            if zv[i] >= entry: pos = (-1, i)
            elif zv[i] <= -entry: pos = (+1, i)
        else:
            side, ei = pos; zi = zv[i]; held = i - ei
            if (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= stop or (hold > 0 and held >= hold):
                r_std = (spv[i] - spv[ei]) * side / max(sdv[ei], 1e-9) - cost / max(sdv[ei], 1e-9)
                gap = max(stop - abs(zv[ei]), 0.25)        # entry-z risk normalization (clamped)
                out.append((sym, mod, idx[ei], idx[i], r_std / gap, np.nan, risk)); pos = None
        i += 1
    return pd.DataFrame(out, columns=COLS)


def stats(eq, initial):
    e = eq["equity"].values; pk = np.maximum.accumulate(e); dd = ((e - pk) / pk).min()
    yrs = (eq["exit_dt"].iloc[-1] - eq["exit_dt"].iloc[0]).days / 365.25
    m = (eq["exit_dt"] >= "2013-01-01") & (eq["exit_dt"] < "2018-01-01"); ed = eq.loc[m, "equity"].values
    ddq = ((ed - np.maximum.accumulate(ed)) / np.maximum.accumulate(ed)).min() if len(ed) > 2 else 0.0
    return e[-1], (e[-1] / initial) ** (1 / yrs) - 1, dd, ddq, yrs


def report(trades, initial, label):
    td = trades.dropna(subset=["entry_dt", "exit_dt"]).sort_values("exit_dt").reset_index(drop=True)
    fant = pbf.portfolio_equity(td, initial, 1.0); real = pbf.realistic_capped_equity(td, initial, 1.0)
    pf = td.r_net.clip(lower=0).sum() / abs(td.r_net.clip(upper=0).sum())
    print(f"\n=== {label} | ${initial:,.0f} start ===")
    print(f"  trades {len(td):,} | win {(td.r_net > 0).mean() * 100:.1f}% | PF {pf:.2f} | sumR {td.r_net.sum():+,.0f}R")
    ff, fc, fd, fdq, yrs = stats(fant, initial)
    print(f"  FANTASY  : ${ff:,.0f}  CAGR {fc * 100:.1f}%  maxDD {fd * 100:.1f}%  droughtDD {fdq * 100:.1f}%")
    if real is not None:
        rf, rc, rd, rdq, _ = stats(real, initial)
        print(f"  REALISTIC: ${rf:,.0f}  CAGR {rc * 100:.1f}%  maxDD {rd * 100:.1f}%  droughtDD {rdq * 100:.1f}%  <-- honest")
    print(f"  period {fant['exit_dt'].iloc[0].date()} -> {fant['exit_dt'].iloc[-1].date()} ({yrs:.1f} yrs)")


if __name__ == "__main__":
    book = deep_book()
    report(book, INITIAL, "OLD: momentum book only")
    new = pd.concat([book, crude(), friday(),
                     rv_trades(bdaily("USTEC.a"), bdaily("US500.a"), 20, 2.5, 3.5, 40, 2.0, 0.25, "RV_Spread_MR", "USTEC"),
                     rv_trades(bdaily("XAUUSD.a"), cdaily("WTI"), 20, 3.0, 3.5, 40, 0.50, 0.10, "RV_Spread_XAUWTI", "XAUUSD")],
                    ignore_index=True)
    report(new, INITIAL, "NEW MAIN PORTFOLIO: book + crude + Friday + RV(USTEC-US500) + RV(XAU-WTI)")
    print("\n  [carry sleeve = monthly-return overlay (~0.30% notional), not trade-discrete -> see COMBINED_PORTFOLIO_REPORT.md]")
