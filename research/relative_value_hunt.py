"""
relative_value_hunt.py — a genuinely NEW 6th mechanism: market-neutral SPREAD mean-reversion.
NOT momentum, NOT directional carry — trade the SPREAD between two cointegrated assets (long the
cheap leg / short the rich leg when the spread is stretched, collect the reversion). Uncorrelated
to a directional book BY CONSTRUCTION.

Pairs (data on hand): BRENT-WTI (oil quality spread, classic cointegration) and USTEC-US500
(Nasdaq vs S&P). Daily. Spread z-scored on a rolling window; fade |z|>entry, exit on reversion to 0
or timeout or a z-stop. Costs both legs. Gated: drought+, |corr-to-book|<0.3, survives cost, DSR.
Research only. -> relative_value_results.csv
"""
import sys, pathlib, importlib.util
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments
spec = importlib.util.spec_from_file_location("dl", ROOT / "research/dukascopy/drought_lib.py")
dl = importlib.util.module_from_spec(spec); spec.loader.exec_module(dl)
H = importlib.util.spec_from_file_location("dh", ROOT / "research/dukascopy/drought_hunt_helpers.py")
HH = importlib.util.module_from_spec(H); H.loader.exec_module(HH)

D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
CMD = ROOT / "research/diversifier/commodity_deep_data"


def cdaily(name):
    df = pd.read_csv(CMD / f"{name}_Daily.csv"); df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], errors="coerce"); df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["dt", "close"]).set_index("dt")["close"].sort_index()


def bdaily(sym):
    return HH.load_h1(sym).set_index("dt")["close"].resample("1D").last().dropna()


def spread_trades(a, b, lab, win, entry, stop, hold, cost):
    """a,b = price series. spread = a - hedge*b (rolling-beta). z-fade. returns trade R list."""
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = (df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var())
    sp = df["a"] - beta * df["b"]
    z = (sp - sp.rolling(win).mean()) / sp.rolling(win).std()
    sd = sp.rolling(win).std()
    trades = []
    i = win + 1; n = len(df); pos = None
    idx = df.index
    while i < n:
        if pos is None:
            if z.iloc[i] >= entry: pos = (-1, i)        # spread rich -> short spread
            elif z.iloc[i] <= -entry: pos = (+1, i)     # spread cheap -> long spread
        else:
            side, ei = pos
            zi = z.iloc[i]; held = i - ei
            exit_now = (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= stop or (hold > 0 and held >= hold)
            if exit_now:
                move = (sp.iloc[i] - sp.iloc[ei]) * side
                risk = max(sd.iloc[ei], 1e-9)
                r = move / risk - cost / risk            # cost = both-legs $ spread, in price units
                trades.append((idx[i], r))
                pos = None
        i += 1
    return pd.DataFrame(trades, columns=["exit_dt", "r"]) if trades else pd.DataFrame(columns=["exit_dt", "r"])


book = dl.load("DEEP"); bm = book.set_index("exit_dt")["r_net"].resample("ME").sum()
PAIRS = [("BRENT-WTI", cdaily("BRENT"), cdaily("WTI"), 0.10),       # ~$0.10 both-legs cost
         ("USTEC-US500", bdaily("USTEC.a"), bdaily("US500.a"), 2.0)]
rows = []
for lab, a, b, cost in PAIRS:
    for win in [20, 40, 60]:
        for entry in [1.5, 2.0, 2.5]:
            t = spread_trades(a, b, lab, win, entry, 3.5, 40, cost)
            if len(t) < 25: continue
            t["exit_dt"] = pd.to_datetime(t["exit_dt"])
            dr = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]["r"]
            mr = t.set_index("exit_dt")["r"].resample("ME").sum()
            j = pd.concat([bm.rename("x"), mr.rename("y")], axis=1).dropna()
            corr = float(j["x"].corr(j["y"])) if len(j) > 6 else np.nan
            sk, ku = skew_kurt(t["r"].values); shp = per_trade_sharpe(t["r"].values)
            rows.append(dict(pair=lab, win=win, entry=entry, n=len(t), win_pct=float((t.r > 0).mean()*100),
                             full=float(t.r.sum()), droughtN=len(dr), drought=float(dr.sum()) if len(dr) else 0.0,
                             corr=corr, sharpe=shp, skew=sk, kurt=ku))

res = pd.DataFrame(rows)
nt = len(res); srstd = float(res["sharpe"].dropna().std(ddof=1)) if nt > 1 else 0.0
res["dsr"] = res.apply(lambda r: deflated_sharpe_from_moments(r["sharpe"], r["n"], r["skew"], r["kurt"], nt, srstd)[0], axis=1)
res["survivor"] = (res.drought > 0) & (res.full > 0) & (res["corr"].abs() < 0.30) & (res.n >= 30) & (res.dsr > 0)
res = res.sort_values("full", ascending=False)
res.round(3).to_csv(ROOT / "research/relative_value_results.csv", index=False)
print("=" * 92); print(f"RELATIVE-VALUE (spread mean-reversion) — {nt} configs, market-neutral, cost-gated"); print("=" * 92)
cols = ["pair", "win", "entry", "n", "win_pct", "full", "droughtN", "drought", "corr", "dsr"]
print(res[cols].round(2).to_string(index=False))
print(f"\n  survivors (drought+ AND full+ AND uncorrelated AND DSR>0): {int(res.survivor.sum())}")
print(res[res.survivor][cols].round(2).to_string(index=False) if res.survivor.any() else "  NONE")
