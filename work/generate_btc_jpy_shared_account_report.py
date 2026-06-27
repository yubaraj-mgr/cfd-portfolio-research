from __future__ import annotations

import math
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
OUT = ROOT / "outputs"
BTC_LEDGER = OUT / "btc_long_short_report_trade_ledger.csv"
JPY_LEDGER = OUT / "jpy_cfd_10k_trade_ledger.csv"


# Easy PowerShell edit area.
INITIAL_CAPITAL = float(os.getenv("INITIAL_CAPITAL", "10000"))
RISK_PER_TRADE = os.getenv("RISK_PER_TRADE", "0.5%")
AUTO_OPEN_PDF = os.getenv("AUTO_OPEN_PDF", "1") not in {"0", "false", "False", "no", "No"}
PDF_FILENAME = os.getenv(
    "PDF_FILENAME", "btc_jpy_shared_10k_institutional_report_final.pdf"
)


def parse_risk(value: str) -> float:
    value = str(value).strip()
    if value.endswith("%"):
        return float(value[:-1]) / 100.0
    return float(value)


RISK_FRACTION = parse_risk(RISK_PER_TRADE)


@dataclass
class OpenTrade:
    trade_id: int
    exit_dt: pd.Timestamp
    r: float
    risk_amount: float


def money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def pct(value: float) -> str:
    return f"{value * 100:,.1f}%"


def num(value: float, digits: int = 2) -> str:
    return f"{value:,.{digits}f}"


def load_ledgers() -> pd.DataFrame:
    btc = pd.read_csv(BTC_LEDGER)
    btc = btc[["module", "side", "entry_dt", "exit_dt", "r"]].copy()
    btc["symbol"] = "BTCUSD.a"
    btc["strategy"] = "BTC_H1_D1_Stacked_Portfolio_EA"

    jpy = pd.read_csv(JPY_LEDGER)
    jpy = jpy[["symbol", "module", "side", "entry_dt", "exit_dt", "r"]].copy()
    jpy["strategy"] = "JPY_ThreePair_LongShort_Portfolio_EA"

    trades = pd.concat([btc, jpy], ignore_index=True)
    trades["entry_dt"] = pd.to_datetime(trades["entry_dt"])
    trades["exit_dt"] = pd.to_datetime(trades["exit_dt"])
    trades["r"] = pd.to_numeric(trades["r"], errors="coerce")
    trades = trades.dropna(subset=["entry_dt", "exit_dt", "r"]).sort_values(
        ["entry_dt", "exit_dt", "strategy", "symbol", "module"]
    )
    trades = trades.reset_index(drop=True)
    trades["trade_id"] = trades.index
    return trades


def simulate_shared_account(trades: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    balance = INITIAL_CAPITAL
    rows = trades.to_dict("records")
    by_entry: dict[pd.Timestamp, list[dict]] = {}
    for row in rows:
        by_entry.setdefault(row["entry_dt"], []).append(row)

    open_trades: list[OpenTrade] = []
    output: dict[int, dict] = {}
    events = sorted(set(trades["entry_dt"]).union(set(trades["exit_dt"])))
    equity_points: list[dict] = []
    max_active_trades = 0
    max_active_risk = 0.0

    for ts in events:
        remaining: list[OpenTrade] = []
        for open_trade in open_trades:
            if open_trade.exit_dt <= ts:
                pnl = open_trade.risk_amount * open_trade.r
                balance += pnl
                output[open_trade.trade_id]["pnl"] = pnl
                output[open_trade.trade_id]["equity_after_exit"] = balance
            else:
                remaining.append(open_trade)
        open_trades = remaining

        for row in by_entry.get(ts, []):
            risk_amount = balance * RISK_FRACTION
            output[row["trade_id"]] = {
                **row,
                "equity_at_entry": balance,
                "risk_amount": risk_amount,
            }
            if row["exit_dt"] <= ts:
                pnl = risk_amount * row["r"]
                balance += pnl
                output[row["trade_id"]]["pnl"] = pnl
                output[row["trade_id"]]["equity_after_exit"] = balance
            else:
                open_trades.append(
                    OpenTrade(
                        trade_id=row["trade_id"],
                        exit_dt=row["exit_dt"],
                        r=float(row["r"]),
                        risk_amount=risk_amount,
                    )
                )

        active_risk = sum(t.risk_amount for t in open_trades)
        max_active_trades = max(max_active_trades, len(open_trades))
        max_active_risk = max(max_active_risk, active_risk / balance if balance else 0.0)
        equity_points.append(
            {
                "dt": ts,
                "closed_equity": balance,
                "active_trades": len(open_trades),
                "active_risk": active_risk,
                "active_risk_pct": active_risk / balance if balance else 0.0,
            }
        )

    ledger = pd.DataFrame([output[i] for i in sorted(output)])
    ledger = ledger.sort_values(["entry_dt", "exit_dt", "trade_id"]).reset_index(drop=True)
    ledger["year"] = ledger["exit_dt"].dt.year
    ledger["month"] = ledger["exit_dt"].dt.to_period("M").astype(str)
    ledger.attrs["max_active_trades"] = max_active_trades
    ledger.attrs["max_active_risk"] = max_active_risk
    return ledger, pd.DataFrame(equity_points)


def drawdown(series: pd.Series) -> pd.Series:
    return series / series.cummax() - 1.0


def summary_metrics(ledger: pd.DataFrame, equity: pd.DataFrame) -> dict:
    pnl = ledger["pnl"]
    wins = ledger[ledger["pnl"] > 0]
    losses = ledger[ledger["pnl"] < 0]
    gross_profit = wins["pnl"].sum()
    gross_loss = losses["pnl"].sum()
    start = ledger["entry_dt"].min()
    end = ledger["exit_dt"].max()
    years = max((end - start).days / 365.25, 1 / 365.25)
    final = float(equity["closed_equity"].iloc[-1])
    total_return = final / INITIAL_CAPITAL - 1
    cagr = (final / INITIAL_CAPITAL) ** (1 / years) - 1
    dd = drawdown(equity["closed_equity"])
    return {
        "initial": INITIAL_CAPITAL,
        "final": final,
        "net": final - INITIAL_CAPITAL,
        "return": total_return,
        "cagr": cagr,
        "trades": len(ledger),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": len(wins) / len(ledger) if len(ledger) else 0,
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "profit_factor": gross_profit / abs(gross_loss) if gross_loss else math.inf,
        "max_dd": float(dd.min()),
        "avg_r": float(ledger["r"].mean()),
        "sum_r": float(ledger["r"].sum()),
        "avg_trade": float(pnl.mean()),
        "best_trade": float(pnl.max()),
        "worst_trade": float(pnl.min()),
        "start": start,
        "end": end,
        "max_active_trades": ledger.attrs["max_active_trades"],
        "max_active_risk": ledger.attrs["max_active_risk"],
    }


def grouped_table(ledger: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows = []
    for key, group in ledger.groupby(group_cols, sort=True):
        if not isinstance(key, tuple):
            key = (key,)
        wins = (group["pnl"] > 0).sum()
        losses = (group["pnl"] < 0).sum()
        gp = group.loc[group["pnl"] > 0, "pnl"].sum()
        gl = group.loc[group["pnl"] < 0, "pnl"].sum()
        rows.append(
            {
                **{col: value for col, value in zip(group_cols, key)},
                "Trades": len(group),
                "Win %": wins / len(group) if len(group) else 0,
                "Sum R": group["r"].sum(),
                "P&L": group["pnl"].sum(),
                "Avg R": group["r"].mean(),
                "PF": gp / abs(gl) if gl else math.inf,
            }
        )
    return pd.DataFrame(rows).sort_values("P&L", ascending=False)


def yearly_table(ledger: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year, group in ledger.groupby("year"):
        rows.append(
            {
                "Year": int(year),
                "Trades": len(group),
                "Win %": (group["pnl"] > 0).mean(),
                "Sum R": group["r"].sum(),
                "P&L": group["pnl"].sum(),
            }
        )
    return pd.DataFrame(rows)


def style_sheet():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="TitleCenter",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=20,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#111827"),
            spaceAfter=8,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Section",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            textColor=colors.HexColor("#111827"),
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="BodySmall",
            parent=styles["BodyText"],
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#374151"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="Right",
            parent=styles["BodyText"],
            alignment=TA_RIGHT,
            fontSize=8,
        )
    )
    return styles


def add_page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#6B7280"))
    canvas.drawRightString(10.8 * inch, 0.35 * inch, f"Page {doc.page}")
    canvas.restoreState()


def make_table(data, widths=None, header=True):
    table = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    cmds = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", 7.2),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D1D5DB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        cmds += [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 7.5),
        ]
    table.setStyle(TableStyle(cmds))
    return table


def make_pdf(path: Path, ledger: pd.DataFrame, equity: pd.DataFrame) -> None:
    styles = style_sheet()
    metrics = summary_metrics(ledger, equity)
    by_strategy = grouped_table(ledger, ["strategy"])
    by_symbol = grouped_table(ledger, ["symbol"])
    by_side = grouped_table(ledger, ["side"])
    by_module = grouped_table(ledger, ["strategy", "symbol", "module", "side"])
    years = yearly_table(ledger)

    doc = SimpleDocTemplate(
        str(path),
        pagesize=landscape(A4),
        leftMargin=0.42 * inch,
        rightMargin=0.42 * inch,
        topMargin=0.42 * inch,
        bottomMargin=0.48 * inch,
    )
    story = []
    story.append(Paragraph("BTC + JPY Shared CFD Account Report", styles["TitleCenter"]))
    story.append(
        Paragraph(
            "BTC_H1_D1_Stacked_Portfolio_EA and JPY_ThreePair_LongShort_Portfolio_EA | one shared account | every setup accepted | no open-trade cap",
            styles["BodySmall"],
        )
    )
    story.append(Spacer(1, 8))

    overview = [
        ["Initial capital", money(metrics["initial"]), "Final equity", money(metrics["final"]), "Net profit", money(metrics["net"])],
        ["Total return", pct(metrics["return"]), "CAGR", pct(metrics["cagr"]), "Max closed DD", pct(metrics["max_dd"])],
        ["Total trades", f"{metrics['trades']:,}", "Win rate", pct(metrics["win_rate"]), "Profit factor", num(metrics["profit_factor"], 2)],
        ["Gross profit", money(metrics["gross_profit"]), "Gross loss", money(metrics["gross_loss"]), "Avg trade", money(metrics["avg_trade"])],
        ["Sum R", num(metrics["sum_r"], 2), "Avg R", num(metrics["avg_r"], 3), "Risk per trade", pct(RISK_FRACTION)],
        ["Max active trades", f"{metrics['max_active_trades']:,}", "Max active risk", pct(metrics["max_active_risk"]), "Period", f"{metrics['start']:%Y-%m-%d} to {metrics['end']:%Y-%m-%d}"],
    ]
    story.append(make_table(overview, widths=[1.25 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 1.4 * inch], header=False))

    story.append(Paragraph("Methodology", styles["Section"]))
    story.append(
        Paragraph(
            "The report combines the verified BTC and JPY trade ledgers into one shared CFD account. "
            "Each new trade risks 0.5% of then-current closed equity. Positions are not capped, so all strategy signals are accepted. "
            "Results are gross of commission, swap, slippage and live spread effects, and should be treated as strategy-logic research rather than broker-exact execution.",
            styles["BodySmall"],
        )
    )

    def formatted_group(df: pd.DataFrame, cols: list[str]) -> list[list[str]]:
        header = cols + ["Trades", "Win %", "Sum R", "P&L", "Avg R", "PF"]
        data = [header]
        for _, r in df.iterrows():
            row = [str(r[c]) for c in cols]
            row += [
                f"{int(r['Trades']):,}",
                pct(r["Win %"]),
                num(r["Sum R"], 2),
                money(r["P&L"]),
                num(r["Avg R"], 3),
                num(r["PF"], 2) if math.isfinite(r["PF"]) else "inf",
            ]
            data.append(row)
        return data

    story.append(Paragraph("Strategy Allocation Results", styles["Section"]))
    story.append(make_table(formatted_group(by_strategy, ["strategy"]), widths=[2.9 * inch, 0.75 * inch, 0.75 * inch, 0.75 * inch, 1.0 * inch, 0.75 * inch, 0.65 * inch]))

    story.append(Paragraph("Symbol And Side Breakdown", styles["Section"]))
    side_symbol = grouped_table(ledger, ["symbol", "side"])
    story.append(make_table(formatted_group(side_symbol, ["symbol", "side"]), widths=[1.1 * inch, 0.75 * inch, 0.7 * inch, 0.7 * inch, 0.75 * inch, 1.0 * inch, 0.75 * inch, 0.65 * inch]))

    story.append(PageBreak())
    story.append(Paragraph("Yearly Performance", styles["TitleCenter"]))
    yd = [["Year", "Trades", "Win %", "Sum R", "P&L"]]
    for _, r in years.iterrows():
        yd.append([str(int(r["Year"])), f"{int(r['Trades']):,}", pct(r["Win %"]), num(r["Sum R"], 2), money(r["P&L"])])
    story.append(make_table(yd, widths=[0.7 * inch, 0.8 * inch, 0.8 * inch, 0.9 * inch, 1.1 * inch]))

    story.append(PageBreak())
    story.append(Paragraph("Module Detail", styles["TitleCenter"]))
    md = formatted_group(by_module, ["strategy", "symbol", "module", "side"])
    story.append(make_table(md, widths=[2.35 * inch, 0.75 * inch, 2.05 * inch, 0.55 * inch, 0.58 * inch, 0.65 * inch, 0.72 * inch, 0.9 * inch, 0.62 * inch, 0.6 * inch]))

    story.append(PageBreak())
    story.append(Paragraph("Risk Notes", styles["TitleCenter"]))
    notes = [
        "This is a shared-balance compounding simulation. It is more aggressive than separated sleeves because a winner in one strategy increases risk size for later trades in both strategies.",
        "No open-trade cap means overlapping signals can stack. The highest observed active exposure is shown in the overview as active risk before stop distance, not margin usage.",
        "Leverage 1:500 affects margin availability, not the R-multiple edge. This report models risk by stop distance, assuming position sizing can be executed as intended.",
        "Broker-real results can differ because the source ledgers are candle/R simulations. MT5 spread, swap, commission, slippage, quote gaps and fill rules must still be validated.",
    ]
    for n in notes:
        story.append(Paragraph(f"- {n}", styles["BodySmall"]))
        story.append(Spacer(1, 4))

    top_cols = ["strategy", "symbol", "module", "side", "entry_dt", "exit_dt", "r", "pnl", "equity_after_exit"]
    sample = ledger.sort_values("pnl", ascending=False).head(15)[top_cols]
    sample_data = [["Strategy", "Symbol", "Module", "Side", "Entry", "Exit", "R", "P&L", "Equity After"]]
    for _, r in sample.iterrows():
        sample_data.append(
            [
                str(r["strategy"]).replace("_", " "),
                str(r["symbol"]),
                str(r["module"]),
                str(r["side"]),
                f"{r['entry_dt']:%Y-%m-%d}",
                f"{r['exit_dt']:%Y-%m-%d}",
                num(r["r"], 2),
                money(r["pnl"]),
                money(r["equity_after_exit"]),
            ]
        )
    story.append(Paragraph("Largest Winners", styles["Section"]))
    story.append(make_table(sample_data, widths=[1.75 * inch, 0.7 * inch, 1.85 * inch, 0.45 * inch, 0.72 * inch, 0.72 * inch, 0.45 * inch, 0.85 * inch, 0.95 * inch]))

    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    trades = load_ledgers()
    ledger, equity = simulate_shared_account(trades)

    ledger_out = OUT / "btc_jpy_shared_10k_trade_ledger.csv"
    equity_out = OUT / "btc_jpy_shared_10k_equity.csv"
    strategy_out = OUT / "btc_jpy_shared_10k_strategy_summary.csv"
    symbol_out = OUT / "btc_jpy_shared_10k_symbol_summary.csv"
    module_out = OUT / "btc_jpy_shared_10k_module_summary.csv"
    pdf_out = OUT / PDF_FILENAME

    ledger.to_csv(ledger_out, index=False)
    equity.to_csv(equity_out, index=False)
    grouped_table(ledger, ["strategy"]).to_csv(strategy_out, index=False)
    grouped_table(ledger, ["symbol", "side"]).to_csv(symbol_out, index=False)
    grouped_table(ledger, ["strategy", "symbol", "module", "side"]).to_csv(module_out, index=False)
    make_pdf(pdf_out, ledger, equity)

    metrics = summary_metrics(ledger, equity)
    print(f"Trades: {metrics['trades']}")
    print(f"Final equity: {metrics['final']:.2f}")
    print(f"Net profit: {metrics['net']:.2f}")
    print(f"Total return: {metrics['return']:.4f}")
    print(f"Max closed DD: {metrics['max_dd']:.4f}")
    print(f"Profit factor: {metrics['profit_factor']:.4f}")
    print(f"Max active trades: {metrics['max_active_trades']}")
    print(f"Max active risk: {metrics['max_active_risk']:.4f}")
    print(f"PDF: {pdf_out}")

    if AUTO_OPEN_PDF:
        try:
            os.startfile(pdf_out)  # type: ignore[attr-defined]
        except Exception:
            pass


if __name__ == "__main__":
    main()
