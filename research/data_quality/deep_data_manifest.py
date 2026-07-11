"""DEEP DATA QUALITY MANIFEST (2026-07-04).

Why this exists: two live landmines were found the same night —
  1. research/dukascopy/data/USDJPY.a_H1.csv is DAILY-bar backfill before Nov-2022
     (one 00:00 bar per day pretending to be H1) — it silently gutted the gotobi study.
  2. research/dukascopy/data/USTEC.a_Daily.csv has a 77-day hole (2023-08-25..11-10)
     that fabricated a 79-day "3-day" IBS trade, plus partly synthetic 2012-14 bars.

This script scans EVERY csv under the research data dirs and writes a per-file,
per-year quality manifest so no future intraday/daily study trusts a dirty window
again. Checks per file-year:
  - median bars per trading day (intraday file with ~1 bar/day = BACKFILL)
  - zero-range bar fraction (high==low = synthetic/placeholder)
  - tickvol<=1 bar fraction (another synthetic signature)
  - longest weekday gap (data holes)
Verdict per file: the CLEAN WINDOW (first date from which the file honours its
stated timeframe with no major holes).

Run: PYTHONUTF8=1 python research/data_quality/deep_data_manifest.py
Output: research/data_quality/manifest.csv + DEEP_DATA_MANIFEST.md
"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
DIRS = [ROOT / "research" / "dukascopy" / "data",
        ROOT / "research" / "ibs" / "data",
        ROOT / "research" / "breadth" / "data"]
OUT = ROOT / "research" / "data_quality"

EXPECT_BARS = {"M1": 1000, "M5": 200, "M15": 40, "H1": 12, "H4": 4, "D": 1}  # min median bars/day to count as genuine


def tf_of(name):
    n = name.upper()
    if "M15" in n:  # check M15 before M1 (M1 is a substring of M15)
        return "M15"
    if "M5" in n:
        return "M5"
    if "M1" in n:
        return "M1"
    if "H4" in n:
        return "H4"
    if "H1" in n:
        return "H1"
    return "D"  # Daily / D1


def scan(path):
    # sep-detect from the header then use the fast C engine (sep=None forces the
    # ~10x slower python engine, impractical on the 458 MB M1 file); fall back if it chokes.
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        head = fh.readline()
    sep = "\t" if "\t" in head else ","
    try:
        df = pd.read_csv(path, sep=sep, engine="c")
    except Exception:
        df = pd.read_csv(path, sep=None, engine="python")
    df.columns = [c.strip("<>").lower() for c in df.columns]
    if "dt" in df.columns:
        df["dt"] = pd.to_datetime(df["dt"])
    elif "time" in df.columns and "date" in df.columns:
        df["dt"] = pd.to_datetime(df["date"].astype(str) + " " + df["time"].astype(str),
                                  format="%Y.%m.%d %H:%M:%S")
    else:
        df["dt"] = pd.to_datetime(df["date"], format="%Y.%m.%d")
    df = df.sort_values("dt").reset_index(drop=True)
    tf = tf_of(path.name)
    df["d"] = df["dt"].dt.normalize()
    df["year"] = df["dt"].dt.year
    rng = df["high"] - df["low"]
    df["zero_rng"] = rng <= 0
    df["lowvol"] = df.get("tickvol", pd.Series(2, index=df.index)) <= 1

    rows = []
    for y, g in df.groupby("year"):
        bars_day = g.groupby("d").size()
        days = pd.bdate_range(g["d"].min(), g["d"].max())
        have = set(g["d"])
        # longest run of missing weekdays inside the year span
        gap, cur = 0, 0
        for d in days:
            cur = cur + 1 if d not in have else 0
            gap = max(gap, cur)
        med = float(bars_day.median())
        backfill = tf != "D" and med <= 2
        synth = float(g["zero_rng"].mean())
        rows.append({
            "file": path.name, "tf": tf, "year": int(y), "bars": len(g),
            "med_bars_day": med, "backfill": backfill,
            "zero_rng_pct": round(100 * synth, 1),
            "lowvol_pct": round(100 * float(g["lowvol"].mean()), 1),
            "max_gap_bd": int(gap),
        })
    return pd.DataFrame(rows), df["dt"].min(), df["dt"].max()


def clean_from(fy):
    """first year from which every remaining year is genuine tf + no big hole + not synthetic"""
    fy = fy.sort_values("year").reset_index(drop=True)
    ok = (~fy["backfill"]) & (fy["max_gap_bd"] <= 10) & (fy["zero_rng_pct"] <= 5)
    last_year = fy["year"].iloc[-1]
    start = None
    for i in range(len(fy)):
        if ok.iloc[i:].all():
            start = int(fy["year"].iloc[i])
            break
    return start, last_year


all_rows, verdicts = [], []
for d in DIRS:
    for f in sorted(d.glob("*.csv")):
        try:
            fy, dmin, dmax = scan(f)
        except Exception as e:
            print(f"SKIP {f.name}: {e}")
            continue
        all_rows.append(fy)
        start, last = clean_from(fy)
        flags = []
        if fy["backfill"].any():
            bys = fy[fy.backfill]["year"].tolist()
            flags.append(f"BACKFILL {min(bys)}-{max(bys)}")
        holes = fy[fy.max_gap_bd > 10]
        if len(holes):
            flags.append("HOLE " + ",".join(f"{r.year}({r.max_gap_bd}bd)" for r in holes.itertuples()))
        sy = fy[fy.zero_rng_pct > 5]
        if len(sy):
            flags.append("SYNTH " + ",".join(f"{r.year}({r.zero_rng_pct}%)" for r in sy.itertuples()))
        verdicts.append({
            "file": f.name, "dir": d.parent.name, "tf": tf_of(f.name),
            "span": f"{dmin.date()}..{dmax.date()}",
            "clean_from": start, "flags": "; ".join(flags) if flags else "CLEAN",
        })
        print(f"{f.name:<28} {str(dmin.date())}..{str(dmax.date())}  clean_from={start}  "
              f"{'; '.join(flags) if flags else 'CLEAN'}")

man = pd.concat(all_rows, ignore_index=True)
OUT.mkdir(exist_ok=True)
man.to_csv(OUT / "manifest.csv", index=False)

v = pd.DataFrame(verdicts)
lines = ["# DEEP DATA MANIFEST — trust windows per file (2026-07-04)",
         "",
         "Auto-generated by deep_data_manifest.py. Re-run after ANY data refresh.",
         "**RULE: no intraday/daily study may use a file outside its clean window",
         "without an explicit note.** `clean_from` = first year where the file honours",
         "its stated timeframe (median bars/day), has no >10-weekday hole, and <5%",
         "zero-range bars, sustained through the end of the file.",
         "",
         "| file | dir | tf | span | clean from | flags |",
         "|---|---|---|---|---|---|"]
for r in v.itertuples():
    lines.append(f"| {r.file} | {r.dir} | {r.tf} | {r.span} | {r.clean_from} | {r.flags} |")
lines += ["", "Per-file-year detail: manifest.csv (bars/day, zero-range %, low-vol %, max gap)."]
(OUT / "DEEP_DATA_MANIFEST.md").write_text("\n".join(lines), encoding="utf-8")
print(f"\nwrote {OUT / 'DEEP_DATA_MANIFEST.md'} + manifest.csv ({len(man)} file-years)")
