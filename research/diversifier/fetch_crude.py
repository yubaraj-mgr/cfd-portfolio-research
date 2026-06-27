"""
Fetch crude-oil candles from the running MT5 terminal (Dukascopy) into our standard
CSV format — Phase 2 of DIVERSIFICATION_PLAN.md. Reuses MT5Client (our existing tool,
same as download_mt5_candles.py). Dukascopy WTI = LIGHT.CMD, Brent = BRENT.CMD.

Run on the Windows box with MT5 running + logged into Dukascopy:
    PYTHONUTF8=1 python research/diversifier/fetch_crude.py
"""

import datetime as dt
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.execution.logging_setup import setup_logging  # noqa: E402
from src.execution.mt5_client import MT5Client  # noqa: E402

OUT = ROOT / "research" / "diversifier" / "crude_data"
START = dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc)
SYMBOLS = {"WTI": "LIGHT.CMD", "BRENT": "BRENT.CMD"}


def write_csv(rates, path):
    df = pd.DataFrame(rates)
    d = pd.to_datetime(df["time"], unit="s")   # broker SERVER time, stored as-is
    out = pd.DataFrame({
        "DATE": d.dt.strftime("%Y.%m.%d"), "TIME": d.dt.strftime("%H:%M:%S"),
        "OPEN": df["open"], "HIGH": df["high"], "LOW": df["low"], "CLOSE": df["close"],
        "TICKVOL": df["tick_volume"], "SPREAD": df["spread"],
    })
    out.to_csv(path, index=False)
    return len(out), str(d.iloc[0]), str(d.iloc[-1])


def main():
    logger, _ = setup_logging("fetch_crude")
    OUT.mkdir(parents=True, exist_ok=True)
    c = MT5Client(logger)
    acct = c.connect()
    print(f"connected: {acct.server} ({acct.company})  login={acct.login}")
    end = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    tfs = {"H1": c.tf_h1(), "H4": c.tf_h4(), "Daily": c.tf_d1()}
    for name, sym in SYMBOLS.items():
        for tf_label, tf in tfs.items():
            try:
                rates = c.rates_range(sym, tf, START, end)
            except Exception as e:  # noqa: BLE001
                print(f"  {name} ({sym}) {tf_label:5}: ERROR {e}")
                continue
            if rates is None or len(rates) == 0:
                print(f"  {name} ({sym}) {tf_label:5}: NO DATA  {c.mt5.last_error()}")
                continue
            n, s, e2 = write_csv(rates, OUT / f"{name}_{tf_label}.csv")
            print(f"  {name} ({sym}) {tf_label:5}: {n:>7} rows   {s}  ..  {e2}")
    c.shutdown()
    print(f"\nSaved to {OUT}")


if __name__ == "__main__":
    main()
