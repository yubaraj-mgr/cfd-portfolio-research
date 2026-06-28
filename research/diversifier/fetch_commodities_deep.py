"""
Fetch DEEP commodity history (from 2010) for the DROUGHT hunt — the move the crude
Phase-2 tests never saw, because that data started 2018.

Targets = the biggest UNCORRELATED commodity trends of the 2013-2017 drought era:
  WTI/Brent  -76% oil crash 2014-2016        Copper  -45% 2011-2016 metals bear
  NatGas     idiosyncratic swings            Sugar   -50% 2011-2015 ag bear
  Platinum   -40% 2014-2016 (gold complex but a different path)

These trade on OPEC / industrial-demand / weather drivers — independent of our
stocks/FX/gold book, exactly the diversification the drought needs. Crude spreads
are also tight (~0.03-0.05) vs gold's brutal ratio, so a big move can survive costs.
The per-bar SPREAD is stored so the scan can cost HONESTLY (the gold lesson).

Run on the Windows box with MT5 RUNNING + logged into Dukascopy-demo:
    PYTHONUTF8=1 python research/diversifier/fetch_commodities_deep.py
"""
import datetime as dt
import pathlib
import sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.execution.logging_setup import setup_logging  # noqa: E402
from src.execution.mt5_client import MT5Client  # noqa: E402

OUT = ROOT / "research" / "diversifier" / "commodity_deep_data"
START = dt.datetime(2010, 1, 1, tzinfo=dt.timezone.utc)  # deep: captures 2011 copper peak + 2014-16 oil crash
SYMBOLS = {
    "WTI":      "LIGHT.CMD",
    "BRENT":    "BRENT.CMD",
    "COPPER":   "COPPER.CMD",
    "NATGAS":   "GAS.CMD",
    "SUGAR":    "SUGAR.CMD",
    "PLATINUM": "XPT.CMD",
}


def write_csv(rates, path):
    df = pd.DataFrame(rates)
    d = pd.to_datetime(df["time"], unit="s")
    out = pd.DataFrame({
        "DATE": d.dt.strftime("%Y.%m.%d"), "TIME": d.dt.strftime("%H:%M:%S"),
        "OPEN": df["open"], "HIGH": df["high"], "LOW": df["low"], "CLOSE": df["close"],
        "TICKVOL": df["tick_volume"], "SPREAD": df["spread"],
    })
    out.to_csv(path, index=False)
    return len(out), str(d.iloc[0]), str(d.iloc[-1])


def main():
    logger, _ = setup_logging("fetch_commodities_deep")
    OUT.mkdir(parents=True, exist_ok=True)
    c = MT5Client(logger)
    acct = c.connect()
    print(f"connected: {acct.server} ({acct.company})  login={acct.login}")
    if "ukas" not in str(acct.company) and "ukas" not in str(acct.server):
        print(f"  WARNING: not a Dukascopy login — deep history (pre-2018) likely unavailable here.")
    end = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    tfs = {"H1": c.tf_h1(), "Daily": c.tf_d1()}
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
