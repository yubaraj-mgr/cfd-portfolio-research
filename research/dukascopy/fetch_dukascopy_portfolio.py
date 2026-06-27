"""
Pull the FULL portfolio's candles from the running Dukascopy MT5 terminal into our
canonical CSV format + filenames, so the unchanged engine can backtest on a SECOND
broker's data (robustness check) and DEEPER history (Dukascopy goes back further).

Saves to research/dukascopy/data/<OURNAME>_<TF>.csv (our .a names) + _manifest.json.
H1/Daily/H4 from 2000 (max depth); M15 from 2015 (ORB is recent; deep M15 impractical).

Run on the box with MT5 running + logged into Dukascopy:
    PYTHONUTF8=1 python research/dukascopy/fetch_dukascopy_portfolio.py
"""

import datetime as dt
import json
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.execution.logging_setup import setup_logging  # noqa: E402
from src.execution.mt5_client import MT5Client  # noqa: E402

OUT = ROOT / "research" / "dukascopy" / "data"
# our canonical name -> Dukascopy symbol name
SYMMAP = {
    "USTEC.a": "USATECH.IDX", "US500.a": "USA500.IDX", "XAUUSD.a": "XAUUSD",
    "EURUSD.a": "EURUSD", "USDJPY.a": "USDJPY", "AUDJPY.a": "AUDJPY",
    "GBPJPY.a": "GBPJPY", "USDCHF.a": "USDCHF", "BTCUSD.a": "BTCUSD",
}
START_DEEP = dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc)
START_M15 = dt.datetime(2015, 1, 1, tzinfo=dt.timezone.utc)


def write_csv(rates, path):
    df = pd.DataFrame(rates)
    d = pd.to_datetime(df["time"], unit="s")
    pd.DataFrame({
        "DATE": d.dt.strftime("%Y.%m.%d"), "TIME": d.dt.strftime("%H:%M:%S"),
        "OPEN": df["open"], "HIGH": df["high"], "LOW": df["low"], "CLOSE": df["close"],
        "TICKVOL": df["tick_volume"], "SPREAD": df["spread"],
    }).to_csv(path, index=False)
    return len(df), str(d.iloc[0]), str(d.iloc[-1])


def main():
    logger, _ = setup_logging("fetch_dukascopy")
    OUT.mkdir(parents=True, exist_ok=True)
    c = MT5Client(logger)
    acct = c.connect()
    print(f"connected: {acct.server} ({acct.company})")
    end = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)

    # (our_name, tf_label, tf_handle, start)
    jobs = []
    for ours in SYMMAP:
        jobs.append((ours, "H1", c.tf_h1(), START_DEEP))
        jobs.append((ours, "Daily", c.tf_d1(), START_DEEP))
    jobs.append(("USTEC.a", "M15", c.mt5.TIMEFRAME_M15, START_M15))
    jobs.append(("US500.a", "M15", c.mt5.TIMEFRAME_M15, START_M15))
    jobs.append(("BTCUSD.a", "H4", c.tf_h4(), START_DEEP))

    manifest = {"broker": acct.company, "server": acct.server,
                "downloaded_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                "symmap": SYMMAP, "files": []}
    print(f"\n{'file':22} {'rows':>8}  range")
    for ours, tf, handle, start in jobs:
        duk = SYMMAP[ours]
        try:
            rates = c.rates_range(duk, handle, start, end)
        except Exception as e:  # noqa: BLE001
            print(f"  {ours}_{tf:5}: ERROR {e}"); manifest["files"].append({"f": f"{ours}_{tf}", "status": str(e)}); continue
        if rates is None or len(rates) == 0:
            print(f"  {ours}_{tf:5}: NO DATA {c.mt5.last_error()}"); manifest["files"].append({"f": f"{ours}_{tf}", "status": "MISSING"}); continue
        n, s, e2 = write_csv(rates, OUT / f"{ours}_{tf}.csv")
        print(f"  {ours}_{tf:5}: {n:>8}  {s}  ..  {e2}", flush=True)
        manifest["files"].append({"f": f"{ours}_{tf}", "duk": duk, "rows": n, "start": s, "end": e2})
    (OUT / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    c.shutdown()
    print(f"\nSaved to {OUT}")


if __name__ == "__main__":
    main()
