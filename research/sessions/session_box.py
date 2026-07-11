# -*- coding: utf-8 -*-
"""Session boxes, anchored to a VERIFIED timezone (the LuxAlgo Sessions logic in Python).

Why this exists: the NY-session hunt used a hand-waved '17:00-21:00 server' window
with no idea what timezone the candles were in. tz_probe.py pinned it: our MT5
candles are stamped **GMT+2 (EST) / GMT+3 (EDT), DST-aligned to America/New_York**
(00:00 server == 17:00 NY == gold's daily rollover; same clock as live BlackBull).
So we convert server -> true UTC once, then tag sessions on a KNOWN clock.

Sessions (LuxAlgo defaults, in UTC) + one DST-correct tradeable NY session:
    sydney   21:00-06:00 UTC     tokyo    00:00-09:00 UTC
    london   07:00-16:00 UTC     newyork  13:00-22:00 UTC
    ny_equity  09:30-16:00 America/New_York  (DST-aware; the real XAU driver)

A "box" = one session occurrence's OHLC range: open/high/low/close/mean/vwap/range,
start/end in both server and UTC, bar count. Robust to missing bars (row-shift edge
detection, exactly like LuxAlgo's `session > session[1]`), and to midnight wraps.

    from research.sessions.session_box import load_tagged, session_boxes, SESSIONS
    df = load_tagged("research/dukascopy/data/XAUUSD.a_M5.csv")
    ny = session_boxes(df, "newyork")     # one row per NY session per day

Run standalone for a self-verify dashboard:
    PYTHONUTF8=1 python research/sessions/session_box.py
"""
import pathlib
import numpy as np
import pandas as pd

# LuxAlgo defaults (UTC), plus a DST-correct NY-equity session in exchange-local time.
SESSIONS = [
    dict(name="sydney",   tz="UTC", start="2100", end="0600"),
    dict(name="tokyo",    tz="UTC", start="0000", end="0900"),
    dict(name="london",   tz="UTC", start="0700", end="1600"),
    dict(name="newyork",  tz="UTC", start="1300", end="2200"),
    dict(name="ny_equity", tz="America/New_York", start="0930", end="1600"),
]


def _read(path):
    """Read an MT5/Dukascopy export (tab or comma, <>-headers) -> df with naive server dt."""
    path = pathlib.Path(path)
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        head = fh.readline()
    sep = "\t" if "\t" in head else ","
    df = pd.read_csv(path, sep=sep, engine="c")
    df.columns = [c.strip("<>").lower().strip() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"].astype(str).str.strip() + " " + df["time"].astype(str).str.strip(),
                              format="%Y.%m.%d %H:%M:%S")
    for c in ["open", "high", "low", "close"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if "tickvol" not in df.columns:
        df["tickvol"] = 1
    return df.sort_values("dt").reset_index(drop=True)


def server_to_utc(dt_naive):
    """Server clock (GMT+2/+3, NY-DST-aligned) -> tz-aware UTC.
    server_wall == NY_wall + 7h, so shift -7h to NY wall time then localize NY (which
    resolves DST) and convert to UTC. Approximation only inside the ~1 DST-switch hour/yr
    (ambiguous=DST, nonexistent=shift) where gold is on its daily break anyway."""
    ny_wall = dt_naive - pd.Timedelta(hours=7)
    ny = ny_wall.dt.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward")
    return ny.dt.tz_convert("UTC")


def _to_min(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[2:])


def _in_window(minutes, start, end):
    s, e = _to_min(start), _to_min(end)
    return (minutes >= s) & (minutes < e) if s < e else (minutes >= s) | (minutes < e)


def tag_sessions(df, sessions=SESSIONS):
    """Add dt_utc + is_<name> columns. df needs a naive server 'dt'."""
    df = df.copy()
    df["dt_utc"] = server_to_utc(df["dt"])
    for s in sessions:
        loc = df["dt_utc"].dt.tz_convert(s["tz"])
        minutes = loc.dt.hour * 60 + loc.dt.minute
        df[f"is_{s['name']}"] = _in_window(minutes, s["start"], s["end"]).values
    return df


def load_tagged(path, sessions=SESSIONS):
    return tag_sessions(_read(path), sessions)


def session_boxes(df, name):
    """One row per session occurrence: OHLC/mean/vwap/range + server & UTC span."""
    s = df[f"is_{name}"].fillna(False).astype(bool)
    if not s.any():
        return pd.DataFrame()
    edge = s & ~s.shift(fill_value=False)          # rising edge = new occurrence (row-based: gap-robust)
    inst = edge.cumsum()
    d = df.loc[s, ["dt", "dt_utc", "open", "high", "low", "close", "tickvol"]].copy()
    d["inst"] = inst[s].values
    d["pv"] = d["close"] * d["tickvol"]
    g = d.groupby("inst")
    box = g.agg(start_dt=("dt", "first"), end_dt=("dt", "last"),
                start_utc=("dt_utc", "first"), end_utc=("dt_utc", "last"),
                open=("open", "first"), high=("high", "max"), low=("low", "min"),
                close=("close", "last"), mean=("close", "mean"),
                nbars=("close", "size"), _pv=("pv", "sum"), _tv=("tickvol", "sum"))
    box["vwap"] = box["_pv"] / box["_tv"].replace(0, np.nan)
    box["range"] = box["high"] - box["low"]
    box["date"] = box["start_dt"].dt.normalize()
    box["session"] = name
    return box.drop(columns=["_pv", "_tv"]).reset_index(drop=True)


def _self_verify():
    F = pathlib.Path(__file__).resolve().parents[2] / "research/dukascopy/data/XAUUSD.a_H1.csv"
    print(f"loading {F.name} ...")
    df = load_tagged(F)
    # tz sanity: the median UTC hour of each session's bars should sit inside its window
    print("\n=== TZ SANITY: server->UTC anchoring ===")
    row0 = df.iloc[len(df) // 2]
    print(f"  sample bar  server={row0['dt']}  ->  UTC={row0['dt_utc']}")
    print("\n=== SESSION COVERAGE (bars tagged) + UTC-hour span ===")
    for s in SESSIONS:
        col = f"is_{s['name']}"
        sub = df[df[col]]
        hrs = sub["dt_utc"].dt.hour
        span = f"{hrs.min():02d}-{hrs.max():02d}Z" if len(sub) else "--"
        exp = f"{s['start']}-{s['end']} {s['tz']}"
        print(f"  {s['name']:<9} n={len(sub):>6}  UTC-hours {span:<8}  (def {exp})")
    print("\n=== SAMPLE DAY boxes (2024-03-14) ===")
    for name in ["tokyo", "london", "newyork", "ny_equity"]:
        b = session_boxes(df, name)
        day = b[b["date"] == pd.Timestamp("2024-03-14")]
        if len(day):
            r = day.iloc[0]
            print(f"  {name:<9} {r.start_utc:%H:%M}-{r.end_utc:%H:%M}Z  "
                  f"O {r.open:.1f} H {r.high:.1f} L {r.low:.1f} C {r.close:.1f}  "
                  f"rng {r.range:.1f}  vwap {r.vwap:.1f}  n={int(r.nbars)}")
    # active sessions on the last bar (dashboard)
    last = df.iloc[-1]
    active = [s["name"] for s in SESSIONS if last[f"is_{s['name']}"]]
    print(f"\n=== last bar {last['dt']} (server) / {last['dt_utc']:%Y-%m-%d %H:%M}Z ===")
    print(f"  ACTIVE: {', '.join(active) if active else 'none (market break)'}")


if __name__ == "__main__":
    _self_verify()
