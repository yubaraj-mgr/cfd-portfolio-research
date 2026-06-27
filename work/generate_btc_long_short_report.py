from __future__ import annotations

import importlib.util
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

from reportlab.graphics.shapes import Drawing, Line, PolyLine, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
WORK = ROOT / "work"
OUT = ROOT / "outputs"

INITIAL_CAPITAL = 10_000.0
RISK_PER_TRADE = 0.005
AUTO_OPEN_PDF = True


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


def max_drawdown(series: pd.Series) -> tuple[float, float]:
    running_max = series.cummax()
    dd_pct = series / running_max - 1.0
    dd_abs = series - running_max
    return float(dd_pct.min()), float(dd_abs.min())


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


def load_combined_trades() -> pd.DataFrame:
    verifier = load_module("verify_btc_long_short_combined", WORK / "verify_btc_long_short_combined.py")
    trades = verifier.build_combined_ledger().copy()
    trades["entry_dt"] = pd.to_datetime(trades["entry_dt"])
    trades["exit_dt"] = pd.to_datetime(trades["exit_dt"])
    trades = trades.sort_values(["entry_dt", "exit_dt", "module"]).reset_index(drop=True)
    trades["trade_id"] = trades.index
    return trades


def simulate_money(trades: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    trades = trades.copy()
    equity = INITIAL_CAPITAL
    active_risk: dict[int, float] = {}
    active_count = 0
    active_risk_total = 0.0

    events = []
    for row in trades.itertuples(index=False):
        events.append((row.entry_dt, 1, int(row.trade_id)))
        events.append((row.exit_dt, 0, int(row.trade_id)))

    def priority(event):
        dt, typ, trade_id = event
        if typ == 0 and trades.loc[trade_id, "entry_dt"] == dt:
            return 2
        if typ == 0:
            return 0
        return 1

    events.sort(key=lambda x: (x[0], priority(x), x[2]))
    start_dt = trades["entry_dt"].min().normalize()
    end_dt = trades["exit_dt"].max().normalize()

    trades["equity_at_entry"] = np.nan
    trades["risk_amount"] = np.nan
    trades["pnl"] = np.nan
    trades["equity_after_exit"] = np.nan

    event_rows = [
        {
            "seq": 0,
            "dt": start_dt,
            "event": "initial",
            "trade_id": -1,
            "module": "portfolio",
            "side": "all",
            "equity": equity,
            "active_trades": 0,
            "active_risk": 0.0,
        }
    ]

    seq = 0
    for dt, typ, trade_id in events:
        seq += 1
        row = trades.loc[trade_id]
        if typ == 1:
            risk = equity * RISK_PER_TRADE
            active_risk[trade_id] = risk
            active_count += 1
            active_risk_total += risk
            trades.loc[trade_id, "equity_at_entry"] = equity
            trades.loc[trade_id, "risk_amount"] = risk
            event_name = "entry"
        else:
            risk = active_risk.pop(trade_id, float(trades.loc[trade_id, "risk_amount"]))
            pnl = risk * float(row["r"])
            equity += pnl
            active_count = max(0, active_count - 1)
            active_risk_total = max(0.0, active_risk_total - risk)
            trades.loc[trade_id, "pnl"] = pnl
            trades.loc[trade_id, "equity_after_exit"] = equity
            event_name = "exit"

        event_rows.append(
            {
                "seq": seq,
                "dt": dt,
                "event": event_name,
                "trade_id": trade_id,
                "module": row["module"],
                "side": row["side"],
                "equity": equity,
                "active_trades": active_count,
                "active_risk": active_risk_total,
            }
        )

    events_df = pd.DataFrame(event_rows).sort_values("seq").reset_index(drop=True)
    daily_index = pd.date_range(start_dt, end_dt, freq="D")
    daily_events = events_df.copy()
    daily_events["date"] = pd.to_datetime(daily_events["dt"]).dt.normalize()
    balance_by_day = daily_events.groupby("date", sort=True).tail(1).set_index("date")["equity"]
    daily = balance_by_day.reindex(daily_index).ffill().fillna(INITIAL_CAPITAL)
    daily_df = pd.DataFrame({"date": daily.index, "equity": daily.values})
    daily_df["daily_return"] = daily_df["equity"].pct_change().fillna(0.0)
    daily_df["drawdown"] = daily_df["equity"] / daily_df["equity"].cummax() - 1.0
    return trades, events_df, daily_df


def perf_metrics(trades: pd.DataFrame, events_df: pd.DataFrame, daily_df: pd.DataFrame) -> dict:
    final_equity = float(daily_df["equity"].iloc[-1])
    years = max(0.01, (daily_df["date"].iloc[-1] - daily_df["date"].iloc[0]).days / 365.25)
    total_return = final_equity / INITIAL_CAPITAL - 1.0
    cagr = (final_equity / INITIAL_CAPITAL) ** (1.0 / years) - 1.0
    dd_pct, dd_abs = max_drawdown(daily_df["equity"])
    profits = trades.loc[trades["pnl"] > 0, "pnl"].sum()
    losses = trades.loc[trades["pnl"] < 0, "pnl"].sum()
    daily_ret = daily_df["daily_return"]
    downside = daily_ret[daily_ret < 0]
    max_wins, max_losses = streaks(trades.sort_values("exit_dt")["pnl"])
    return {
        "final_equity": final_equity,
        "net_profit": final_equity - INITIAL_CAPITAL,
        "total_return": total_return,
        "cagr": cagr,
        "max_dd_pct": dd_pct,
        "max_dd_abs": dd_abs,
        "profit_factor": float(profits / abs(losses)) if losses < 0 else math.inf,
        "sharpe": float((daily_ret.mean() / daily_ret.std()) * math.sqrt(252)) if daily_ret.std() > 0 else 0.0,
        "sortino": float((daily_ret.mean() / downside.std()) * math.sqrt(252)) if downside.std() > 0 else 0.0,
        "trades": len(trades),
        "win_rate": float((trades["pnl"] > 0).mean()),
        "avg_r": float(trades["r"].mean()),
        "sum_r": float(trades["r"].sum()),
        "avg_pnl": float(trades["pnl"].mean()),
        "best_trade": float(trades["pnl"].max()),
        "worst_trade": float(trades["pnl"].min()),
        "max_active_trades": int(events_df["active_trades"].max()),
        "max_active_risk": float(events_df["active_risk"].max()),
        "max_active_risk_pct": float(events_df["active_risk"].max() / INITIAL_CAPITAL),
        "max_wins": max_wins,
        "max_losses": max_losses,
    }


def module_table(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for module, g in trades.groupby("module", sort=True):
        rows.append(
            {
                "Module": module,
                "Side": g["side"].iloc[0],
                "Trades": len(g),
                "Win %": (g["pnl"] > 0).mean(),
                "Sum R": g["r"].sum(),
                "P&L": g["pnl"].sum(),
                "Avg R": g["r"].mean(),
                "Avg $": g["pnl"].mean(),
            }
        )
    return pd.DataFrame(rows).sort_values("P&L", ascending=False)


def side_table(trades: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for side, g in trades.groupby("side", sort=True):
        rows.append(
            {
                "Side": side,
                "Trades": len(g),
                "Win %": (g["pnl"] > 0).mean(),
                "Sum R": g["r"].sum(),
                "P&L": g["pnl"].sum(),
                "Avg R": g["r"].mean(),
            }
        )
    return pd.DataFrame(rows).sort_values("P&L", ascending=False)


def yearly_returns(daily_df: pd.DataFrame) -> pd.DataFrame:
    d = daily_df.set_index("date")["equity"]
    year_end = d.resample("YE").last()
    start = pd.Series([INITIAL_CAPITAL], index=[daily_df["date"].iloc[0] - pd.Timedelta(days=1)])
    ret = pd.concat([start, year_end]).pct_change().dropna()
    return pd.DataFrame({"Year": ret.index.year, "Return": ret.values}).reset_index(drop=True)


def monthly_returns(daily_df: pd.DataFrame) -> pd.DataFrame:
    d = daily_df.set_index("date")["equity"]
    month_end = d.resample("ME").last()
    start = pd.Series([INITIAL_CAPITAL], index=[daily_df["date"].iloc[0] - pd.Timedelta(days=1)])
    ret = pd.concat([start, month_end]).pct_change().dropna()
    return pd.DataFrame({"Year": ret.index.year, "Month": ret.index.month, "Return": ret.values}).reset_index(drop=True)


def line_chart(values: pd.Series, title: str, yfmt, width=17 * cm, height=5.7 * cm) -> Drawing:
    vals = values.astype(float).to_numpy()
    if len(vals) > 420:
        vals = vals[np.linspace(0, len(vals) - 1, 420).astype(int)]
    vmin, vmax = float(np.nanmin(vals)), float(np.nanmax(vals))
    if math.isclose(vmin, vmax):
        vmin -= 1
        vmax += 1
    pad = (vmax - vmin) * 0.08
    vmin -= pad
    vmax += pad
    left, bottom, right, top = 1.55 * cm, 0.8 * cm, width - 0.45 * cm, height - 0.7 * cm
    plot_w, plot_h = right - left, top - bottom
    d = Drawing(width, height)
    d.add(String(left, height - 0.35 * cm, title, fontName="Helvetica-Bold", fontSize=9, fillColor=colors.HexColor("#111827")))
    d.add(Line(left, bottom, right, bottom, strokeColor=colors.HexColor("#9aa4b2"), strokeWidth=0.5))
    d.add(Line(left, bottom, left, top, strokeColor=colors.HexColor("#9aa4b2"), strokeWidth=0.5))
    for i in range(5):
        y = bottom + plot_h * i / 4
        val = vmin + (vmax - vmin) * i / 4
        d.add(Line(left, y, right, y, strokeColor=colors.HexColor("#e6e9ef"), strokeWidth=0.4))
        d.add(String(0.1 * cm, y - 3, yfmt(val), fontName="Helvetica", fontSize=6, fillColor=colors.HexColor("#4b5563")))
    pts = []
    for i, v in enumerate(vals):
        x = left + plot_w * i / max(1, len(vals) - 1)
        y = bottom + plot_h * (v - vmin) / (vmax - vmin)
        pts.extend([x, y])
    d.add(PolyLine(pts, strokeColor=colors.HexColor("#2454d6"), strokeWidth=1.35))
    return d


def report_table(data, col_widths=None, font_size=7.7) -> Table:
    tbl = Table(data, colWidths=col_widths, hAlign="LEFT", repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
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
        )
    )
    return tbl


def heat_color(v: float):
    if pd.isna(v):
        return colors.white
    if v >= 0:
        intensity = min(1.0, abs(v) / 0.08)
        return colors.Color(0.86 - 0.22 * intensity, 0.95, 0.88 - 0.22 * intensity)
    intensity = min(1.0, abs(v) / 0.08)
    return colors.Color(1.0, 0.90 - 0.22 * intensity, 0.90 - 0.22 * intensity)


def monthly_heatmap(monthly: pd.DataFrame) -> Table:
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    years = list(range(int(monthly["Year"].min()), int(monthly["Year"].max()) + 1))
    pivot = monthly.pivot(index="Year", columns="Month", values="Return")
    data = [["Year"] + names]
    for year in years:
        row = [str(year)]
        for month in range(1, 13):
            v = pivot.loc[year, month] if year in pivot.index and month in pivot.columns else np.nan
            row.append("" if pd.isna(v) else pct_signed(float(v)))
        data.append(row)
    tbl = Table(data, colWidths=[1.35 * cm] + [1.22 * cm] * 12, hAlign="LEFT")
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
            v = pivot.loc[year, month] if year in pivot.index and month in pivot.columns else np.nan
            style.append(("BACKGROUND", (c, r), (c, r), heat_color(v)))
    tbl.setStyle(TableStyle(style))
    return tbl


def make_pdf(path: Path, trades: pd.DataFrame, events_df: pd.DataFrame, daily_df: pd.DataFrame, metrics: dict, modules: pd.DataFrame, sides: pd.DataFrame, yearly: pd.DataFrame, monthly: pd.DataFrame) -> None:
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("TitleCenter", parent=styles["Title"], alignment=TA_CENTER, fontName="Helvetica-Bold", fontSize=18, leading=22, textColor=colors.HexColor("#111827")))
    styles.add(ParagraphStyle("Section", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=colors.HexColor("#111827"), spaceBefore=10, spaceAfter=6))
    styles.add(ParagraphStyle("BodySmall", parent=styles["BodyText"], alignment=TA_LEFT, fontName="Helvetica", fontSize=8.2, leading=11, textColor=colors.HexColor("#374151")))

    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=1.2 * cm, leftMargin=1.2 * cm, topMargin=1.2 * cm, bottomMargin=1.1 * cm, title="BTC Long Short Institutional Strategy Report")

    def footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#6b7280"))
        canvas.drawString(1.2 * cm, 0.55 * cm, "BTC Long/Short Strategy Report - generated from local BTC candle exports")
        canvas.drawRightString(A4[0] - 1.2 * cm, 0.55 * cm, f"Page {doc_obj.page}")
        canvas.restoreState()

    story = []
    story.append(Paragraph("BTC Long/Short Stacked Strategy Report", styles["TitleCenter"]))
    story.append(Paragraph("BTCUSD.a | 3 long modules + 2 short modules | Python combined ledger | CFD-style R simulation", styles["BodySmall"]))
    story.append(Spacer(1, 0.35 * cm))
    kpi = [
        ["Metric", "Value", "Metric", "Value"],
        ["Initial capital", money(INITIAL_CAPITAL), "Risk per setup", pct(RISK_PER_TRADE)],
        ["Final equity", money(metrics["final_equity"]), "Net profit", money(metrics["net_profit"])],
        ["Total return", pct(metrics["total_return"]), "CAGR", pct(metrics["cagr"])],
        ["Max closed DD", pct(metrics["max_dd_pct"]), "Max closed DD $", money(metrics["max_dd_abs"])],
        ["Profit factor", num(metrics["profit_factor"], 2), "Sharpe / Sortino", f"{num(metrics['sharpe'], 2)} / {num(metrics['sortino'], 2)}"],
        ["Trades", f"{metrics['trades']:,}", "Win rate", pct(metrics["win_rate"])],
        ["Avg R / Sum R", f"{num(metrics['avg_r'], 3)} / {num(metrics['sum_r'], 2)}", "Avg P&L / trade", money(metrics["avg_pnl"])],
        ["Max active trades", str(metrics["max_active_trades"]), "Max active risk", f"{money(metrics['max_active_risk'])} ({pct(metrics['max_active_risk_pct'])})"],
    ]
    story.append(Paragraph("Executive Summary", styles["Section"]))
    story.append(report_table(kpi, col_widths=[3.5 * cm, 4.0 * cm, 3.5 * cm, 4.0 * cm], font_size=8.1))
    story.append(Spacer(1, 0.25 * cm))
    story.append(Paragraph("Methodology: every verified setup from the five BTC modules is accepted. Each trade risks a fixed percentage of closed portfolio equity at entry. Results are gross of commission, swap, slippage and live spread effects.", styles["BodySmall"]))
    story.append(Spacer(1, 0.35 * cm))
    story.append(line_chart(daily_df.set_index("date")["equity"], "Closed-equity curve", money))
    story.append(line_chart(daily_df.set_index("date")["drawdown"], "Closed-equity drawdown", pct))

    story.append(PageBreak())
    story.append(Paragraph("Long Vs Short Attribution", styles["Section"]))
    side_rows = [["Side", "Trades", "Win %", "Sum R", "P&L", "Avg R"]]
    for _, r in sides.iterrows():
        side_rows.append([r["Side"], f"{r['Trades']:,}", pct(r["Win %"]), num(r["Sum R"], 1), money(r["P&L"]), num(r["Avg R"], 3)])
    story.append(report_table(side_rows, col_widths=[2.2 * cm, 2.0 * cm, 2.0 * cm, 2.0 * cm, 2.5 * cm, 2.0 * cm], font_size=8))
    story.append(Spacer(1, 0.35 * cm))
    story.append(Paragraph("Module Attribution", styles["Section"]))
    mod_rows = [["Module", "Side", "Trades", "Win %", "Sum R", "P&L", "Avg R", "Avg $"]]
    for _, r in modules.iterrows():
        mod_rows.append([r["Module"], r["Side"], f"{r['Trades']:,}", pct(r["Win %"]), num(r["Sum R"], 1), money(r["P&L"]), num(r["Avg R"], 3), money(r["Avg $"])])
    story.append(report_table(mod_rows, col_widths=[5.1 * cm, 1.4 * cm, 1.5 * cm, 1.6 * cm, 1.7 * cm, 2.1 * cm, 1.5 * cm, 1.7 * cm], font_size=6.9))

    story.append(PageBreak())
    story.append(Paragraph("Annual And Monthly Return Profile", styles["Section"]))
    year_rows = [["Year", "Return"]]
    for _, r in yearly.iterrows():
        year_rows.append([str(int(r["Year"])), pct_signed(float(r["Return"]))])
    story.append(report_table(year_rows, col_widths=[2.0 * cm, 2.4 * cm], font_size=8))
    story.append(Spacer(1, 0.35 * cm))
    story.append(monthly_heatmap(monthly))

    story.append(PageBreak())
    story.append(Paragraph("Risk Notes And Audit Trail", styles["Section"]))
    notes = [
        "1. This is a closed-trade equity simulation. Intrabar floating drawdown can exceed the closed-equity drawdown shown.",
        "2. The report assumes CFD-style position sizing where each setup can risk the requested percent of equity.",
        "3. MT5 exact stacking requires hedging mode. Netting mode can merge long and short BTC positions.",
        "4. Live results can differ because of spread, commission, swap, slippage, minimum lot size, margin and missing candles.",
        "5. Python count verification showed 793 combined entries and zero missing entries versus the individual modules.",
    ]
    for note in notes:
        story.append(Paragraph(note, styles["BodySmall"]))
        story.append(Spacer(1, 0.1 * cm))
    source_rows = [
        ["Data / Model Item", "Source"],
        ["BTC candles", r"C:\Users\yubar\OneDrive\Desktop\Candles\BTC"],
        ["EA source", "BTC_H1_D1_Stacked_Portfolio_EA.mq5"],
        ["Count verifier", "verify_btc_long_short_combined.py"],
        ["Report generator", "generate_btc_long_short_report.py"],
    ]
    story.append(Spacer(1, 0.3 * cm))
    story.append(report_table(source_rows, col_widths=[4.5 * cm, 11.0 * cm], font_size=7.5))
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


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
        value /= 100.0
    return value


def setting_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off"}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    raw = load_combined_trades()
    trades, events_df, daily_df = simulate_money(raw)
    metrics = perf_metrics(trades, events_df, daily_df)
    modules = module_table(trades)
    sides = side_table(trades)
    yearly = yearly_returns(daily_df)
    monthly = monthly_returns(daily_df)

    pdf_out = OUT / "btc_long_short_institutional_report.pdf"
    trades_out = OUT / "btc_long_short_report_trade_ledger.csv"
    daily_out = OUT / "btc_long_short_report_daily_equity.csv"
    modules_out = OUT / "btc_long_short_report_module_summary.csv"
    side_out = OUT / "btc_long_short_report_side_summary.csv"

    trades.to_csv(trades_out, index=False)
    daily_df.to_csv(daily_out, index=False)
    modules.to_csv(modules_out, index=False)
    sides.to_csv(side_out, index=False)
    make_pdf(pdf_out, trades, events_df, daily_df, metrics, modules, sides, yearly, monthly)

    if AUTO_OPEN_PDF and os.name == "nt":
        os.startfile(str(pdf_out))

    print("REPORT", pdf_out)
    print("TRADES", trades_out)
    print("DAILY", daily_out)
    print("MODULES", modules_out)
    print("SIDES", side_out)
    print("SUMMARY")
    for key in ["final_equity", "net_profit", "total_return", "cagr", "max_dd_pct", "profit_factor", "trades", "win_rate", "max_active_trades", "max_active_risk_pct"]:
        print(f"{key}: {metrics[key]}")


if __name__ == "__main__":
    # =========================
    # USER SETTINGS - EDIT HERE
    # =========================
    # PowerShell overrides:
    #   $env:INITIAL_CAPITAL="10000"
    #   $env:RISK_PER_TRADE="0.5%"
    #   $env:AUTO_OPEN_PDF="1"
    INITIAL_CAPITAL = setting_float("INITIAL_CAPITAL", 10_000.0)
    RISK_PER_TRADE = setting_risk("RISK_PER_TRADE", 0.005)
    AUTO_OPEN_PDF = setting_bool("AUTO_OPEN_PDF", True)
    main()
