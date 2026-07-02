#!/usr/bin/env python
"""Render out/RESULTS_A.md from out/campaign_A_stats.json (Version A campaign)."""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"

SYMS = ["XAUUSD", "BTCUSD", "NAS100", "US500", "USOIL", "USDJPY", "GBPJPY", "EURUSD"]
CM_LABEL = {"r_gross": "CM0 (zero cost)", "r_cm1": "CM1 (real spread+comm+swap)",
            "r_cm1_noswap": "CM1 no-swap", "r_cm2": "CM2 (conservative)",
            "r_cm3": "CM3 (2x stress)"}


def f(x, nd=2):
    if x is None:
        return "-"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def pct(x):
    return "-" if x is None else f"{x * 100:.1f}%"


def m_row(name: str, m: dict, eq: dict | None = None) -> str:
    if not m or m.get("n", 0) == 0:
        return f"| {name} | 0 | - | - | - | - | - | - | - | - |"
    row = (f"| {name} | {m['n']} | {pct(m['win_rate'])} | {f(m.get('avg_win_r'))} "
           f"| {f(m.get('avg_loss_r'))} | {f(m['expectancy_r'], 3)} | {f(m['total_r'])} "
           f"| {f(m['pf'], 2)} | {f(m['maxdd_r'])} |")
    row += f" {f(eq['maxdd_pct'])}% |" if eq else " - |"
    return row


def main() -> None:
    st = json.loads((OUT / "campaign_A_stats.json").read_text(encoding="utf-8"))
    L = []
    A = L.append
    A("# RESULTS A — H1 Compression Breakout Runner v1.0 (Version A, H1-only execution)")
    A("")
    A("Binding spec: `../SPEC.md`. Engine: `../engine.py` (approved, unmodified). "
      "Judgment calls: `../ASSUMPTIONS.md`.")
    A(f"Base config: range={st['config']['params']['range_len']}H, "
      f"stop={st['config']['params']['stop_mult']}xATR, "
      f"buffer={st['config']['params']['buffer']}xATR, "
      f"comp_mult={st['config']['params']['comp_mult']}, "
      f"time_stop={st['config']['params']['time_stop']}. "
      f"Equity base ${st['config']['equity0']:,.0f}, risk compounds. "
      f"Request window {st['config']['start']} -> latest.")
    A("")
    A("Cost models: CM0 zero-cost; CM1 real spread + FX commission + swap "
      "(reported with AND without swap); CM2 max(real, snapshot) spread x1.5 "
      "(0.5x-spread slippage) + comm + swap; CM3 3x spread total (2x spread, 2x slippage) "
      "+ comm + swap. R-stats are per-trade R multiples; DD% is on the compounded "
      "equity path at trade-close granularity (true intrabar DD is deeper).")
    A("")

    # ------------------------------------------------ coverage
    A("## 0. Actual data coverage (honest)")
    A("")
    A("| symbol | usable H1 from | to | traded period (CM2 0.25%) | note |")
    A("|---|---|---|---|---|")
    for s in SYMS:
        sr = st["symbols"][s]
        cov = sr["coverage"]
        run = sr["runs"]["CM2_0.25"]
        per = run.get("period_traded")
        pt = f"{per[0][:10]} -> {per[1][:10]}" if per else "no trades"
        note = cov["trim_note"] or "full"
        A(f"| {s} | {cov['data_range'][0][:10]} | {cov['data_range'][1][:10]} "
          f"| {pt} | {note[:80]} |")
    A("")
    A("BTCUSD and USDJPY H1 files are DAILY-granularity in their early years (vendor "
      "artifact) and were trimmed; their tested windows are ~3 and ~3.7 years, NOT "
      "2018+. All others cover the full 2018-01-01 -> 2026-06 request window.")
    A("")

    # ------------------------------------------------ headline
    A("## 1. Headline per-symbol results — CM2 conservative, 0.25% risk")
    A("")
    A("| symbol | trades | win% | avgW R | avgL R | exp R | total R | PF | maxDD R | maxDD % |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    tot_n = 0
    for s in SYMS:
        run = st["symbols"][s]["runs"]["CM2_0.25"]
        A(m_row(s, run["r_stats"], run["equity"]))
        tot_n += run["r_stats"].get("n", 0)
    A("")
    A(f"Pooled trades across all 8 symbols (CM2 0.25% paths): {st['pooled_n']}.")
    A("")

    # ------------------------------------------------ cost ladder
    A("## 2. Cost ladder per symbol (same trade path as CM2 0.25% run)")
    A("")
    for s in SYMS:
        sr = st["symbols"][s]
        ct = sr["cost_table_same_path"]
        if ct["r_gross"].get("n", 0) == 0:
            A(f"### {s}: no trades")
            A("")
            continue
        A(f"### {s}")
        A("")
        A("| cost model | total R | exp R | win% | PF | maxDD R |")
        A("|---|---|---|---|---|---|")
        for cm in ("r_gross", "r_cm1_noswap", "r_cm1", "r_cm2", "r_cm3"):
            m = ct[cm]
            A(f"| {CM_LABEL[cm]} | {f(m['total_r'])} | {f(m['expectancy_r'], 3)} "
              f"| {pct(m['win_rate'])} | {f(m['pf'], 2)} | {f(m['maxdd_r'])} |")
        A("")

    # ------------------------------------------------ risk sensitivity
    A("## 3. Risk sensitivity under CM2 (0.10 / 0.25 / 0.50 / 1.00 %)")
    A("")
    A("R-path vs %-path: the R-stats change across risk levels ONLY via min-lot skips "
      "(compounded equity changes which signals clear the broker minimum); the %-stats "
      "compound.")
    A("")
    for s in SYMS:
        sr = st["symbols"][s]
        A(f"### {s}")
        A("")
        A("| risk% | signals | trades | minlot skips | total R | exp R | PF | maxDD R "
          "| final $ | return % | maxDD % |")
        A("|---|---|---|---|---|---|---|---|---|---|---|")
        for rk in ("0.1", "0.25", "0.5", "1.0"):
            run = sr["runs"].get(f"CM2_{rk}")
            if run is None:
                continue
            m = run["r_stats"]; eq = run["equity"]
            if m.get("n", 0) == 0:
                A(f"| {rk} | {run['n_signals']} | 0 | {run['skips_minlot']} | - | - | - "
                  f"| - | {f(eq['final'])} | {f(eq['return_pct'])} | {f(eq['maxdd_pct'])} |")
            else:
                A(f"| {rk} | {run['n_signals']} | {m['n']} | {run['skips_minlot']} "
                  f"| {f(m['total_r'])} | {f(m['expectancy_r'], 3)} | {f(m['pf'], 2)} "
                  f"| {f(m['maxdd_r'])} | {eq['final']:,.0f} | {f(eq['return_pct'])} "
                  f"| {f(eq['maxdd_pct'])} |")
        A("")

    # ------------------------------------------------ full section-26 detail
    A("## 4. Full section-26 detail per symbol (CM2, 0.25%)")
    A("")
    for s in SYMS:
        sr = st["symbols"][s]
        run = sr["runs"]["CM2_0.25"]
        m = run["r_stats"]
        A(f"### {s}")
        A("")
        if m.get("n", 0) == 0:
            A(f"No trades. Signals: {run['n_signals']}, min-lot skips: "
              f"{run['skips_minlot']}.")
            A("")
            continue
        uw = f"{m['max_underwater_days']} days"
        if m.get("underwater_at_end"):
            uw += " (still underwater at end of data — true span is longer)"
        A(f"- signals {run['n_signals']}, trades {m['n']}, min-lot skips "
          f"{run['skips_minlot']}")
        A(f"- streaks: max {m['max_win_streak']} wins / {m['max_loss_streak']} losses; "
          f"max time underwater {uw}")
        A(f"- avg duration {m['avg_duration_h']}h ({m['avg_bars_held']} H1 bars held)")
        A(f"- best year {m['best_year'][0]} ({f(m['best_year'][1])}R), worst year "
          f"{m['worst_year'][0]} ({f(m['worst_year'][1])}R)")
        er = run.get("exit_reasons", {})
        A(f"- exit reasons: " + ", ".join(f"{k} {v}" for k, v in er.items()))
        A("")
        A("Yearly R (CM2) / equity % by year:")
        A("")
        A("| year | R | equity % |")
        A("|---|---|---|")
        ypct = run["equity"].get("yearly_pct", {})
        for y in sorted(m["yearly_r"], key=int):
            A(f"| {y} | {f(m['yearly_r'][y])} | {f(ypct.get(str(y), ypct.get(y)))} |")
        A("")
        A("Long vs short (CM2):")
        A("")
        A("| side | trades | win% | exp R | total R | PF | maxDD R |")
        A("|---|---|---|---|---|---|---|")
        for side in ("long", "short"):
            sm = sr["by_side"][side]
            if sm.get("n", 0) == 0:
                A(f"| {side} | 0 | - | - | - | - | - |")
            else:
                A(f"| {side} | {sm['n']} | {pct(sm['win_rate'])} "
                  f"| {f(sm['expectancy_r'], 3)} | {f(sm['total_r'])} "
                  f"| {f(sm['pf'], 2)} | {f(sm['maxdd_r'])} |")
        A("")
        mon = sr.get("monthly_r_cm2", {})
        if mon:
            A("Monthly R (CM2):")
            A("")
            months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                      "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
            A("| year | " + " | ".join(months) + " |")
            A("|" + "---|" * 13)
            for y in sorted(mon, key=lambda v: int(float(v))):
                row = mon[y]
                cells = []
                for mo in months:
                    v = row.get(mo)
                    cells.append("-" if v is None or (isinstance(v, float) and v != v)
                                 else f"{v:+.1f}")
                A(f"| {int(float(y))} | " + " | ".join(cells) + " |")
            A("")

    # ------------------------------------------------ section 27
    A("## 5. Section-27 score-bucket report (CM2, 0.25%)")
    A("")
    A("Entry gates force admitted trades into: trend/comp/exp in 3-5, chop/fake in 0-2, "
      "net regime in 5-15 — so several spec buckets are empty BY CONSTRUCTION (that is "
      "the filter working, not missing data). Net-regime buckets are 5-7 / 8-10 / 11-15 "
      "(spec's 0-1/2-3/4-5 cannot hold a 5-15 quantity; documented in ASSUMPTIONS.md).")
    A("")
    A("### Pooled (all symbols)")
    A("")
    _bucket_tables(A, st.get("pooled_buckets_cm2", {}))
    for s in SYMS:
        bk = st["symbols"][s].get("buckets_cm2", {})
        if not bk:
            continue
        A(f"### {s}")
        A("")
        _bucket_tables(A, bk)

    # ------------------------------------------------ section 29
    A("## 6. Section-29 failure analysis (losers under CM2, 0.25%)")
    A("")
    A("| symbol | losers | share | most common failure | breakdown (n, R) |")
    A("|---|---|---|---|---|")
    for s in SYMS:
        fr = st["symbols"][s].get("failures_cm2", {})
        if not fr:
            A(f"| {s} | 0 | - | - | - |")
            continue
        parts = []
        for k, v in fr.items():
            if k in ("most_common", "n_losers", "loser_share"):
                continue
            parts.append(f"{k.split(' ')[0]}: {v['n']} ({v['total_r']:+.1f}R)")
        A(f"| {s} | {fr.get('n_losers', 0)} | {pct(fr.get('loser_share'))} "
          f"| {fr.get('most_common', '-')} | {'; '.join(parts)} |")
    pf_ = st.get("pooled_failures_cm2", {})
    if pf_:
        parts = [f"{k.split(' ')[0]}: {v['n']} ({v['total_r']:+.1f}R)"
                 for k, v in pf_.items()
                 if k not in ("most_common", "n_losers", "loser_share")]
        A(f"| ALL | {pf_.get('n_losers', 0)} | {pct(pf_.get('loser_share'))} "
          f"| {pf_.get('most_common', '-')} | {'; '.join(parts)} |")
    A("")
    A("Failure key: 1 immediate fakeout (closed back inside range); 2 no follow-through "
      "(time stop); 3 stopped before +1.5R; 4 breakeven stop after +1.5R; 5 runner gave "
      "back after +3R; 6 gross winner destroyed by cost/slippage; 0 end-of-data mark.")
    A("")

    (OUT / "RESULTS_A.md").write_text("\n".join(L), encoding="utf-8")
    print(f"-> wrote {OUT / 'RESULTS_A.md'} ({len(L)} lines)")


def _bucket_tables(A, bk: dict) -> None:
    label = {"trend": "Trend (side's score)", "comp_score": "Compression",
             "exp_score": "Expansion", "chop_score": "Chop", "fake_score": "Fakeout",
             "net_regime": "Net Regime"}
    for dim in ("trend", "comp_score", "exp_score", "chop_score", "fake_score",
                "net_regime"):
        rep = bk.get(dim)
        if not rep:
            continue
        A(f"**{label[dim]}**")
        A("")
        A("| bucket | n | total R | win% | PF | maxDD R |")
        A("|---|---|---|---|---|---|")
        order = (["5-7", "8-10", "11-15"] if dim == "net_regime"
                 else ["0-1", "2-3", "4-5"])
        for b in order:
            v = rep.get(b)
            if v is None:
                A(f"| {b} | 0 | - | - | - | - |")
            else:
                pfv = v["pf"]
                A(f"| {b} | {v['n']} | {v['total_r']:+.2f} | {v['win_rate'] * 100:.0f}% "
                  f"| {pfv if pfv != float('inf') else 'inf'} | {v['maxdd_r']} |")
        A("")


if __name__ == "__main__":
    main()
