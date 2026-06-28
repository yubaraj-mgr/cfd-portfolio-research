"""
carry_sleeve_hunt.py — the theoretically-sound drought complement: CARRY.

Momentum starves in calm/low-vol range regimes (the 2013-2017 drought); CARRY *thrives* there
(it gets paid to wait). 2013-2017 was the famous golden era for carry. This tests, with REAL
interest-rate differentials from FRED, whether holding the positive-carry direction of the
classic carry pairs would have PAID during the drought — and how badly it unwinds in crashes
(where the momentum book + crude short hedge it).

Carry of LONG base/quote = base_rate - quote_rate (earn base, pay quote). Hold the positive-carry
side; daily total return = side*spot_return + |rate_diff|/100/365 (carry collected daily).
Also tests a VOL-GATED version (hold only when VIX calm) to dodge the risk-off carry unwinds.

Rates: FRED 3-month interbank (IR3TIB01..M156N), monthly -> ffill daily. Spot: deep Dukascopy FX.
Research only. -> carry_sleeve_results.csv
"""
import sys, pathlib
import numpy as np, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import fred
import importlib.util
spec = importlib.util.spec_from_file_location("dl", ROOT / "research/dukascopy/drought_lib.py")
dl = importlib.util.module_from_spec(spec); spec.loader.exec_module(dl)

DATA = ROOT / "research/dukascopy/data"
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")
RID = {"US": "IR3TIB01USM156N", "JP": "IR3TIB01JPM156N", "AU": "IR3TIB01AUM156N",
       "GB": "IR3TIB01GBM156N", "CH": "IR3TIB01CHM156N", "EU": "IR3TIB01EZM156N"}
# pair -> (base ccy, quote ccy)
PAIRS = {"AUDJPY.a": ("AU", "JP"), "GBPJPY.a": ("GB", "JP"), "USDCHF.a": ("US", "CH"), "EURUSD.a": ("EU", "US")}


def rate(ccy):
    obs = [(pd.Timestamp(d), v) for d, v in fred.observations(RID[ccy], start="2009-01-01", desc=False) if v is not None]
    return pd.Series(dict(obs)).sort_index()


def fx_daily(sym):
    df = pd.read_csv(DATA / f"{sym}_Daily.csv"); df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], errors="coerce")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["dt", "close"]).set_index("dt")["close"].sort_index()


rates = {c: rate(c) for c in RID}
vix = pd.read_csv(ROOT / "research/diversifier/fred_vix.csv", index_col=0, parse_dates=True).iloc[:, 0]
book = dl.load("DEEP"); bm = book.set_index("exit_dt")["r_net"].resample("ME").sum()


def sharpe(s):
    s = s.dropna()
    return s.mean() / s.std() * np.sqrt(252) if s.std() > 0 else 0.0


rows = []
basket = {}
for sym, (b, q) in PAIRS.items():
    px = fx_daily(sym)
    idx = px.index
    rd = (rates[b].reindex(idx.union(rates[b].index)).ffill().reindex(idx)
          - rates[q].reindex(idx.union(rates[q].index)).ffill().reindex(idx))   # base-quote rate diff %
    side = np.sign(rd).replace(0, 1)
    spot = px.pct_change()
    carry = rd.abs() / 100.0 / 365.0                       # daily carry collected (hold positive side)
    tot = side.shift(1) * spot + carry.shift(1)            # lag signals 1 day (no lookahead)
    vix_d = vix.reindex(idx.union(vix.index)).ffill().reindex(idx)
    gated = tot.where(vix_d.shift(1) < 20, 0.0)            # vol-gated: hold only when VIX<20 (calm)
    basket[sym] = tot
    for nm, s in [("pure carry", tot), ("vol-gated carry", gated)]:
        dr = s[(s.index >= D0) & (s.index < D1)]
        cr20 = s[(s.index >= "2020-01-01") & (s.index < "2020-07-01")]   # COVID risk-off (carry unwind test)
        cr22 = s[(s.index >= "2022-01-01") & (s.index < "2023-01-01")]
        mr = s.resample("ME").sum()
        j = pd.concat([bm.rename("b"), mr.rename("c")], axis=1).dropna()
        corr = float(j["b"].corr(j["c"])) if len(j) > 6 else np.nan
        rows.append(dict(pair=sym, variant=nm, ann_sharpe=sharpe(s), full_ret=float(s.sum()) * 100,
                         drought_ret=float(dr.sum()) * 100, covid=float(cr20.sum()) * 100,
                         y2022=float(cr22.sum()) * 100, corr=corr))

# equal-weight carry basket
bk = pd.concat(basket, axis=1).mean(axis=1)
bkg = bk.where(vix.reindex(bk.index.union(vix.index)).ffill().reindex(bk.index).shift(1) < 20, 0.0)
for nm, s in [("BASKET pure", bk), ("BASKET vol-gated", bkg)]:
    dr = s[(s.index >= D0) & (s.index < D1)]; mr = s.resample("ME").sum()
    j = pd.concat([bm.rename("b"), mr.rename("c")], axis=1).dropna(); corr = float(j["b"].corr(j["c"]))
    rows.append(dict(pair="CARRY-BASKET", variant=nm, ann_sharpe=sharpe(s), full_ret=float(s.sum()) * 100,
                     drought_ret=float(dr.sum()) * 100,
                     covid=float(s[(s.index >= "2020-01-01") & (s.index < "2020-07-01")].sum()) * 100,
                     y2022=float(s[(s.index >= "2022-01-01") & (s.index < "2023-01-01")].sum()) * 100, corr=corr))

res = pd.DataFrame(rows)
res.round(3).to_csv(ROOT / "research/carry_sleeve_results.csv", index=False)
print("=" * 96)
print("CARRY SLEEVE — does getting PAID to wait beat the drought? (real FRED rate differentials)")
print("=" * 96)
print(f"{'pair':14}{'variant':18}{'annSharpe':>10}{'fullRet%':>9}{'DROUGHT%':>9}{'COVID%':>8}{'2022%':>7}{'corr':>7}")
for _, r in res.iterrows():
    print(f"{r['pair']:14}{r['variant']:18}{r['ann_sharpe']:>10.2f}{r['full_ret']:>9.1f}"
          f"{r['drought_ret']:>9.1f}{r['covid']:>8.1f}{r['y2022']:>7.1f}{r['corr']:>7.2f}")
print("\nKEY: want POSITIVE drought% (pays when momentum starves) + LOW corr to book. Negative COVID/2022")
print("     = the carry-unwind crash (which the momentum book + crude short hedge). Vol-gate dodges it?")
