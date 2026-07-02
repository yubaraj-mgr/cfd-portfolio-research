"""Data-sanity for the macro-trend NULL: (1) yahoo OHLC quality, (2) BB USDX vs yahoo DXY
overlap, (3) drought decomposition by year for the USDX configs. Not new configs."""
import pathlib
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
BB = HERE.parents[1] / "data" / "mt5_broker_blackbull"

for f in ["web_dxy_yf.csv", "web_zn_yf.csv"]:
    df = pd.read_csv(HERE / f, parse_dates=["Date"])
    df = df[df.Date >= "2000-01-01"]
    rng = (df.High - df.Low)
    flat = (rng == 0).mean()
    hl_eq_c = ((df.High == df.Close) & (df.Low == df.Close)).mean()
    print(f, "bars", len(df), "zero-range frac", round(float(flat), 4),
          "H=L=C frac", round(float(hl_eq_c), 4),
          "median range", round(float(rng.median()), 4))

bb = pd.read_csv(BB / "USDX_Daily.csv", parse_dates=["dt"])
dxy = pd.read_csv(HERE / "web_dxy_yf.csv", parse_dates=["Date"])
bb["d"] = bb.dt.dt.normalize(); dxy["d"] = dxy.Date.dt.normalize()
m = bb.merge(dxy, on="d", suffixes=("_bb", "_yf"))
diff = (m.close - m.Close).abs()
print("BB vs yahoo overlap days:", len(m), "median |close diff|:", round(float(diff.median()), 3),
      "as % of price:", round(float((diff / m.Close).median()) * 100, 3))
# yearly drought decomposition of the two drought-positive USDX configs
for cfg in ["R1_don55_L_k2", "R3_ema2050_state_k3"]:
    t = pd.read_csv(HERE / f"raw_USDX_{cfg}.csv", parse_dates=["exit_dt"])
    t = t[(t.exit_dt >= "2013-01-01") & (t.exit_dt <= "2017-12-31")]
    yr = t.groupby(t.exit_dt.dt.year).r_net.sum().round(1)
    print(f"USDX {cfg} drought by year:", dict(yr))
