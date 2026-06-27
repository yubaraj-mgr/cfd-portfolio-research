from __future__ import annotations

import importlib.util
import math
import subprocess
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
WORK = ROOT / "work"
OUT = ROOT / "outputs"
PDF_OUT = OUT / "non_filter_1to7_institutional_report.pdf"
LEDGER_OUT = OUT / "non_filter_1to7_trade_ledger.csv"
EQUITY_OUT = OUT / "non_filter_1to7_equity.csv"
MODULE_OUT = OUT / "non_filter_1to7_module_summary.csv"
YEARLY_OUT = OUT / "non_filter_1to7_yearly_summary.csv"

RR_TARGET = 7.0
INITIAL_CAPITAL = 10_000.0
RISK_FRACTION = 0.005


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def pct(value: float) -> str:
    return f"{value * 100:,.1f}%"


def num(value: float, digits: int = 2) -> str:
    return f"{value:,.{digits}f}"


def max_drawdown(series: pd.Series) -> pd.Series:
    return series / series.cummax() - 1.0


def styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle(name="TitleCenter", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=19, alignment=TA_CENTER, textColor=colors.HexColor("#0f172a"), spaceAfter=8))
    ss.add(ParagraphStyle(name="SubtitleCenter", parent=ss["BodyText"], fontSize=8.8, alignment=TA_CENTER, textColor=colors.HexColor("#334155"), leading=11))
    ss.add(ParagraphStyle(name="Section", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=12, textColor=colors.HexColor("#0f172a"), spaceBefore=8, spaceAfter=5))
    ss.add(ParagraphStyle(name="BodySmall", parent=ss["BodyText"], fontSize=8.2, leading=10.5, textColor=colors.HexColor("#334155")))
    ss.add(ParagraphStyle(name="Note", parent=ss["BodyText"], fontSize=7.6, leading=9.2, textColor=colors.HexColor("#475569")))
    return ss


def table(data, widths=None, header=True, right_cols=None):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    cmds = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", 7.1),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        cmds += [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.3),
        ]
    if right_cols:
        for col in right_cols:
            cmds.append(("ALIGN", (col, 1 if header else 0), (col, -1), "RIGHT"))
    for r in range(1 if header else 0, len(data)):
        if r % 2 == 0:
            cmds.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#f8fafc")))
    t.setStyle(TableStyle(cmds))
    return t


def run_backtest():
    rr = load_module("rr_sweep_all_unique_portfolio_report", WORK / "rr_sweep_all_unique_portfolio.py")
    rr.INITIAL_CAPITAL = INITIAL_CAPITAL
    rr.RISK_FRACTION = RISK_FRACTION

    trades = rr.all_trades(RR_TARGET)
    ledger, equity = rr.simulate_shared(trades)
    ledger["entry_dt"] = pd.to_datetime(ledger["entry_dt"])
    ledger["exit_dt"] = pd.to_datetime(ledger["exit_dt"])
    equity["dt"] = pd.to_datetime(equity["dt"])
    ledger["hold_hours"] = (ledger["exit_dt"] - ledger["entry_dt"]).dt.total_seconds() / 3600.0
    ledger["year"] = ledger["exit_dt"].dt.year
    equity["drawdown"] = max_drawdown(equity["closed_equity"])
    return ledger, equity


def summary_metrics(ledger: pd.DataFrame, equity: pd.DataFrame) -> dict:
    final = float(equity["closed_equity"].iloc[-1])
    start = ledger["entry_dt"].min()
    end = ledger["exit_dt"].max()
    years = max((end - start).days / 365.25, 1 / 365.25)
    wins = ledger[ledger["pnl"] > 0]
    losses = ledger[ledger["pnl"] < 0]
    gross_profit = float(wins["pnl"].sum())
    gross_loss = float(losses["pnl"].sum())
    return {
        "initial": INITIAL_CAPITAL,
        "final": final,
        "net": final - INITIAL_CAPITAL,
        "total_return": final / INITIAL_CAPITAL - 1,
        "cagr": (final / INITIAL_CAPITAL) ** (1 / years) - 1,
        "trades": len(ledger),
        "win_rate": float((ledger["pnl"] > 0).mean()),
        "profit_factor": gross_profit / abs(gross_loss) if gross_loss else math.inf,
        "sum_r": float(ledger["r"].sum()),
        "avg_r": float(ledger["r"].mean()),
        "max_closed_dd": float(equity["drawdown"].min()),
        "max_closed_dd_abs": float((equity["closed_equity"] - equity["closed_equity"].cummax()).min()),
        "max_active": int(ledger.attrs["max_active"]),
        "avg_hold": float(ledger["hold_hours"].mean()),
        "median_hold": float(ledger["hold_hours"].median()),
        "p90_hold": float(ledger["hold_hours"].quantile(0.90)),
        "under_24": float((ledger["hold_hours"] <= 24).mean()),
        "under_48": float((ledger["hold_hours"] <= 48).mean()),
        "period": f"{start.date()} to {end.date()}",
    }


def grouped(ledger: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    rows = []
    for key, g in ledger.groupby(cols, sort=True):
        if not isinstance(key, tuple):
            key = (key,)
        gp = g.loc[g["pnl"] > 0, "pnl"].sum()
        gl = g.loc[g["pnl"] < 0, "pnl"].sum()
        rows.append(
            {
                **{col: key[i] for i, col in enumerate(cols)},
                "Trades": len(g),
                "Win %": (g["pnl"] > 0).mean(),
                "Sum R": g["r"].sum(),
                "P&L": g["pnl"].sum(),
                "Avg R": g["r"].mean(),
                "PF": gp / abs(gl) if gl else math.inf,
                "Avg Hold": g["hold_hours"].mean(),
            }
        )
    return pd.DataFrame(rows)


def make_pdf(ledger: pd.DataFrame, equity: pd.DataFrame) -> None:
    ss = styles()
    m = summary_metrics(ledger, equity)
    by_strategy = grouped(ledger, ["strategy"]).sort_values("P&L", ascending=False)
    by_module = grouped(ledger, ["strategy", "symbol", "module", "side"]).sort_values("P&L", ascending=False)
    by_symbol = grouped(ledger, ["symbol", "side"]).sort_values("P&L", ascending=False)
    yearly = grouped(ledger, ["year"]).sort_values("year")

    doc = SimpleDocTemplate(str(PDF_OUT), pagesize=landscape(A4), leftMargin=0.42 * inch, rightMargin=0.42 * inch, topMargin=0.38 * inch, bottomMargin=0.42 * inch)
    story = []
    story.append(Paragraph("Non-Filter Portfolio - 1:7 RR Institutional Report", ss["TitleCenter"]))
    story.append(Paragraph("BTC + JPY basket + US500 + USTEC + XAUUSD | all modules enabled | shared account compounding | fixed 7R target", ss["SubtitleCenter"]))
    story.append(Spacer(1, 8))

    overview = [
        ["Initial capital", money(m["initial"]), "Final equity", money(m["final"]), "Net profit", money(m["net"])],
        ["Total return", pct(m["total_return"]), "CAGR", pct(m["cagr"]), "Max closed DD", pct(m["max_closed_dd"])],
        ["Total trades", f"{m['trades']:,}", "Win rate", pct(m["win_rate"]), "Profit factor", num(m["profit_factor"], 2)],
        ["Sum R", num(m["sum_r"], 2), "Avg R", num(m["avg_r"], 3), "Risk per trade", pct(RISK_FRACTION)],
        ["Max active trades", str(m["max_active"]), "Avg hold", f"{m['avg_hold']:.1f}h", "Period", m["period"]],
        ["Median hold", f"{m['median_hold']:.1f}h", "90% hold under", f"{m['p90_hold']:.1f}h", "Under 48h", pct(m["under_48"])],
    ]
    story.append(table(overview, widths=[1.25 * inch, 1.25 * inch, 1.15 * inch, 1.25 * inch, 1.15 * inch, 1.45 * inch], header=False))

    story.append(Paragraph("Methodology", ss["Section"]))
    story.append(Paragraph(
        "This report re-simulates every enabled non-filter module at a uniform 7R target. Entries are rebuilt from the original H1/D1 candle logic, so trade exits and later entries can change versus lower-RR versions. Results are a clean Python shared-account backtest, gross of spread, commission, swap, slippage, missed fills and gap-through-stop effects.",
        ss["BodySmall"],
    ))

    story.append(Paragraph("Strategy Allocation", ss["Section"]))
    sd = [["Strategy", "Trades", "Win %", "Sum R", "P&L", "Avg R", "PF", "Avg Hold"]]
    for _, r in by_strategy.iterrows():
        sd.append([r["strategy"], f"{int(r['Trades']):,}", pct(r["Win %"]), num(r["Sum R"], 2), money(r["P&L"]), num(r["Avg R"], 3), num(r["PF"], 2), f"{r['Avg Hold']:.1f}h"])
    story.append(table(sd, widths=[2.75 * inch, 0.62 * inch, 0.62 * inch, 0.72 * inch, 0.9 * inch, 0.6 * inch, 0.55 * inch, 0.75 * inch], right_cols=[1, 2, 3, 4, 5, 6, 7]))

    story.append(Paragraph("Symbol And Side Breakdown", ss["Section"]))
    symd = [["Symbol", "Side", "Trades", "Win %", "Sum R", "P&L", "Avg R", "PF", "Avg Hold"]]
    for _, r in by_symbol.iterrows():
        symd.append([r["symbol"], r["side"], f"{int(r['Trades']):,}", pct(r["Win %"]), num(r["Sum R"], 2), money(r["P&L"]), num(r["Avg R"], 3), num(r["PF"], 2), f"{r['Avg Hold']:.1f}h"])
    story.append(table(symd, widths=[0.9 * inch, 0.55 * inch, 0.62 * inch, 0.62 * inch, 0.72 * inch, 0.9 * inch, 0.6 * inch, 0.55 * inch, 0.75 * inch], right_cols=[2, 3, 4, 5, 6, 7, 8]))

    story.append(PageBreak())
    story.append(Paragraph("Yearly Performance", ss["TitleCenter"]))
    yd = [["Year", "Trades", "Win %", "Sum R", "P&L", "Avg R", "PF"]]
    for _, r in yearly.iterrows():
        yd.append([str(int(r["year"])), f"{int(r['Trades']):,}", pct(r["Win %"]), num(r["Sum R"], 2), money(r["P&L"]), num(r["Avg R"], 3), num(r["PF"], 2)])
    story.append(table(yd, widths=[0.8 * inch, 0.75 * inch, 0.75 * inch, 0.85 * inch, 1.0 * inch, 0.75 * inch, 0.65 * inch], right_cols=[1, 2, 3, 4, 5, 6]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Module Detail", ss["Section"]))
    md = [["Strategy", "Symbol", "Module", "Side", "Trades", "Win %", "Sum R", "P&L", "Avg R", "PF", "Avg Hold"]]
    for _, r in by_module.iterrows():
        md.append([r["strategy"], r["symbol"], r["module"], r["side"], f"{int(r['Trades']):,}", pct(r["Win %"]), num(r["Sum R"], 2), money(r["P&L"]), num(r["Avg R"], 3), num(r["PF"], 2), f"{r['Avg Hold']:.1f}h"])
    story.append(table(md, widths=[1.75 * inch, 0.72 * inch, 1.85 * inch, 0.48 * inch, 0.52 * inch, 0.58 * inch, 0.68 * inch, 0.82 * inch, 0.55 * inch, 0.5 * inch, 0.62 * inch], right_cols=[4, 5, 6, 7, 8, 9, 10]))

    story.append(PageBreak())
    story.append(Paragraph("Risk Notes", ss["TitleCenter"]))
    notes = [
        "The max drawdown shown is closed-equity drawdown. Live floating drawdown can be worse while several positions are open.",
        "At 0.5% risk and max 6 active trades, simultaneous open stop-risk can reach roughly 3% before slippage, spread widening or gap risk.",
        "7R depends heavily on retaining occasional large winners. Missed fills, execution delays, or premature closes can hurt more than they would at 1R or 2R.",
        "The holding profile is still relatively short: average hold is around one day and most trades close inside two days, so swap is likely secondary to spread, commission and slippage.",
        "This is not financial advice. Treat the report as a research artifact and validate forward on demo/VPS before using real capital.",
    ]
    for n in notes:
        story.append(Paragraph("- " + n, ss["Note"]))
        story.append(Spacer(1, 4))

    doc.build(story)


def export_csvs(ledger: pd.DataFrame, equity: pd.DataFrame) -> None:
    by_module = grouped(ledger, ["strategy", "symbol", "module", "side"]).sort_values("P&L", ascending=False)
    yearly = grouped(ledger, ["year"]).sort_values("year")
    ledger.to_csv(LEDGER_OUT, index=False)
    equity.to_csv(EQUITY_OUT, index=False)
    by_module.to_csv(MODULE_OUT, index=False)
    yearly.to_csv(YEARLY_OUT, index=False)


def render_check() -> None:
    pdftoppm = Path(r"C:\Users\yubar\.cache\codex-runtimes\codex-primary-runtime\dependencies\bin\pdftoppm.exe")
    if not pdftoppm.exists():
        return
    preview_dir = OUT / "non_filter_1to7_pdf_preview"
    preview_dir.mkdir(parents=True, exist_ok=True)
    prefix = preview_dir / "page"
    subprocess.run([str(pdftoppm), "-png", "-r", "120", str(PDF_OUT), str(prefix)], check=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ledger, equity = run_backtest()
    export_csvs(ledger, equity)
    make_pdf(ledger, equity)
    render_check()
    m = summary_metrics(ledger, equity)
    print(f"PDF: {PDF_OUT}")
    print(f"Trades: {m['trades']:,}")
    print(f"Final equity: {money(m['final'])}")
    print(f"Max closed DD: {pct(m['max_closed_dd'])}")
    print(f"Win rate: {pct(m['win_rate'])}")
    print(f"Profit factor: {num(m['profit_factor'], 2)}")
    print(f"Avg hold: {m['avg_hold']:.1f}h")


if __name__ == "__main__":
    main()
