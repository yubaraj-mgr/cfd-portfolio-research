#!/usr/bin/env python3
"""
fred.py — pull free macro/regime data from FRED (Federal Reserve, St. Louis Fed).

Needs a FREE api key: https://fredaccount.stlouisfed.org/apikeys
Put it in .env (gitignored) as:   FRED_API_KEY=your_key_here

Usage:
    python fred.py                      # macro snapshot (regime dashboard)
    python fred.py VIXCLS               # latest value of one series
    python fred.py DGS10 2024-01-01     # series since a date (prints tail)

Key series for this project (regime analysis):
    VIXCLS    CBOE VIX (fear gauge — your best gold/index regime is HIGH VIX)
    DTWEXBGS  Trade-weighted USD index (broad) — dollar strength vs gold
    DGS10     10-Year Treasury yield        DGS2  2-Year yield
    T10Y2Y    10Y-2Y spread (recession signal when negative)
    DFF       Effective Fed Funds Rate (daily)
    CPIAUCSL  CPI (inflation)               DCOILWTICO  WTI crude oil
"""
import os
import sys
import pathlib
import requests

DASHBOARD = [
    ("VIXCLS",     "VIX (volatility)"),
    ("DTWEXBGS",   "USD index (broad)"),
    ("DGS10",      "10Y yield %"),
    ("DGS2",       "2Y yield %"),
    ("T10Y2Y",     "10Y-2Y spread"),
    ("DFF",        "Fed funds %"),
    ("CPIAUCSL",   "CPI level"),
    ("DCOILWTICO", "WTI oil $"),
]
BASE = "https://api.stlouisfed.org/fred/series/observations"


def _api_key():
    k = os.environ.get("FRED_API_KEY")
    if not k:
        envf = pathlib.Path(__file__).with_name(".env")
        if envf.exists():
            for ln in envf.read_text().splitlines():
                if ln.strip().startswith("FRED_API_KEY="):
                    k = ln.split("=", 1)[1].strip()
    if not k:
        sys.exit("FRED_API_KEY not set. Get a free key at "
                 "https://fredaccount.stlouisfed.org/apikeys and add it to .env")
    return k


def observations(series_id, start=None, limit=None, desc=True):
    """Return list of (date_str, float|None) observations."""
    params = {"series_id": series_id, "api_key": _api_key(), "file_type": "json",
              "sort_order": "desc" if desc else "asc"}
    if start:
        params["observation_start"] = start
    if limit:
        params["limit"] = limit
    r = requests.get(BASE, params=params, timeout=20)
    r.raise_for_status()
    out = []
    for o in r.json().get("observations", []):
        v = o["value"]
        out.append((o["date"], None if v == "." else float(v)))
    return out


def latest(series_id):
    for d, v in observations(series_id, limit=10, desc=True):
        if v is not None:
            return d, v
    return None, None


def snapshot():
    """Regime dashboard: latest value + ~1-month-ago value + change."""
    print(f"  {'indicator':<20}{'latest':>12}{'date':>12}{'~1mo ago':>12}{'change':>10}")
    print("  " + "-" * 66)
    for sid, label in DASHBOARD:
        try:
            obs = [(d, v) for d, v in observations(sid, limit=40, desc=True) if v is not None]
            if not obs:
                print(f"  {label:<20}{'n/a':>12}"); continue
            d0, v0 = obs[0]
            prior = next(((d, v) for d, v in obs if d <= _minus_month(d0)), obs[-1])
            chg = v0 - prior[1]
            print(f"  {label:<20}{v0:>12.2f}{d0:>12}{prior[1]:>12.2f}{chg:>+10.2f}")
        except Exception as e:  # noqa: BLE001
            print(f"  {label:<20}{'ERR':>12}  {type(e).__name__}")


def _minus_month(date_str):
    y, m, d = date_str.split("-")
    m = int(m) - 1
    y = int(y)
    if m == 0:
        m, y = 12, y - 1
    return f"{y:04d}-{m:02d}-{d}"


if __name__ == "__main__":
    if len(sys.argv) == 1:
        snapshot()
    elif len(sys.argv) == 2:
        d, v = latest(sys.argv[1])
        print(f"{sys.argv[1]}: {v} ({d})")
    else:
        rows = observations(sys.argv[1], start=sys.argv[2], desc=False)
        for d, v in rows[-15:]:
            print(f"  {d}  {v}")
        print(f"  ({len(rows)} obs since {sys.argv[2]})")
