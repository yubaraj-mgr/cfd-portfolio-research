#!/usr/bin/env python3
"""
Download broker-CFD candles from the currently logged-in MT5 terminal using the
MetaTrader5 Python package, and save them locally in the exact CSV format the
Python backtest loader expects.

Python stays the source of truth; MT5 is only the candle source here.

Downloads (2018-01-01 -> now), for the active portfolio symbols:
  - H1    : all symbols
  - Daily : all symbols (regime filters)
  - H4    : BTCUSD.a only (the only active module that needs H4: BTC_H4PDH2_Short)

Saves to data/mt5_broker/<SYMBOL>_<TF>.csv  (TF in H1 / Daily / H4)
plus data/mt5_broker/_manifest.json (broker/server/source metadata) and
reports/mt5_data_audit.csv.

Run (on the Windows machine with MT5 running + logged in):
    pip install -r requirements-live.txt
    python download_mt5_candles.py
"""

import json
import datetime as dt

import pandas as pd

import config
from src.execution.logging_setup import setup_logging
from src.execution.mt5_client import MT5Client, MT5Error

ACTIVE_SYMBOLS = ["EURUSD.a", "USDJPY.a", "AUDJPY.a", "GBPJPY.a",
                  "US500.a", "USTEC.a", "XAUUSD.a", "BTCUSD.a"]

# (timeframe label -> file suffix). H4 only requested for symbols in H4_SYMBOLS.
TF_LABELS = ["H1", "Daily"]
H4_SYMBOLS = ["BTCUSD.a"]

OUT_DIR = config.PROJECT_ROOT / "data" / "mt5_broker"
START = dt.datetime(2018, 1, 1, tzinfo=dt.timezone.utc)


def _tf_handle(client, label):
    return {"H1": client.tf_h1(), "Daily": client.tf_d1(), "H4": client.tf_h4()}[label]


def _write_csv(rates, path):
    df = pd.DataFrame(rates)
    d = pd.to_datetime(df["time"], unit="s")   # broker server time, naive
    out = pd.DataFrame({
        "DATE": d.dt.strftime("%Y.%m.%d"),
        "TIME": d.dt.strftime("%H:%M:%S"),
        "OPEN": df["open"], "HIGH": df["high"], "LOW": df["low"], "CLOSE": df["close"],
        "TICKVOL": df["tick_volume"], "SPREAD": df["spread"],
    })
    out.to_csv(path, index=False)
    return len(out), str(d.iloc[0]), str(d.iloc[-1])


def main():
    logger, _ = setup_logging("mt5_download")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (config.PROJECT_ROOT / "reports").mkdir(exist_ok=True)

    client = MT5Client(logger)
    try:
        acct = client.connect()
    except MT5Error as e:
        logger.error("MT5 connection failed: %s", e)
        raise SystemExit(3)

    end = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    jobs = [(s, "H1") for s in ACTIVE_SYMBOLS] + \
           [(s, "Daily") for s in ACTIVE_SYMBOLS] + \
           [(s, "H4") for s in H4_SYMBOLS]

    manifest = {
        "broker": getattr(acct, "company", "?"),
        "server": getattr(acct, "server", "?"),
        "account_login": str(getattr(acct, "login", "?")),
        "currency": getattr(acct, "currency", "?"),
        "downloaded_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "timezone_note": "Candle timestamps are broker SERVER time (stored as-is, no conversion).",
        "range_start_utc": START.isoformat(),
        "files": [],
    }

    for symbol, label in jobs:
        path = OUT_DIR / f"{symbol}_{label}.csv"
        try:
            rates = client.rates_range(symbol, _tf_handle(client, label), START, end)
            if rates is None or len(rates) == 0:
                logger.error("NO DATA symbol=%s tf=%s last_error=%s", symbol, label, client.mt5.last_error())
                manifest["files"].append({"symbol": symbol, "tf": label, "status": "MISSING"})
                continue
            n, start_s, end_s = _write_csv(rates, path)
            logger.info("saved %s %s rows=%d range=%s..%s -> %s", symbol, label, n, start_s, end_s, path.name)
            manifest["files"].append({"symbol": symbol, "tf": label, "rows": n,
                                      "start": start_s, "end": end_s, "file": path.name, "status": "OK"})
        except Exception as e:  # noqa: BLE001
            logger.error("DOWNLOAD ERROR symbol=%s tf=%s err=%s", symbol, label, e)
            manifest["files"].append({"symbol": symbol, "tf": label, "status": f"ERROR: {e}"})

    (OUT_DIR / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    logger.info("manifest written: %s", OUT_DIR / "_manifest.json")

    # Build the data audit from the files we just saved.
    from src.reporting.backtest_report import data_audit
    files = [(s, tf, OUT_DIR / f"{s}_{tf}.csv") for (s, tf) in jobs]
    audit = data_audit(files, manifest["broker"], manifest["server"], manifest["timezone_note"])
    audit_path = config.PROJECT_ROOT / "reports" / "mt5_data_audit.csv"
    audit.to_csv(audit_path, index=False)
    logger.info("data audit written: %s", audit_path)

    client.shutdown()
    logger.info("done. Now run: python run_mt5_backtest.py --data-dir data/mt5_broker --capital 10000")


if __name__ == "__main__":
    main()
