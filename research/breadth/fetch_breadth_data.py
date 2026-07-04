"""
BREADTH CAMPAIGN (2026-07-04) - pull deep Dukascopy candles for the NEW candidate
instruments so the unchanged engine can gauntlet them on 26yr data.

Basket rationale (memory-checked FIRST, drought-edge-hunt2-8null.md):
  KEPT   : USDCAD/NZDUSD/EURJPY/GBPUSD (FX crosses never hunted), XAGUSD (outright
           silver - only the XAU-XAG RV spread was killed), BRENT/WTI (outright
           energy LONG momentum untested - only the WTI short was cut),
           NATGAS + COPPER (untested outright; BB swap pre-flagged as likely kill).
  EXCLUDED (settled nulls - do NOT add back without explicit user ask):
           DEU.IDX/JPN.IDX/HKG.IDX/GBR.IDX  -> intl-index-momentum NULL (#3)
           USTBOND.TR/BUND.TR               -> macro-trend NULL + BB has no bond CFD (#1)
           all softs/ags                    -> BB spreads/swaps untradeable (#5)
           VOL.IDX                          -> vol-structure family CLOSED (#7)
           DOLLAR.IDX                       -> USDX = 2014-15 regime luck (#1)

Run on the box with the DUKASCOPY MT5 demo running + logged in:
    PYTHONUTF8=1 python research/breadth/fetch_breadth_data.py
Saves to research/breadth/data/<OURNAME>_<TF>.csv + _manifest.json.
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

OUT = ROOT / "research" / "breadth" / "data"
# our canonical name -> Dukascopy symbol name (exact, from mt5_symbols_all.csv 2026-07-04)
SYMMAP = {
    "USDCAD.a": "USDCAD",
    "NZDUSD.a": "NZDUSD",
    "EURJPY.a": "EURJPY",
    "GBPUSD.a": "GBPUSD",
    "XAGUSD.a": "XAGUSD",
    "BRENT.a": "BRENT.CMD",
    "WTI.a": "LIGHT.CMD",
    "NATGAS.a": "GAS.CMD",
    "COPPER.a": "COPPER.CMD",
}
START_DEEP = dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc)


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
    logger, _ = setup_logging("fetch_breadth")
    OUT.mkdir(parents=True, exist_ok=True)
    c = MT5Client(logger)
    acct = c.connect()
    print(f"connected: {acct.server} ({acct.company})")

    # HARD GUARD: this script must only ever read from the Dukascopy demo.
    # Attaching to the BlackBull (live-demo) terminal would silently fetch the
    # wrong broker's (shallow) history under deep-data filenames.
    if "dukascopy" not in (acct.server or "").lower():
        print(f"ABORT: connected terminal is '{acct.server}', not Dukascopy.")
        print("Open + log in the Dukascopy MT5 demo, then re-run.")
        c.shutdown()
        sys.exit(1)

    end = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    manifest = {"broker": acct.company, "server": acct.server,
                "downloaded_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                "symmap": SYMMAP, "files": []}
    print(f"\n{'file':22} {'rows':>8}  range")
    for ours, duk in SYMMAP.items():
        # make sure the symbol is in Market Watch (no manual clicking needed)
        if not c.mt5.symbol_select(duk, True):
            print(f"  {ours}: symbol_select({duk}) FAILED {c.mt5.last_error()}")
            manifest["files"].append({"f": ours, "status": f"symbol_select failed"})
            continue
        for tf_label, handle in (("H1", c.tf_h1()), ("Daily", c.tf_d1())):
            try:
                rates = c.mt5.copy_rates_range(duk, handle, START_DEEP, end)
            except Exception as e:  # noqa: BLE001
                print(f"  {ours}_{tf_label:5}: ERROR {e}")
                manifest["files"].append({"f": f"{ours}_{tf_label}", "status": str(e)})
                continue
            if rates is None or len(rates) == 0:
                print(f"  {ours}_{tf_label:5}: NO DATA {c.mt5.last_error()}")
                manifest["files"].append({"f": f"{ours}_{tf_label}", "status": "MISSING"})
                continue
            n, s, e2 = write_csv(rates, OUT / f"{ours}_{tf_label}.csv")
            print(f"  {ours}_{tf_label:5}: {n:>8}  {s}  ..  {e2}", flush=True)
            manifest["files"].append({"f": f"{ours}_{tf_label}", "duk": duk, "rows": n,
                                      "start": s, "end": e2})
    (OUT / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    c.shutdown()
    print(f"\nSaved to {OUT}")


if __name__ == "__main__":
    main()
