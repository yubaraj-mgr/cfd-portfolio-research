"""MINI v5 REPORT — read-only, generates an HTML scorecard of the FROZEN v5 book.

This does NOT define or change the book (the roster/weights/stops are frozen in
mini_v5.py); it only REPORTS it. It reuses the exact live engine functions
(pbf.build_structure_trades — the same one the live book runs — + the frozen
portfolio_trades ledgers), so the numbers cannot drift from mini_v5.py.

Difference from mini_v5.py: breaks out ALL 11 modules per era (not just the 5
structure longs) and writes research/mini_v5/MINI_V5_REPORT.html.

Run:  set PYTHONUTF8=1  &&  python research/mini_v5/mini_v5_report.py
"""
import datetime as dt
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

# ── v5 book definition (mirrors mini_v5.py; the freeze lives there) ──────────────
TIER1 = ["XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim", "USDJPY_Long",
         "US500_ORB_Long", "AUDJPY_Long", "EURUSD_MR_DipFade_Long"]
RISK_OVERRIDE = {"EURUSD_MR_DipFade_Long": 0.5}
NEW_RISK = 0.3
STRUCT_MODULES = ["US500_BOS_Long", "US500_CHOCH_Long", "GBPJPY_CHOCH_Long",
                  "GBPJPY_BOS_Long", "AUDJPY_CHOCH_Long"]
# display order = 6 core then 5 structure
ORDER = TIER1 + STRUCT_MODULES
FAMILY = {
    "XAUUSD_InsideBreakout": "Gold momentum", "XAUUSD_EMA20_Reclaim": "Gold momentum",
    "USDJPY_Long": "JPY momentum", "AUDJPY_Long": "JPY momentum",
    "US500_ORB_Long": "Index breakout", "EURUSD_MR_DipFade_Long": "Mean-reversion",
    "US500_BOS_Long": "Structure (k3)", "US500_CHOCH_Long": "Structure (k3)",
    "GBPJPY_CHOCH_Long": "Structure (k8)", "GBPJPY_BOS_Long": "Structure (k8)",
    "AUDJPY_CHOCH_Long": "Structure (k8)",
}
COLS = ["symbol", "module", "entry_dt", "exit_dt", "r_net", "risk_pct"]
D0, D1 = pd.Timestamp("2013-01-01"), pd.Timestamp("2018-01-01")


def build_book(book_path):
    """The full v5 ledger for one era: frozen TIER1 trades from book_path + the
    5 structure longs rebuilt live from the current data dirs (whatever pbf points
    at now — root or deep)."""
    st = pd.DataFrame(pbf.apply_costs(pbf.build_structure_trades()))
    st = st[pd.notna(st["r_net"])].copy()
    st["risk_pct"] = NEW_RISK
    book = pd.read_csv(book_path)
    book = book[book.module.isin(TIER1)].copy()
    book["risk_pct"] = book["module"].map({**MODULE_RISK_PCT, **RISK_OVERRIDE}).fillna(1.0)
    d = pd.concat([book[COLS], st[COLS]], ignore_index=True)
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    return d.sort_values("exit_dt").reset_index(drop=True)


def portfolio_stats(d):
    r = d["r_net"]
    wins, losses = r[r > 0].sum(), abs(r[r < 0].sum())
    eq = pbf.portfolio_equity(d, 12000.0, 1.0)
    ev = eq["equity"].values
    peak = np.maximum.accumulate(ev)
    ddpct = float(((ev - peak) / peak).min() * 100)
    yrs = (d["exit_dt"].max() - d["entry_dt"].min()).days / 365.25
    cagr = (ev[-1] / 12000.0) ** (1 / yrs) - 1
    dr = r[(d.exit_dt >= D0) & (d.exit_dt < D1)]
    yr = d.groupby(d["exit_dt"].dt.year)["r_net"].sum()
    return {
        "N": len(d), "win": float((r > 0).mean() * 100), "PF": wins / losses,
        "sumR": r.sum(), "DD": ddpct, "CAGR": cagr * 100,
        "finalEq": ev[-1], "minEq": ev.min(),
        "drought": dr.sum(), "redyrs": int((yr < 0).sum()), "totyrs": len(yr),
    }


def per_module(d):
    rows = []
    for m in ORDER:
        g = d[d.module == m]["r_net"]
        if len(g) == 0:
            continue
        rows.append({
            "module": m, "family": FAMILY[m], "risk": MODULE_RISK_PCT.get(m, 1.0)
            if m not in RISK_OVERRIDE and m not in STRUCT_MODULES
            else (RISK_OVERRIDE.get(m) or NEW_RISK),
            "N": len(g), "win": float((g > 0).mean() * 100),
            "sumR": g.sum(), "meanR": g.mean(),
        })
    return rows


def era(tag, book_path):
    d = build_book(book_path)
    return {"tag": tag, "stats": portfolio_stats(d), "modules": per_module(d)}


# ── HTML ────────────────────────────────────────────────────────────────────────
def _mod_rows(mods):
    out = []
    for r in mods:
        cls = "pos" if r["sumR"] >= 0 else "neg"
        struct = "struct" if r["module"] in STRUCT_MODULES else "core"
        out.append(
            f'<tr class="{struct}"><td class="mod">{r["module"]}</td>'
            f'<td>{r["family"]}</td><td class="num">{r["risk"]:.2f}%</td>'
            f'<td class="num">{r["N"]:,}</td><td class="num">{r["win"]:.1f}%</td>'
            f'<td class="num {cls}">{r["sumR"]:+.1f}</td>'
            f'<td class="num">{r["meanR"]:+.2f}</td></tr>')
    return "\n".join(out)


def _era_html(e):
    s = e["stats"]
    dd_cls = "neg" if s["DD"] < -40 else "warn"
    return f"""
    <section class="era">
      <h2>{e['tag']}</h2>
      <div class="cards">
        <div class="card"><div class="k">Profit factor</div><div class="v">{s['PF']:.2f}</div></div>
        <div class="card"><div class="k">Total R</div><div class="v pos">+{s['sumR']:,.0f}R</div></div>
        <div class="card"><div class="k">Max drawdown</div><div class="v {dd_cls}">{s['DD']:.1f}%</div></div>
        <div class="card"><div class="k">CAGR</div><div class="v">{s['CAGR']:.1f}%</div></div>
        <div class="card"><div class="k">Trades</div><div class="v">{s['N']:,}</div></div>
        <div class="card"><div class="k">Win rate</div><div class="v">{s['win']:.1f}%</div></div>
        <div class="card"><div class="k">Red years</div><div class="v">{s['redyrs']}/{s['totyrs']}</div></div>
        <div class="card"><div class="k">Drought R (13-17)</div><div class="v">{s['drought']:+.1f}R</div></div>
      </div>
      <table>
        <thead><tr><th>Module</th><th>Edge family</th><th>Risk</th><th>Trades</th>
          <th>Win%</th><th>Sum R</th><th>Avg R</th></tr></thead>
        <tbody>{_mod_rows(e['modules'])}</tbody>
      </table>
    </section>"""


def write_html(eras, path):
    stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>MINI v5 - portfolio scorecard</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ font-family: -apple-system, Segoe UI, Roboto, sans-serif; background:#0d1117;
         color:#e6edf3; margin:0; padding:32px; }}
  h1 {{ font-size:26px; margin:0 0 4px; }}
  .sub {{ color:#8b949e; margin-bottom:28px; font-size:14px; }}
  .era {{ margin-bottom:40px; }}
  h2 {{ font-size:18px; border-bottom:1px solid #30363d; padding-bottom:8px; color:#58a6ff; }}
  .cards {{ display:flex; flex-wrap:wrap; gap:12px; margin:18px 0 20px; }}
  .card {{ background:#161b22; border:1px solid #30363d; border-radius:10px;
          padding:12px 16px; min-width:120px; }}
  .k {{ color:#8b949e; font-size:12px; text-transform:uppercase; letter-spacing:.04em; }}
  .v {{ font-size:22px; font-weight:600; margin-top:4px; }}
  table {{ border-collapse:collapse; width:100%; font-size:14px; }}
  th, td {{ padding:9px 12px; text-align:left; border-bottom:1px solid #21262d; }}
  th {{ color:#8b949e; font-weight:500; font-size:12px; text-transform:uppercase; }}
  td.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  td.mod {{ font-weight:600; }}
  tr.struct td.mod {{ color:#d2a8ff; }}
  tr.core td.mod {{ color:#7ee787; }}
  .pos {{ color:#3fb950; }} .neg {{ color:#f85149; }} .warn {{ color:#d29922; }}
  .legend {{ color:#8b949e; font-size:12px; margin-top:8px; }}
</style></head><body>
  <h1>MINI v5 &mdash; portfolio scorecard</h1>
  <div class="sub">Frozen book, 11 modules (6 core + 5 structure) &middot; $12,000 &middot;
    generated {stamp} &middot; source: research/mini_v5/mini_v5_report.py (reuses the live engine)</div>
  {''.join(_era_html(e) for e in eras)}
  <div class="legend">Green = core module &middot; purple = structure long &middot;
    ROOT = 2018-2026 recent data &middot; DEEP = 2000-2026 Dukascopy (includes the 2013-17 drought,
    the honest picture).</div>
</body></html>"""
    path.write_text(html, encoding="utf-8")


def main():
    eras = []
    print("Building ROOT 2018-2026 ...", flush=True)
    eras.append(era("ROOT 2018-2026", ROOT / "portfolio_trades.csv"))
    print("Building DEEP 2000/11-2026 (Dukascopy) ...", flush=True)
    pbf.CANDLE_2018 = pbf.SHORT_HUNT = pbf.BTC_DIR = ROOT / "research" / "dukascopy" / "data"
    eras.append(era("DEEP 2000/11-2026", ROOT / "research" / "dukascopy" / "output" / "portfolio_trades.csv"))

    for e in eras:
        s = e["stats"]
        print(f"\n{e['tag']}: PF {s['PF']:.2f} | {s['sumR']:+.1f}R | DD {s['DD']:.1f}% | CAGR {s['CAGR']:.1f}%")
        print(f"  {'module':<24}{'family':<16}{'risk':>6}{'N':>8}{'win':>7}{'sumR':>10}{'avgR':>8}")
        for r in e["modules"]:
            print(f"  {r['module']:<24}{r['family']:<16}{r['risk']:>5.2f}%{r['N']:>8,}"
                  f"{r['win']:>6.1f}%{r['sumR']:>+10.1f}{r['meanR']:>+8.2f}")

    out = ROOT / "research" / "mini_v5" / "MINI_V5_REPORT.html"
    write_html(eras, out)
    print(f"\nHTML written -> {out}")


if __name__ == "__main__":
    main()
