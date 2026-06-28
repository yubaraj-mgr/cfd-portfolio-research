"""
nonmomentum_edge_hunt.py — hunt for a GENUINELY DIFFERENT edge (not a momentum costume).

The book is ~95% momentum (PORTFOLIO_EDGE_STRUCTURE.md), so a real diversifier must be a
DIFFERENT MECHANISM with a different failure mode. This scans two non-momentum families on
the book's own deep-history assets, with every hard-won gate from the start:

  MEAN-REVERSION (fade extremes, via parity-validated fast_sim): rsi / zscore / bollinger fades.
  CALENDAR (a different data axis — time, not price): day-of-week hold, turn-of-month, overnight.

Gates: drought-positive (2013-17) AND |corr-to-book|<0.30 (must be uncorrelated — a momentum
costume fails here automatically) AND survives realistic cost AND n>=threshold AND DSR>0.

Research only. Uses research/dukascopy/data (book assets, deep history incl. the drought).
"""
import pathlib, sys
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.research.psr import per_trade_sharpe, skew_kurt, deflated_sharpe_from_moments
import importlib.util
s = importlib.util.spec_from_file_location("dh", ROOT / "research/dukascopy/drought_hunt_helpers.py")
H = importlib.util.module_from_spec(s); s.loader.exec_module(H)

DATA = ROOT / "research/dukascopy/data"
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
ASSETS = ["EURUSD.a", "USDCHF.a", "GBPJPY.a", "AUDJPY.a", "XAUUSD.a", "US500.a", "USTEC.a"]
# realistic round-trip spread (price) per asset for honest costing
SPREAD = {"EURUSD.a": 0.00008, "USDCHF.a": 0.00010, "GBPJPY.a": 0.020, "AUDJPY.a": 0.015,
          "XAUUSD.a": 0.30, "US500.a": 0.50, "USTEC.a": 1.50}


def load(sym):
    df = H.load_h1(sym)
    df["mean20"] = df["close"].rolling(20).mean()
    df["sd20"] = df["close"].rolling(20).std()
    df["z"] = (df["close"] - df["mean20"]) / df["sd20"]
    return df


def monthly_r(t):
    t = t.dropna(subset=["r_net"]).copy(); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
    return t.set_index("exit_dt")["r_net"].resample("ME").sum()


book = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv")
book["exit_dt"] = pd.to_datetime(book["exit_dt"]); bm = monthly_r(book)
rows = []


def score(t, asset, mech, label, spr_r_per_trade):
    """t has columns r (gross R), entry_dt, exit_dt. Apply cost, gate, record."""
    if len(t) < 30:
        return
    t = t.copy(); t["r_net"] = t["r"] - spr_r_per_trade
    dr = t[(t.exit_dt >= D0) & (t.exit_dt < D1)]["r_net"]
    sk, ku = skew_kurt(t["r_net"].values); shp = per_trade_sharpe(t["r_net"].values)
    j = pd.concat([bm.rename("b"), monthly_r(t).rename("c")], axis=1).dropna()
    corr = float(j["b"].corr(j["c"])) if len(j) > 6 else np.nan
    rows.append(dict(asset=asset, mech=mech, cfg=label, n=len(t),
                     win=float((t["r_net"] > 0).mean() * 100), full=float(t["r_net"].sum()),
                     droughtN=len(dr), drought=float(dr.sum()) if len(dr) else 0.0,
                     corr=corr, sharpe=shp, skew=sk, kurt=ku))


for sym in ASSETS:
    df = load(sym); spr = SPREAD[sym]
    o, h, l, c, atr, dt = (df["open"].values, df["high"].values, df["low"].values,
                           df["close"].values, df["atr14"].values, df["dt"].values)
    # ---- MEAN-REVERSION (fade extremes) via fast_sim ----
    mr_sigs = {
        "rsi_fade_L": ((df["rsi14"] < 25), +1), "rsi_fade_S": ((df["rsi14"] > 75), -1),
        "z_fade_L": ((df["z"] < -2.0), +1),    "z_fade_S": ((df["z"] > 2.0), -1),
        "bb_fade_L": ((df["close"] < df["mean20"] - 2 * df["sd20"]), +1),
        "bb_fade_S": ((df["close"] > df["mean20"] + 2 * df["sd20"]), -1),
    }
    for nm, (mask, side) in mr_sigs.items():
        m = mask.fillna(False).values
        for k in [1.0, 2.0]:
            for rr in [1.0, 1.5]:               # MR takes profit FAST (low RR) — different from momentum's high RR
                for hold in [24, 48]:
                    tr = H.fast_sim(o, h, l, c, atr, m, dt, side, k, rr, hold, sym, nm)
                    if len(tr) < 30:
                        continue
                    t = pd.DataFrame(tr); t["entry_dt"] = pd.to_datetime(t["entry_dt"]); t["exit_dt"] = pd.to_datetime(t["exit_dt"])
                    med_stop = np.median(t["stop_dist"].values)
                    score(t, sym, "MEAN-REV", f"{nm}_k{k}_rr{rr}_h{hold}", spr / med_stop if med_stop else 0.1)

    # ---- CALENDAR: overnight & day-of-week (daily close-to-close holds, risk = 1xATR) ----
    d = df.set_index("dt")
    daily = d["close"].resample("1D").last().dropna()
    datr = (d["atr14"].resample("1D").last().dropna())
    dd = pd.DataFrame({"close": daily}).join(datr.rename("atr")).dropna()
    dd["ret"] = dd["close"].diff().shift(-1)        # next-day move (close to next close)
    dd["dow"] = dd.index.dayofweek
    dd["dom"] = dd.index.day
    spr_cal = spr  # one-way spread in price for a daily hold
    for side, sgn in [("L", +1), ("S", -1)]:
        # day-of-week: hold next day, risk=1xATR
        for dw, dwn in [(0, "Mon"), (1, "Tue"), (2, "Wed"), (3, "Thu"), (4, "Fri")]:
            sub = dd[dd.dow == dw].dropna(subset=["ret", "atr"])
            if len(sub) < 30:
                continue
            r = sgn * sub["ret"].values / sub["atr"].values
            r = r - spr_cal / sub["atr"].values     # cost
            t = pd.DataFrame({"r": r + spr_cal / sub["atr"].values, "entry_dt": sub.index,
                              "exit_dt": sub.index + pd.Timedelta(days=1)})
            score(t, sym, "CALENDAR", f"dow_{dwn}_{side}", spr_cal / np.median(sub["atr"].values))
        # turn-of-month: hold next day when in [last 2 .. first 3] of month
        tom = dd[(dd.dom <= 3) | (dd.dom >= 27)].dropna(subset=["ret", "atr"])
        if len(tom) >= 30:
            t = pd.DataFrame({"r": sgn * tom["ret"].values / tom["atr"].values, "entry_dt": tom.index,
                              "exit_dt": tom.index + pd.Timedelta(days=1)})
            score(t, sym, "CALENDAR", f"turn_of_month_{side}", spr_cal / np.median(tom["atr"].values))
    print(f"  scanned {sym}", flush=True)

res = pd.DataFrame(rows)
nt = len(res); srstd = float(res["sharpe"].dropna().std(ddof=1)) if nt > 1 else 0.0
res["dsr"] = res.apply(lambda r: deflated_sharpe_from_moments(r["sharpe"], r["n"], r["skew"], r["kurt"], nt, srstd)[0], axis=1)
g = (res.drought > 0) & (res.full > 0) & (res["corr"].abs() < 0.30) & (res.n >= 40) & (res.droughtN >= 15) & (res.dsr > 0)
res["survivor"] = g
res = res.sort_values("drought", ascending=False)
res.round(3).to_csv(ROOT / "research/nonmomentum_edge_results.csv", index=False)

print("\n" + "=" * 100)
print(f"NON-MOMENTUM EDGE HUNT — {nt} configs (MR + calendar), real cost, gated")
print("=" * 100)
print(f"  drought+ : {int((res.drought>0).sum())} | +full+ : {int(((res.drought>0)&(res.full>0)).sum())} | "
      f"+uncorrelated(<0.3) : {int(((res.drought>0)&(res.full>0)&(res['corr'].abs()<0.3)).sum())} | "
      f"SURVIVORS : {int(res.survivor.sum())}")
cols = ["asset", "mech", "cfg", "n", "win", "full", "droughtN", "drought", "corr", "dsr"]
print("\n--- TOP 15 by drought (real cost) ---")
print(res[cols].head(15).round(2).to_string(index=False))
surv = res[res.survivor]
print(f"\n--- SURVIVORS ({len(surv)}) — drought+ AND full+ AND uncorrelated AND DSR>0 ---")
print(surv[cols].round(2).to_string(index=False) if len(surv) else "  NONE.")
print(f"\nwrote nonmomentum_edge_results.csv")
