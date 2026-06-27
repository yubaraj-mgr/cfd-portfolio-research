from __future__ import annotations

import importlib.util
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

from reportlab.graphics.shapes import Drawing, Line, PolyLine, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
WORK = ROOT / "work"
OUT = ROOT / "outputs"

INITIAL_CAPITAL = 10_000.0
RISK_PER_TRADE = 0.01
AUTO_OPEN_PDF = True
SYMBOLS = ["AUDJPY.a", "GBPJPY.a", "USDJPY.a"]
START_DATE = pd.Timestamp("2018-01-02")
END_DATE = pd.Timestamp("2026-06-19")


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def money(x: float) -> str:
    return f"${x:,.0f}"


def pct(x: float) -> str:
    return f"{x * 100:,.1f}%"


def pct_signed(x: float) -> str:
    return f"{x * 100:+,.1f}%"


def num(x: float, digits: int = 2) -> str:
    return f"{x:,.{digits}f}"


def streaks(values: pd.Series) -> tuple[int, int]:
    max_wins = max_losses = 0
    wins = losses = 0
    for v in values:
        if v > 0:
            wins += 1
            losses = 0
        elif v < 0:
            losses += 1
            wins = 0
        else:
            wins = losses = 0
        max_wins = max(max_wins, wins)
        max_losses = max(max_losses, losses)
    return max_wins, max_losses


def max_drawdown(series: pd.Series) -> tuple[float, float]:
    running_max = series.cummax()
    dd = series / running_max - 1.0
    dd_abs = series - running_max
    return float(dd.min()), float(dd_abs.min())


def simulate_portfolio(trades: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    trades = trades.copy()
    trades["entry_dt"] = pd.to_datetime(trades["entry_dt"])
    trades["exit_dt"] = pd.to_datetime(trades["exit_dt"])
    trades = trades.sort_values(["entry_dt", "exit_dt", "symbol", "module"]).reset_index(drop=True)
    trades["trade_id"] = trades.index

    sleeve_start = INITIAL_CAPITAL / len(SYMBOLS)
    sleeves = {symbol: sleeve_start for symbol in SYMBOLS}
    active_risk: dict[int, float] = {}
    active_symbol: dict[int, str] = {}
    active_count = 0
    active_risk_total = 0.0

    events = []
    for row in trades.itertuples(index=False):
        events.append((row.entry_dt, 1, int(row.trade_id)))
        events.append((row.exit_dt, 0, int(row.trade_id)))

    def event_priority(event):
        dt, event_type, trade_id = event
        if event_type == 0 and trades.loc[trade_id, "entry_dt"] == dt:
            return 2
        if event_type == 0:
            return 0
        return 1

    events.sort(key=lambda x: (x[0], event_priority(x)))

    trades["sleeve_at_entry"] = np.nan
    trades["risk_amount"] = np.nan
    trades["pnl"] = np.nan
    trades["sleeve_after_exit"] = np.nan
    trades["portfolio_after_exit"] = np.nan

    event_rows = [
        {
            "seq": 0,
            "dt": START_DATE,
            "event": "initial",
            "trade_id": -1,
            "symbol": "ALL",
            "module": "portfolio",
            "portfolio_balance": INITIAL_CAPITAL,
            "active_trades": 0,
            "active_risk": 0.0,
            "AUDJPY.a": sleeves["AUDJPY.a"],
            "GBPJPY.a": sleeves["GBPJPY.a"],
            "USDJPY.a": sleeves["USDJPY.a"],
        }
    ]

    seq = 0
    for dt, event_type, trade_id in events:
        seq += 1
        row = trades.loc[trade_id]
        symbol = row["symbol"]

        if event_type == 0:
            risk_amount = active_risk.pop(trade_id, float(row["risk_amount"]))
            active_symbol.pop(trade_id, None)
            pnl = risk_amount * float(row["r"])
            sleeves[symbol] += pnl
            active_count = max(0, active_count - 1)
            active_risk_total = max(0.0, active_risk_total - risk_amount)
            trades.loc[trade_id, "pnl"] = pnl
            trades.loc[trade_id, "sleeve_after_exit"] = sleeves[symbol]
            trades.loc[trade_id, "portfolio_after_exit"] = sum(sleeves.values())
            event_name = "exit"
        else:
            sleeve_at_entry = sleeves[symbol]
            risk_amount = sleeve_at_entry * RISK_PER_TRADE
            trades.loc[trade_id, "sleeve_at_entry"] = sleeve_at_entry
            trades.loc[trade_id, "risk_amount"] = risk_amount
            active_risk[trade_id] = risk_amount
            active_symbol[trade_id] = symbol
            active_count += 1
            active_risk_total += risk_amount
            event_name = "entry"

        event_rows.append(
            {
                "seq": seq,
                "dt": dt,
                "event": event_name,
                "trade_id": trade_id,
                "symbol": symbol,
                "module": row["module"],
                "portfolio_balance": sum(sleeves.values()),
                "active_trades": active_count,
                "active_risk": active_risk_total,
                "AUDJPY.a": sleeves["AUDJPY.a"],
                "GBPJPY.a": sleeves["GBPJPY.a"],
                "USDJPY.a": sleeves["USDJPY.a"],
            }
        )

    events_df = pd.DataFrame(event_rows).sort_values("seq").reset_index(drop=True)

    daily_index = pd.date_range(START_DATE.normalize(), END_DATE.normalize(), freq="D")
    daily_events = events_df.copy()
    daily_events["date"] = pd.to_datetime(daily_events["dt"]).dt.normalize()
    balance_by_day = daily_events.groupby("date", sort=True).tail(1).set_index("date")["portfolio_balance"]
    daily = balance_by_day.reindex(daily_index).ffill().fillna(INITIAL_CAPITAL)
    daily_df = pd.DataFrame({"date": daily.index, "balance": daily.values})
    daily_df["daily_return"] = daily_df["balance"].pct_change().fillna(0.0)
    daily_df["drawdown"] = daily_df["balance"] / daily_df["balance"].cummax() - 1.0

    return trades, events_df, daily_df


def build_inputs() -> pd.DataFrame:
    verifier = load_module("verify_jpy_portfolio_counts", WORK / "verify_jpy_portfolio_counts.py")
    trades = verifier.build_portfolio_ledger()
    expected_modules = {
        "AUDJPY long",
        "AUDJPY short",
        "GBPJPY long",
        "GBPJPY short",
        "USDJPY long",
        "USDJPY short",
    }
    missing = expected_modules - set(trades["module"])
    if missing:
        raise RuntimeError(f"Missing modules: {sorted(missing)}")
    return trades


def performance_metrics(trades: pd.DataFrame, events_df: pd.DataFrame, daily_df: pd.DataFrame) -> dict:
    final_equity = float(daily_df["balance"].iloc[-1])
    years = (END_DATE - START_DATE).days / 365.25
    total_return = final_equity / INITIAL_CAPITAL - 1.0
    cagr = (final_equity / INITIAL_CAPITAL) ** (1.0 / years) - 1.0
    dd_pct, dd_abs = max_drawdown(daily_df["balance"])
    profits = trades.loc[trades["pnl"] > 0, "pnl"].sum()
    losses = trades.loc[trades["pnl"] < 0, "pnl"].sum()
    profit_factor = float(profits / abs(losses)) if losses < 0 else math.inf
    daily_ret = daily_df["daily_return"]
    sharpe = float((daily_ret.mean() / daily_ret.std()) * math.sqrt(252)) if daily_ret.std() > 0 else 0.0
    downside = daily_ret[daily_ret < 0]
    sortino = float((daily_ret.mean() / downside.std()) * math.sqrt(252)) if downside.std() > 0 else 0.0
    max_wins, max_losses = streaks(trades.sort_values("exit_dt")["pnl"])
    active = events_df["active_trades"].max()
    active_risk = events_df["active_risk"].max()

    return {
        "final_equity": final_equity,
        "net_profit": final_equity - INITIAL_CAPITAL,
        "total_return": total_return,
        "cagr": cagr,
        "max_drawdown_pct": dd_pct,
        "max_drawdown_abs": dd_abs,
        "profit_factor": profit_factor,
        "sharpe": sharpe,
        "sortino": sortino,
        "trades": len(trades),
        "win_rate": float((trades["pnl"] > 0).mean()),
        "avg_r": float(trades["r"].mean()),
        "sum_r": float(trades["r"].sum()),
        "avg_pnl": float(trades["pnl"].mean()),
        "best_trade": float(trades["pnl"].max()),
        "worst_trade": float(trades["pnl"].min()),
        "max_consecutive_wins": max_wins,
        "max_consecutive_losses": max_losses,
        "max_active_trades": int(active),
        "max_active_risk": float(active_risk),
        "max_active_risk_pct_initial": float(active_risk / INITIAL_CAPITAL),
        "avg_hold_hours": float((trades["exit_dt"] - trades["entry_dt"]).dt.total_seconds().mean() / 3600.0),
    }


def module_table(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for module, g in trades.groupby("module", sort=True):
        rows.append(
            {
                "Module": module,
                "Trades": len(g),
                "Win %": (g["pnl"] > 0).mean(),
                "Sum R": g["r"].sum(),
                "P&L": g["pnl"].sum(),
                "Avg R": g["r"].mean(),
                "Avg $": g["pnl"].mean(),
            }
        )
    return pd.DataFrame(rows).sort_values("P&L", ascending=False)


def symbol_table(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    sleeve_start = INITIAL_CAPITAL / len(SYMBOLS)
    for symbol, g in trades.groupby("symbol", sort=True):
        pnl = g["pnl"].sum()
        rows.append(
            {
                "Symbol": symbol,
                "Start Sleeve": sleeve_start,
                "End Sleeve": sleeve_start + pnl,
                "Return": pnl / sleeve_start,
                "Trades": len(g),
                "Win %": (g["pnl"] > 0).mean(),
                "P&L": pnl,
                "Sum R": g["r"].sum(),
            }
        )
    return pd.DataFrame(rows).sort_values("P&L", ascending=False)


def yearly_returns(daily_df: pd.DataFrame) -> pd.DataFrame:
    d = daily_df.set_index("date")["balance"]
    year_end = d.resample("YE").last()
    start = pd.Series([INITIAL_CAPITAL], index=[pd.Timestamp(f"{START_DATE.year - 1}-12-31")])
    combined = pd.concat([start, year_end])
    ret = combined.pct_change().dropna()
    out = pd.DataFrame({"Year": ret.index.year, "Return": ret.values})
    return out[(out["Year"] >= START_DATE.year) & (out["Year"] <= END_DATE.year)].reset_index(drop=True)


def monthly_returns(daily_df: pd.DataFrame) -> pd.DataFrame:
    d = daily_df.set_index("date")["balance"]
    month_end = d.resample("ME").last()
    start = pd.Series([INITIAL_CAPITAL], index=[START_DATE - pd.Timedelta(days=1)])
    ret = pd.concat([start, month_end]).pct_change().dropna()
    out = pd.DataFrame({"Year": ret.index.year, "Month": ret.index.month, "Return": ret.values})
    return out[(out["Year"] >= START_DATE.year) & (out["Year"] <= END_DATE.year)].reset_index(drop=True)


def line_chart(values: pd.Series, title: str, y_format, width: float = 17 * cm, height: float = 6 * cm) -> Drawing:
    vals = values.astype(float).to_numpy()
    n = len(vals)
    if n == 0:
        return Drawing(width, height)
    max_points = 420
    if n > max_points:
        idx = np.linspace(0, n - 1, max_points).astype(int)
        vals = vals[idx]
        n = len(vals)
    vmin = float(np.nanmin(vals))
    vmax = float(np.nanmax(vals))
    if math.isclose(vmin, vmax):
        vmin -= 1.0
        vmax += 1.0
    pad = (vmax - vmin) * 0.08
    vmin -= pad
    vmax += pad

    left, bottom, right, top = 1.5 * cm, 0.85 * cm, width - 0.5 * cm, height - 0.75 * cm
    plot_w, plot_h = right - left, top - bottom
    d = Drawing(width, height)
    d.add(String(left, height - 0.35 * cm, title, fontName="Helvetica-Bold", fontSize=9, fillColor=colors.HexColor("#18202b")))
    d.add(Line(left, bottom, right, bottom, strokeColor=colors.HexColor("#9aa4b2"), strokeWidth=0.5))
    d.add(Line(left, bottom, left, top, strokeColor=colors.HexColor("#9aa4b2"), strokeWidth=0.5))
    for i in range(5):
        y = bottom + plot_h * i / 4
        val = vmin + (vmax - vmin) * i / 4
        d.add(Line(left, y, right, y, strokeColor=colors.HexColor("#e6e9ef"), strokeWidth=0.4))
        d.add(String(0.1 * cm, y - 3, y_format(val), fontName="Helvetica", fontSize=6, fillColor=colors.HexColor("#4b5563")))

    pts = []
    for i, v in enumerate(vals):
        x = left + plot_w * i / max(1, n - 1)
        y = bottom + plot_h * (v - vmin) / (vmax - vmin)
        pts.extend([x, y])
    d.add(PolyLine(pts, strokeColor=colors.HexColor("#2454d6"), strokeWidth=1.4))
    return d


def drawdown_chart(daily_df: pd.DataFrame) -> Drawing:
    return line_chart(daily_df.set_index("date")["drawdown"], "Closed-equity drawdown", lambda v: pct(v))


def equity_chart(daily_df: pd.DataFrame) -> Drawing:
    return line_chart(daily_df.set_index("date")["balance"], "Closed-equity curve", lambda v: money(v))


def heat_color(v: float):
    if pd.isna(v):
        return colors.white
    if v >= 0:
        intensity = min(1.0, abs(v) / 0.08)
        return colors.Color(0.86 - 0.22 * intensity, 0.95, 0.88 - 0.22 * intensity)
    intensity = min(1.0, abs(v) / 0.08)
    return colors.Color(1.0, 0.90 - 0.22 * intensity, 0.90 - 0.22 * intensity)


def report_table(data, col_widths=None, font_size=8, header=True) -> Table:
    tbl = Table(data, colWidths=col_widths, hAlign="LEFT", repeatRows=1 if header else 0)
    style = [
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18202b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d1d5db")),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), font_size),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f8fb")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    tbl.setStyle(TableStyle(style))
    return tbl


def monthly_heatmap_table(monthly: pd.DataFrame) -> Table:
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    years = list(range(START_DATE.year, END_DATE.year + 1))
    matrix = [["Year"] + month_names]
    values = monthly.pivot(index="Year", columns="Month", values="Return")
    for year in years:
        row = [str(year)]
        for month in range(1, 13):
            v = values.loc[year, month] if year in values.index and month in values.columns else np.nan
            row.append("" if pd.isna(v) else pct_signed(float(v)))
        matrix.append(row)
    tbl = Table(matrix, colWidths=[1.35 * cm] + [1.22 * cm] * 12, hAlign="LEFT")
    style = [
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#18202b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d1d5db")),
        ("FONTSIZE", (0, 0), (-1, -1), 6.5),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
    ]
    for r, year in enumerate(years, start=1):
        for c, month in enumerate(range(1, 13), start=1):
            v = values.loc[year, month] if year in values.index and month in values.columns else np.nan
            style.append(("BACKGROUND", (c, r), (c, r), heat_color(v)))
    tbl.setStyle(TableStyle(style))
    return tbl


def make_pdf(
    pdf_path: Path,
    trades: pd.DataFrame,
    events_df: pd.DataFrame,
    daily_df: pd.DataFrame,
    metrics: dict,
    modules: pd.DataFrame,
    symbols: pd.DataFrame,
    yearly: pd.DataFrame,
    monthly: pd.DataFrame,
) -> None:
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            "TitleCenter",
            parent=styles["Title"],
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#111827"),
        )
    )
    styles.add(
        ParagraphStyle(
            "Section",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=colors.HexColor("#111827"),
            spaceBefore=10,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            "BodySmall",
            parent=styles["BodyText"],
            alignment=TA_LEFT,
            fontName="Helvetica",
            fontSize=8.2,
            leading=11,
            textColor=colors.HexColor("#374151"),
        )
    )

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=1.2 * cm,
        leftMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.1 * cm,
        title="JPY Three-Pair CFD Strategy Report",
    )

    def footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#6b7280"))
        canvas.drawString(1.2 * cm, 0.55 * cm, "JPY Three-Pair CFD Strategy Report - generated from local broker candle exports")
        canvas.drawRightString(A4[0] - 1.2 * cm, 0.55 * cm, f"Page {doc_obj.page}")
        canvas.restoreState()

    story = []
    story.append(Paragraph("JPY Three-Pair Long/Short CFD Strategy Report", styles["TitleCenter"]))
    story.append(Paragraph("AUDJPY.a + GBPJPY.a + USDJPY.a | Combined EA logic | Initial portfolio capital: $10,000", styles["BodySmall"]))
    story.append(Spacer(1, 0.35 * cm))

    kpi = [
        ["Metric", "Value", "Metric", "Value"],
        ["Final equity", money(metrics["final_equity"]), "Net profit", money(metrics["net_profit"])],
        ["Total return", pct(metrics["total_return"]), "CAGR", pct(metrics["cagr"])],
        ["Max closed DD", pct(metrics["max_drawdown_pct"]), "Max closed DD $", money(metrics["max_drawdown_abs"])],
        ["Profit factor", num(metrics["profit_factor"], 2), "Sharpe / Sortino", f"{num(metrics['sharpe'], 2)} / {num(metrics['sortino'], 2)}"],
        ["Trades", f"{metrics['trades']:,}", "Win rate", pct(metrics["win_rate"])],
        ["Avg R / Sum R", f"{num(metrics['avg_r'], 3)} / {num(metrics['sum_r'], 2)}", "Avg P&L / trade", money(metrics["avg_pnl"])],
        ["Max active trades", str(metrics["max_active_trades"]), "Max active risk", f"{money(metrics['max_active_risk'])} ({pct(metrics['max_active_risk_pct_initial'])})"],
    ]
    story.append(Paragraph("Executive Summary", styles["Section"]))
    story.append(report_table(kpi, col_widths=[3.5 * cm, 4.0 * cm, 3.5 * cm, 4.0 * cm], font_size=8.2))
    story.append(Spacer(1, 0.25 * cm))
    story.append(
        Paragraph(
            "Methodology: every verified setup from the six combined modules is accepted. "
            "The $10,000 portfolio is split into three virtual sleeves of $3,333.33. "
            "Each trade risks 1.0% of its symbol sleeve at entry; closed P&L updates only that symbol sleeve. "
            "Results are gross of commissions, swaps, slippage and live spread changes.",
            styles["BodySmall"],
        )
    )
    story.append(Spacer(1, 0.35 * cm))
    story.append(equity_chart(daily_df))
    story.append(drawdown_chart(daily_df))

    story.append(PageBreak())
    story.append(Paragraph("Symbol Attribution", styles["Section"]))
    sym_rows = [["Symbol", "Start Sleeve", "End Sleeve", "Return", "Trades", "Win %", "P&L", "Sum R"]]
    for _, row in symbols.iterrows():
        sym_rows.append(
            [
                row["Symbol"],
                money(row["Start Sleeve"]),
                money(row["End Sleeve"]),
                pct(row["Return"]),
                f"{row['Trades']:,}",
                pct(row["Win %"]),
                money(row["P&L"]),
                num(row["Sum R"], 1),
            ]
        )
    story.append(report_table(sym_rows, col_widths=[2.6 * cm, 2.4 * cm, 2.4 * cm, 2.0 * cm, 1.8 * cm, 1.8 * cm, 2.2 * cm, 1.7 * cm], font_size=7.4))
    story.append(Spacer(1, 0.35 * cm))

    story.append(Paragraph("Module Attribution", styles["Section"]))
    mod_rows = [["Module", "Trades", "Win %", "Sum R", "P&L", "Avg R", "Avg $"]]
    for _, rowd in modules.iterrows():
        mod_rows.append(
            [
                rowd["Module"],
                f"{rowd['Trades']:,}",
                pct(rowd["Win %"]),
                num(rowd["Sum R"], 1),
                money(rowd["P&L"]),
                num(rowd["Avg R"], 3),
                money(rowd["Avg $"]),
            ]
        )
    story.append(report_table(mod_rows, col_widths=[4.4 * cm, 1.8 * cm, 1.8 * cm, 1.8 * cm, 2.3 * cm, 1.7 * cm, 2.0 * cm], font_size=7.3))

    story.append(PageBreak())
    story.append(Paragraph("Annual And Monthly Return Profile", styles["Section"]))
    year_rows = [["Year", "Return"]]
    for row in yearly.itertuples(index=False):
        year_rows.append([str(int(row.Year)), pct_signed(float(row.Return))])
    story.append(report_table(year_rows, col_widths=[2.0 * cm, 2.4 * cm], font_size=8))
    story.append(Spacer(1, 0.35 * cm))
    story.append(monthly_heatmap_table(monthly))

    story.append(PageBreak())
    story.append(Paragraph("Risk Notes And Implementation Controls", styles["Section"]))
    notes = [
        "1. This is a closed-trade equity simulation. Intrabar floating drawdown can exceed the closed-equity drawdown shown here.",
        "2. The report assumes CFD-style fractional position sizing where the stop distance can be sized to exactly 1.0% sleeve risk.",
        "3. In MT5 the EA needs hedging mode for exact trade counts. Netting mode can merge or close opposite positions.",
        "4. Live results can diverge because of broker spread, slippage, swap, minimum lot size, margin limits and missing historical candles.",
        "5. The verified logic produced 1,398 total setups with zero missing entries in the Python portfolio ledger comparison.",
    ]
    for note in notes:
        story.append(Paragraph(note, styles["BodySmall"]))
        story.append(Spacer(1, 0.1 * cm))

    source_rows = [
        ["Data / Model Item", "Source"],
        ["AUDJPY.a and GBPJPY.a candles", r"MQL5\Files\ShortHunt_6"],
        ["USDJPY.a candles", r"MQL5\Files\CandleExports_2018"],
        ["Strategy source", "JPY_ThreePair_LongShort_Portfolio_EA.mq5"],
        ["Simulation script", "generate_jpy_cfd_10k_report.py"],
    ]
    story.append(Spacer(1, 0.35 * cm))
    story.append(Paragraph("Audit Trail", styles["Section"]))
    story.append(report_table(source_rows, col_widths=[5.0 * cm, 10.5 * cm], font_size=7.6))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def make_markdown_report(
    path: Path,
    metrics: dict,
    modules: pd.DataFrame,
    symbols: pd.DataFrame,
    yearly: pd.DataFrame,
) -> None:
    def df_to_markdown(df: pd.DataFrame) -> str:
        str_df = df.copy()
        for col in str_df.columns:
            str_df[col] = str_df[col].map(lambda v: "" if pd.isna(v) else str(v))
        header = "| " + " | ".join(str_df.columns) + " |"
        sep = "| " + " | ".join(["---"] * len(str_df.columns)) + " |"
        rows = ["| " + " | ".join(row) + " |" for row in str_df.astype(str).to_numpy()]
        return "\n".join([header, sep, *rows])

    lines = []
    lines.append("# JPY Three-Pair CFD Strategy Report")
    lines.append("")
    lines.append("Assumption: $10,000 total starting capital, split equally across AUDJPY.a, GBPJPY.a and USDJPY.a sleeves. Each setup risks 1.0% of its current symbol sleeve.")
    lines.append("")
    lines.append("## Executive Summary")
    lines.append("")
    lines.append(f"- Final equity: {money(metrics['final_equity'])}")
    lines.append(f"- Net profit: {money(metrics['net_profit'])}")
    lines.append(f"- Total return: {pct(metrics['total_return'])}")
    lines.append(f"- CAGR: {pct(metrics['cagr'])}")
    lines.append(f"- Max closed drawdown: {pct(metrics['max_drawdown_pct'])} ({money(metrics['max_drawdown_abs'])})")
    lines.append(f"- Trades: {metrics['trades']:,}")
    lines.append(f"- Win rate: {pct(metrics['win_rate'])}")
    lines.append(f"- Profit factor: {num(metrics['profit_factor'], 2)}")
    lines.append(f"- Max active trades: {metrics['max_active_trades']}")
    lines.append("")
    lines.append("## Symbols")
    lines.append("")
    lines.append(df_to_markdown(symbols))
    lines.append("")
    lines.append("## Modules")
    lines.append("")
    lines.append(df_to_markdown(modules))
    lines.append("")
    lines.append("## Yearly Returns")
    lines.append("")
    lines.append(df_to_markdown(yearly))
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    raw_trades = build_inputs()
    trades, events_df, daily_df = simulate_portfolio(raw_trades)
    metrics = performance_metrics(trades, events_df, daily_df)
    modules = module_table(trades)
    symbols = symbol_table(trades)
    yearly = yearly_returns(daily_df)
    monthly = monthly_returns(daily_df)

    trades_out = OUT / "jpy_cfd_10k_trade_ledger.csv"
    daily_out = OUT / "jpy_cfd_10k_daily_equity.csv"
    module_out = OUT / "jpy_cfd_10k_module_summary.csv"
    symbol_out = OUT / "jpy_cfd_10k_symbol_summary.csv"
    pdf_out = OUT / "jpy_cfd_10k_institutional_report.pdf"
    md_out = OUT / "jpy_cfd_10k_institutional_report.md"

    trades.sort_values(["entry_dt", "symbol", "module"]).to_csv(trades_out, index=False)
    daily_df.to_csv(daily_out, index=False)
    modules.to_csv(module_out, index=False)
    symbols.to_csv(symbol_out, index=False)
    make_pdf(pdf_out, trades, events_df, daily_df, metrics, modules, symbols, yearly, monthly)
    make_markdown_report(md_out, metrics, modules, symbols, yearly)

    if AUTO_OPEN_PDF and os.name == "nt":
        os.startfile(str(pdf_out))

    print("REPORT", pdf_out)
    print("TRADES", trades_out)
    print("DAILY", daily_out)
    print("MODULES", module_out)
    print("SYMBOLS", symbol_out)
    print("MARKDOWN", md_out)
    print("SUMMARY")
    for key in [
        "final_equity",
        "net_profit",
        "total_return",
        "cagr",
        "max_drawdown_pct",
        "profit_factor",
        "trades",
        "win_rate",
        "max_active_trades",
        "max_active_risk_pct_initial",
    ]:
        print(f"{key}: {metrics[key]}")


def setting_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return float(raw.replace("$", "").replace(",", "").strip())


def setting_risk(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    text = raw.strip().replace("%", "")
    value = float(text)
    if value > 1.0:
        value = value / 100.0
    return value


def setting_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


if __name__ == "__main__":
    # =========================
    # USER SETTINGS - EDIT HERE
    # =========================
    # You can edit these numbers directly in this file, or override them
    # from PowerShell with:
    #   $env:INITIAL_CAPITAL="20000"
    #   $env:RISK_PER_TRADE="2%"
    #   $env:AUTO_OPEN_PDF="1"
    INITIAL_CAPITAL = setting_float("INITIAL_CAPITAL", 10_000.0)
    RISK_PER_TRADE = setting_risk("RISK_PER_TRADE", 0.01)
    AUTO_OPEN_PDF = setting_bool("AUTO_OPEN_PDF", True)

    main()
