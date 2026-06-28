#!/usr/bin/env python3
"""
compute_floors.py — derive the per-module minimum-capital floors from the
VERIFIED live broker specs + the source-of-truth IC trade list.

Inputs (both physical, in-repo — no live terminal needed to re-run):
  - reports/broker_specs/ic_markets_au_demo_specs.csv   (live ICMarketsAU-Demo dump)
  - portfolio_trades.csv                                (IC source-of-truth trades)
  - src/strategy/module_meta.py                         (MODULE_RISK_PCT, verbatim live risk)

Math (capital-floor for lot-granularity):
  value_per_pricept_per_lot = tick_value / tick_size      # $ per 1.0 price unit, per 1.0 lot
  ideal_lots(cap, stop)     = (cap * risk%/100) / (stop * value_per_pricept_per_lot)
  -> a trade "sizes cleanly" when ideal_lots >= vol_min.
  -> min_cap(module, stop)  = vol_min * stop * value_per_pricept_per_lot / (risk%/100)

We report each module's floor at the MEDIAN / p75 / p90 stop distance. The book
floor = max over modules of the median floor (the binding module). The "clean"
book number = max over modules of the p90 floor.

Outputs:
  - reports/broker_specs/capital_floors.csv   (machine-readable, one row per module)
  - prints a summary table + the book-level tiers.
"""
import csv, os, sys, statistics
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from src.strategy.module_meta import MODULE_RISK_PCT

HERE = os.path.dirname(__file__)
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SPECS_CSV  = os.path.join(HERE, "ic_markets_au_demo_specs.csv")
TRADES_CSV = os.path.join(ROOT, "portfolio_trades.csv")
OUT_CSV    = os.path.join(HERE, "capital_floors.csv")


def load_specs():
    specs = {}
    with open(SPECS_CSV, newline="") as f:
        for row in csv.reader(f):
            if not row or row[0] in ("server", "symbol"):
                continue
            if len(row) < 7 or row[1] == "NOT_AVAILABLE":
                continue
            sym = row[0]
            specs[sym] = dict(
                vol_min=float(row[1]), vol_step=float(row[2]), vol_max=float(row[3]),
                contract=float(row[4]), tick_value=float(row[5]), tick_size=float(row[6]),
            )
    return specs


def spec_for(specs, trade_sym):
    """trade symbols carry a .a suffix; broker dump has FX/BTC without it."""
    if trade_sym in specs:
        return specs[trade_sym]
    base = trade_sym[:-2] if trade_sym.endswith(".a") else trade_sym
    if base in specs:
        return specs[base]
    if base + ".a" in specs:
        return specs[base + ".a"]
    return None


def pct(values, p):
    if not values:
        return float("nan")
    vs = sorted(values)
    k = (len(vs) - 1) * (p / 100.0)
    lo = int(k)
    hi = min(lo + 1, len(vs) - 1)
    return vs[lo] + (vs[hi] - vs[lo]) * (k - lo)


def main():
    specs = load_specs()

    # collect stop distances per (symbol, module)
    stops = {}
    sym_of = {}
    with open(TRADES_CSV, newline="") as f:
        for row in csv.DictReader(f):
            mod = row["module"]
            sd = abs(float(row["stop_dist"]))
            if sd <= 0:
                continue
            stops.setdefault(mod, []).append(sd)
            sym_of[mod] = row["symbol"]

    rows = []
    for mod, sds in sorted(stops.items()):
        sym = sym_of[mod]
        sp = spec_for(specs, sym)
        risk = MODULE_RISK_PCT.get(mod)
        if sp is None or risk is None:
            print(f"  ! skip {mod} ({sym}) spec={sp is not None} risk={risk}")
            continue
        vppl = sp["tick_value"] / sp["tick_size"]          # $/pricept/lot
        med, p75, p90 = pct(sds, 50), pct(sds, 75), pct(sds, 90)
        def floor(stop):
            return sp["vol_min"] * stop * vppl / (risk / 100.0)
        rows.append(dict(
            module=mod, symbol=sym, n=len(sds), risk_pct=risk,
            vol_min=sp["vol_min"], usd_per_pt_per_lot=vppl,
            usd_per_pt_at_minlot=vppl * sp["vol_min"],
            stop_med=med, stop_p75=p75, stop_p90=p90,
            floor_med=floor(med), floor_p75=floor(p75), floor_p90=floor(p90),
        ))

    # write CSV
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})

    # ---- print summary ----
    rows.sort(key=lambda r: r["floor_med"], reverse=True)
    print(f"\nVERIFIED ICMarketsAU-Demo specs + {sum(r['n'] for r in rows):,} IC trades, "
          f"{len(rows)} modules\n")
    hdr = f"{'module':28s} {'sym':9s} {'risk%':>6s} {'minlot':>6s} {'$/pt@min':>8s} " \
          f"{'stopMed':>8s} {'floorMed':>9s} {'floorP90':>9s}"
    print(hdr); print("-" * len(hdr))
    for r in rows:
        print(f"{r['module']:28s} {r['symbol']:9s} {r['risk_pct']:6.3f} "
              f"{r['vol_min']:6.2f} {r['usd_per_pt_at_minlot']:8.3f} "
              f"{r['stop_med']:8.3f} {r['floor_med']:9,.0f} {r['floor_p90']:9,.0f}")

    binding = rows[0]
    no_ustec = [r for r in rows if r["module"] != "USTEC_NR7_Short"]
    print("\n=== BOOK FLOORS (lot-granularity, RISK_SCALE=1.0) ===")
    print(f"  Full book, median-clean : ${binding['floor_med']:,.0f}  "
          f"(binding = {binding['module']} @ {binding['risk_pct']}%)")
    print(f"  Drop USTEC_NR7_Short    : ${no_ustec[0]['floor_med']:,.0f}  "
          f"(binding = {no_ustec[0]['module']} @ {no_ustec[0]['risk_pct']}%)")
    clean = max(rows, key=lambda r: r["floor_p90"])
    print(f"  Full book, p90-clean    : ${clean['floor_p90']:,.0f}  "
          f"(binding = {clean['module']})")

    # % of ALL book trades that size cleanly at each capital tier
    print("\n=== % of all book trades sizing cleanly at each capital ===")
    all_clean = []
    for r in rows:
        sp = spec_for(specs, r["symbol"]); vppl = r["usd_per_pt_per_lot"]
        for sd in stops[r["module"]]:
            need = sp["vol_min"] * sd * vppl / (r["risk_pct"] / 100.0)
            all_clean.append(need)
    for cap in (6260, 11000, 15000, 20000):
        ok = sum(1 for need in all_clean if cap >= need)
        print(f"  ${cap:>6,}: {ok/len(all_clean)*100:5.1f}% of {len(all_clean):,} trades size cleanly")
    print(f"\nwrote {OUT_CSV}")


if __name__ == "__main__":
    main()
