"""
EXPERIMENT 3 — step 1b: robust probe. Explicit symbol_select + retry, and a full
dump of every non-FX (dotted) symbol so we see exact bond/treasury/index names and
their TRUE earliest daily bar. Decides whether any trending diversifier even has
2013-2017 history on Dukascopy.
"""
import datetime as dt, pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import pandas as pd
from src.execution.logging_setup import setup_logging
from src.execution.mt5_client import MT5Client

START = dt.datetime(2008, 1, 1, tzinfo=dt.timezone.utc)

def earliest(c, name, end):
    """Explicit select + one retry; return (n, d0, d1) or None."""
    for attempt in range(2):
        try:
            c.mt5.symbol_select(name, True)
            r = c.mt5.copy_rates_range(name, c.tf_d1(), START, end)
            if r is not None and len(r):
                d0 = pd.to_datetime(r[0]["time"], unit="s"); d1 = pd.to_datetime(r[-1]["time"], unit="s")
                return len(r), d0.date(), d1.date()
            if attempt == 0:
                time.sleep(0.3); continue
            return (0, None, None)
        except Exception:
            time.sleep(0.3)
    return None

def main():
    logger, _ = setup_logging("exp3_probe_v2")
    c = MT5Client(logger)
    acct = c.connect()
    print(f"connected: {acct.server}")
    end = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    syms = c.mt5.symbols_get()
    dotted = sorted({s.name for s in syms if "." in s.name and ".a" not in s.name})
    print(f"\nALL non-FX (dotted) symbols ({len(dotted)}):")
    print("  " + ", ".join(dotted))

    # the real drought-trender candidates: bonds, treasuries, dollar, vol, non-US indices
    KEYS = ["BOND", "BUND", "NOTE", "TR", "GILT", "BTP", "OAT", "DOLLAR", "DXY", "USDX",
            "VOL", "VIX", "IDX"]
    cands = [s for s in dotted if any(k in s.upper() for k in KEYS)]
    print(f"\nEARLIEST DAILY BAR for {len(cands)} trending candidates "
          f"(drought = 2013-2017, need coverage from <=2013):")
    for name in cands:
        res = earliest(c, name, end)
        if res is None:
            print(f"  {name:18} unavailable")
        elif res[0] == 0:
            print(f"  {name:18} no daily bars")
        else:
            n, d0, d1 = res
            cov = "COVERS drought" if d0.year <= 2013 else f"starts {d0.year} (partial/too late)"
            print(f"  {name:18} bars={n:6d}  {d0} -> {d1}   {cov}")
    c.shutdown()

if __name__ == "__main__":
    main()
