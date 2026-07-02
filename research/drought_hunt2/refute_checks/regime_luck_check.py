"""Refuter check: regime-luck + multiple testing for BRENT_WTI_RV_MR.
Recomputes from the hunter's trades CSV (does not modify it). ASCII only."""
import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[3]
t = pd.read_csv(ROOT / "research/drought_hunt2/trades_BRENT_WTI_RV_MR.csv",
                parse_dates=["dt_entry", "dt_exit"])
r = t["r_net"]

print("n =", len(t), " sumR = %.1f" % r.sum(), " win%% = %.1f" % ((r > 0).mean() * 100))
print("mean/trade = %.3f  std = %.3f  t-stat = %.2f" % (
    r.mean(), r.std(), r.mean() / (r.std() / np.sqrt(len(r)))))

print("\nYEARLY net R (by exit year):")
yr = t.groupby(t.dt_exit.dt.year)["r_net"].agg(["sum", "count"]).round(1)
print(yr.to_string())
pos_years = (yr["sum"] > 0).sum()
print("positive years: %d / %d" % (pos_years, len(yr)))
print("best year share of total: %.0f%%" % (100 * yr["sum"].max() / r.sum()))

# claimed windows
def s(m):
    return r[m].sum()
dr = (t.dt_exit >= "2013-01-01") & (t.dt_exit < "2018-01-01")
mo = t.dt_exit >= "2018-01-01"
ch = (t.dt_exit >= "2011-01-01") & (t.dt_exit < "2013-01-01")
print("\ndrought 2013-17: %+.1fR (claimed +19.6)" % s(dr))
print("modern 2018+  : %+.1fR (claimed +38.1)" % s(mo))
print("chop 2011-12  : %+.1fR (claimed +10.5; data starts %s)" % (s(ch), t.dt_entry.min().date()))
print("drought share of full: %.0f%%" % (100 * s(dr) / r.sum()))

# forward blocks (3 equal date blocks, as hunter did)
lo, hi = t.dt_exit.min(), t.dt_exit.max()
edges = pd.date_range(lo, hi, periods=4)
for j in range(3):
    m = (t.dt_exit >= edges[j]) & (t.dt_exit <= edges[j + 1])
    print("B%d %s..%s: %+.1fR (n=%d)" % (j + 1, edges[j].date(), edges[j + 1].date(),
                                          r[m].sum(), m.sum()))

# stricter: 5 blocks + worst rolling 24-month window
edges5 = pd.date_range(lo, hi, periods=6)
b5 = []
for j in range(5):
    m = (t.dt_exit >= edges5[j]) & (t.dt_exit <= edges5[j + 1])
    b5.append(r[m].sum())
print("5-block split: " + "  ".join("%+.1f" % x for x in b5))
mr = pd.Series(r.values, index=t.dt_exit).resample("ME").sum()
roll24 = mr.rolling(24).sum()
print("worst rolling 24m: %+.1fR ending %s" % (roll24.min(), roll24.idxmin().date()))
eq = mr.cumsum()
dd = eq - eq.cummax()
print("max monthly-R drawdown: %+.1fR at %s" % (dd.min(), dd.idxmin().date()))

# corr to honest deep book, monthly R
book = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv",
                   parse_dates=["exit_dt"])
bm = book.set_index("exit_dt")["r_net"].resample("ME").sum()
j = pd.concat([bm.rename("book"), mr.rename("edge")], axis=1).dropna()
print("\ncorr monthly R vs honest book: %+.3f (n_months=%d, claimed +0.02)"
      % (j["book"].corr(j["edge"]), len(j)))
# drought-only corr (does it hedge when it matters?)
jd = j[(j.index >= "2013-01-01") & (j.index < "2018-01-01")]
print("corr drought months only: %+.3f (n=%d)" % (jd["book"].corr(jd["edge"]), len(jd)))

# momentum-costume check: corr of monthly R to WTI monthly return (directional exposure)
wti = pd.read_csv(ROOT / "research/diversifier/commodity_deep_data/WTI_Daily.csv")
wti["dt"] = pd.to_datetime(wti["DATE"] + " " + wti["TIME"], format="%Y.%m.%d %H:%M:%S")
wret = wti.set_index("dt")["CLOSE"].astype(float).resample("ME").last().pct_change()
j2 = pd.concat([wret.rename("wti"), mr.rename("edge")], axis=1).dropna()
print("corr monthly R vs WTI monthly return: %+.3f" % (j2["wti"].corr(j2["edge"])))

# rough multiple-testing deflation: 30 family trials, correlated grid
t_stat = r.mean() / (r.std() / np.sqrt(len(r)))
from scipy import stats as st
p1 = 1 - st.norm.cdf(t_stat)
print("\nnaive one-sided p: %.5f ; Bonferroni x30: %.4f ; x12 (prior screen only): %.4f"
      % (p1, min(p1 * 30, 1), min(p1 * 12, 1)))
