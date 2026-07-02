"""yfinance deep D1 pulls for the intl index RV hunt -> data/mt5_broker_blackbull/yf_*.csv"""
import time, pathlib
import pandas as pd
import yfinance as yf

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "mt5_broker_blackbull"

m = {"gdaxi": "^GDAXI", "fchi": "^FCHI", "ftse": "^FTSE", "n225": "^N225", "gspc": "^GSPC",
     "eurusd": "EURUSD=X", "gbpusd": "GBPUSD=X", "usdjpy": "USDJPY=X"}
for name, tick in m.items():
    f = OUT / f"yf_{name}_D1.csv"
    if f.exists() and f.stat().st_size > 10000:
        print("cached:", f.name); continue
    try:
        df = yf.download(tick, start="2004-01-01", end="2026-07-02", interval="1d",
                         auto_adjust=False, progress=False)
        if df is None or len(df) == 0:
            print(name, "-> EMPTY"); continue
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0].lower() for c in df.columns]
        else:
            df.columns = [c.lower() for c in df.columns]
        df = df.reset_index().rename(columns={"Date": "dt"})
        df.to_csv(f, index=False)
        print(f"{name}: {len(df)} rows {df.dt.min().date()} -> {df.dt.max().date()}")
    except Exception as e:
        print(name, "-> FAILED:", e)
    time.sleep(2.0)
