# reports/broker_specs/ — verified broker contract specs + capital floors

Physical, in-repo record of the **real IC Markets contract specs** (min lot, contract size,
tick value) and the **minimum-capital floors** they imply. Saved so we **never re-query a live
terminal** to answer "how much capital / what's the min lot" again.

## Files
- **`ic_markets_au_demo_specs.csv`** — raw `SymbolInfoDouble` dump from the live
  **ICMarketsAU-Demo** terminal (via `DumpSpecs.mq5`, 2026-06-28). Source of truth.
- **`BROKER_SPECS.md`** — human-readable specs table + the $/point-at-min-lot for each symbol.
- **`capital_floors.csv`** — per-module capital floor (median / p75 / p90 stop), generated.
- **`compute_floors.py`** — regenerates `capital_floors.csv` from the two CSVs + `module_meta.py`.
  Needs **no live terminal** — fully offline/reproducible.

## The headline result
- Full 21-module book floor: **~$11,000** (binding = `USTEC_NR7_Short`, 0.05 % risk, 0.10 index lot).
- Drop `USTEC_NR7_Short`: **~$6,260** (binding = gold reclaim).
- At $11K, **90.9 %** of all trades size cleanly; $20K = 96.7 % (not required).
- Full write-up: [`../../CAPITAL_REQUIREMENTS.md`](../../CAPITAL_REQUIREMENTS.md).

## Re-run
```
python reports/broker_specs/compute_floors.py
```
To refresh specs after a broker change: run `DumpSpecs.ex5` in MT5 → copy
`Common\Files\broker_specs.csv` over `ic_markets_au_demo_specs.csv` → re-run the script.

Related: [`../mt5_headless/`](../mt5_headless/) (per-EA logic parity vs the same terminal).
