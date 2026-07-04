"""Retry the breadth-fetch files that failed with 'Terminal: Call failed'
(MT5 lazy history sync). Nudges sync with a small recent request first,
then pulls the deep range with retries. Appends to the same data dir;
rewrites _manifest.json entries for the retried files."""

import datetime as dt
import json
import pathlib
import sys
import time

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.execution.logging_setup import setup_logging  # noqa: E402
from src.execution.mt5_client import MT5Client  # noqa: E402
from research.breadth.fetch_breadth_data import OUT, SYMMAP, START_DEEP, write_csv  # noqa: E402

RETRY = [  # (ours, tf_label)
    ("USDCAD.a", "H1"), ("USDCAD.a", "Daily"),
    ("EURJPY.a", "H1"), ("EURJPY.a", "Daily"),
    ("GBPUSD.a", "H1"),
]


def main():
    logger, _ = setup_logging("fetch_breadth_retry")
    c = MT5Client(logger)
    acct = c.connect()
    if "dukascopy" not in (acct.server or "").lower():
        print(f"ABORT: connected to '{acct.server}', not Dukascopy."); sys.exit(1)
    end = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    manifest = json.loads((OUT / "_manifest.json").read_text(encoding="utf-8"))
    manifest["files"] = [f for f in manifest["files"]
                         if not any(f["f"] == f"{o}_{t}" for o, t in RETRY)]

    for ours, tf_label in RETRY:
        duk = SYMMAP[ours]
        handle = c.tf_h1() if tf_label == "H1" else c.tf_d1()
        c.mt5.symbol_select(duk, True)
        # nudge: small recent request triggers the terminal's history download
        c.mt5.copy_rates_range(duk, handle, end - dt.timedelta(days=30), end)
        rates = None
        for attempt in range(1, 7):
            time.sleep(3 * attempt)
            rates = c.mt5.copy_rates_range(duk, handle, START_DEEP, end)
            if rates is not None and len(rates) > 0:
                break
            print(f"  {ours}_{tf_label}: attempt {attempt} -> {c.mt5.last_error()}", flush=True)
        if rates is None or len(rates) == 0:
            print(f"  {ours}_{tf_label}: STILL MISSING")
            manifest["files"].append({"f": f"{ours}_{tf_label}", "status": "MISSING after retry"})
            continue
        n, s, e2 = write_csv(rates, OUT / f"{ours}_{tf_label}.csv")
        print(f"  {ours}_{tf_label}: {n:>8}  {s}  ..  {e2}", flush=True)
        manifest["files"].append({"f": f"{ours}_{tf_label}", "duk": duk, "rows": n,
                                  "start": s, "end": e2})
    (OUT / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    c.shutdown()


if __name__ == "__main__":
    main()
