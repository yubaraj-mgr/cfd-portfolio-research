"""Deep-dive the BRENT-WTI 20d z>=2.0 candidate: yearly ledger, trade anatomy, sizing floor,
corr to owned RV sleeves, tail risk. ASCII only."""
import pathlib
import numpy as np
import pandas as pd
import importlib.util

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("crv", ROOT / "research/drought_hunt2/commodity_rv_hunt.py")
crv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(crv)

a, b = crv.cdaily("BRENT"), crv.cdaily("WTI")
t = crv.run_pair("BRENT", "WTI", a, b, 20, 2.0)
r = crv.netR(t, 1)
t = t.assign(r=r)

print("n =", len(t), " win% =", round((r > 0).mean() * 100, 1))
print("\nYEARLY net R (1x cost):")
yr = t.groupby(t.dt_exit.dt.year)["r"].agg(["sum", "count"]).round(1)
print(yr.to_string())

hold_n = (t.dt_exit - t.dt_entry).dt.days
print("\nhold nights: med", hold_n.median(), " p90", hold_n.quantile(.9), " max", hold_n.max())
print("worst 5 trades R:", r.nsmallest(5).round(2).tolist())
print("best 5 trades R:", r.nlargest(5).round(2).tolist())
print("total swap paid (R):", round((t.swp / t.risk).sum(), 2),
      " total bid/ask paid (R):", round((t.spr / t.risk).sum(), 2))

# beta + risk-unit stats for sizing (G6)
df = pd.concat([a.rename("a"), b.rename("b")], axis=1, sort=False).dropna()
beta = (df["a"].rolling(20).cov(df["b"]) / df["b"].rolling(20).var()).shift(1)
sp = df["a"] - beta * df["b"]
sd = sp.rolling(20).std().shift(1)
print("\nbeta: med", round(beta.median(), 2), " p10", round(beta.quantile(.1), 2),
      " p90", round(beta.quantile(.9), 2))
print("risk unit sd ($/unit-pair): med", round(sd.median(), 2), " p10",
      round(sd.quantile(.1), 2), " p90", round(sd.quantile(.9), 2), " recent(2024+):",
      round(sd[sd.index >= "2024-01-01"].median(), 2))

# G6 floor at $12K, risk 0.10% = $12 per trade (RV family convention)
risk_dollar = 12.0
med_sd = float(sd[sd.index >= "2024-01-01"].median())
units = risk_dollar / med_sd
print(f"\n$12K/0.10% sizing: {units:.1f} barrels per leg (min lot 1.0 = 1 bbl, step 1.0) -> floor OK,"
      f" granularity {100/units:.0f}% per step")
print(f"margin at 1:500: ~${units*75*2/500:.1f} for both legs -> trivial")

# corr to owned RV sleeves (same family): regenerate XAU-WTI z3.0 + USTEC-US500 z2.5 monthly R
def bdaily(sym):
    df = pd.read_csv(ROOT / f"research/dukascopy/data/{sym}_Daily.csv")
    df["dt"] = pd.to_datetime(df["DATE"] + " " + df["TIME"], format="%Y.%m.%d %H:%M:%S")
    return df.set_index("dt")["CLOSE"].astype(float).sort_index()

mine = pd.Series(t.r.values, index=t.dt_exit).resample("ME").sum()
for lab, (sa, sb, aa, bb, win, entry) in {
        "XAU-WTI(owned)": ("XAUUSD", "WTI", bdaily("XAUUSD.a"), crv.cdaily("WTI"), 20, 3.0),
        "USTEC-US500(owned)": ("USTEC", "US500", bdaily("USTEC.a"), bdaily("US500.a"), 20, 2.5)}.items():
    crv.META.setdefault("USTEC", dict(spread=2.0, swap_long=0.0, swap_short=0.0))
    crv.META.setdefault("US500", dict(spread=0.5, swap_long=0.0, swap_short=0.0))
    to = crv.run_pair(sa, sb, aa, bb, win, entry)
    ro = crv.netR(to, 1)
    om = pd.Series(ro.values, index=to.dt_exit).resample("ME").sum()
    j = pd.concat([mine.rename("x"), om.rename("y")], axis=1, sort=False).dropna()
    print(f"monthly-R corr to {lab}: {j['x'].corr(j['y']):+.2f} (n_months={len(j)})")

# spot-check one drought trade end-to-end
tt = t[(t.dt_exit >= "2014-01-01") & (t.dt_exit < "2014-06-01")].head(2)
print("\nspot-check trades:")
print(tt[["dt_entry", "dt_exit", "side", "move", "risk", "spr", "swp", "r"]].to_string(index=False))
