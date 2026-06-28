"""
EXPERIMENT 3 — step 1: probe the Dukascopy terminal for a TRENDING asset that
could have made money in the 2013-2017 drought (USD index, bonds/bunds/treasuries,
other indices). Lists matching symbols + earliest Daily bar so we know coverage.
Run on the box with MT5 running + logged into Dukascopy.
"""
import datetime as dt, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from src.execution.logging_setup import setup_logging
from src.execution.mt5_client import MT5Client

KEYS = ["IDX", "BOND", "BUND", "TNOTE", "TBOND", "TREASUR", "GILT", "BTP", "OAT",
        "DXY", "USDX", "DOLLAR", "VIX", "JPN", "DEU", "GER", "UK", "NOTE", ".TR"]

def main():
    logger, _ = setup_logging("exp3_probe")
    c = MT5Client(logger)
    try:
        acct = c.connect()
    except Exception as e:
        print(f"MT5 CONNECT FAILED: {e}")
        print("=> Make sure the Dukascopy MT5 terminal is open and logged in, then re-run.")
        return
    print(f"connected: {acct.server} ({getattr(acct,'company','?')})")
    syms = c.mt5.symbols_get()
    print(f"total symbols available: {len(syms)}")
    hits = sorted({s.name for s in syms if any(k in s.name.upper() for k in KEYS)})
    print(f"\ntrending-asset candidates ({len(hits)}):")
    start = dt.datetime(2010, 1, 1, tzinfo=dt.timezone.utc)
    end = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    for name in hits:
        try:
            r = c.rates_range(name, c.tf_d1(), start, end)
            if r is not None and len(r):
                import pandas as pd
                d0 = pd.to_datetime(r[0]["time"], unit="s"); d1 = pd.to_datetime(r[-1]["time"], unit="s")
                print(f"  {name:18} bars={len(r):6d}  {d0.date()} -> {d1.date()}")
            else:
                print(f"  {name:18} (no daily bars)")
        except Exception as e:
            print(f"  {name:18} ERR {str(e)[:50]}")
    c.shutdown()

if __name__ == "__main__":
    main()
