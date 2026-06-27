#!/usr/bin/env python3
"""One-off: convert the USDCHF.a parquet (from the diversifier scan) into the
MT5 CSV format the live engine reads, and drop it in CANDLE_2018 so USDCHF can be
traded like the other assets. Filtered to 2018+ to match the rest of the book."""
from pathlib import Path
import pandas as pd

import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config import CANDLE_2018

DATA = Path(__file__).resolve().parent / "data"
SYM = "USDCHF.a"
START = pd.Timestamp("2018-01-01")
CANDLE_2018.mkdir(parents=True, exist_ok=True)


def to_csv(tf_parquet, out_name, with_time):
    df = pd.read_parquet(DATA / tf_parquet)
    df = df[df["dt"] >= START].sort_values("dt").reset_index(drop=True)
    out = pd.DataFrame()
    out["<DATE>"] = df["dt"].dt.strftime("%Y.%m.%d")
    if with_time:
        out["<TIME>"] = df["dt"].dt.strftime("%H:%M:%S")
    out["<OPEN>"]  = df["open"]
    out["<HIGH>"]  = df["high"]
    out["<LOW>"]   = df["low"]
    out["<CLOSE>"] = df["close"]
    out["<TICKVOL>"] = df.get("tick_volume", 0)
    out["<VOL>"]   = 0
    out["<SPREAD>"] = df.get("spread", 0)
    path = CANDLE_2018 / out_name
    out.to_csv(path, index=False)
    print(f"wrote {path}  ({len(out)} bars, {out['<DATE>'].iloc[0]}..{out['<DATE>'].iloc[-1]})")


to_csv(f"{SYM}_H1.parquet", f"{SYM}_H1.csv", with_time=True)
to_csv(f"{SYM}_D1.parquet", f"{SYM}_Daily.csv", with_time=False)
print("[done]")
