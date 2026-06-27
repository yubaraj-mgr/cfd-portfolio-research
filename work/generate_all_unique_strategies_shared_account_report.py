from __future__ import annotations

import importlib.util
import math
import os
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
WORK = ROOT / "work"
OUT = ROOT / "outputs"

BTC_LEDGER = OUT / "btc_long_short_report_trade_ledger.csv"
JPY_LEDGER = OUT / "jpy_cfd_10k_trade_ledger.csv"
LAB_SCRIPT = WORK / "strategy_lab_h1d1.py"


# Easy PowerShell edit area.
INITIAL_CAPITAL = float(os.getenv("INITIAL_CAPITAL", "10000"))
RISK_PER_TRADE = os.getenv("RISK_PER_TRADE", "0.5%")
AUTO_OPEN_PDF = os.getenv("AUTO_OPEN_PDF", "1") not in {"0", "false", "False", "no", "No"}
PDF_FILENAME = os.getenv("PDF_FILENAME", "all_unique_strategies_shared_10k_report.pdf")
PORTFOLIO_PRESET = os.getenv("PORTFOLIO_PRESET", "all").strip().lower()
STRESS_COST_R = float(os.getenv("STRESS_COST_R", "0"))
STRESS_WINNER_MULT = float(os.getenv("STRESS_WINNER_MULT", "1"))
STRESS_LOSS_R_RAW = os.getenv("STRESS_LOSS_R", "").strip()
STRESS_LOSS_R = float(STRESS_LOSS_R_RAW) if STRESS_LOSS_R_RAW else None
MONTE_CARLO_RUNS = int(os.getenv("MONTE_CARLO_RUNS", "0"))
MONTE_CARLO_SEED = int(os.getenv("MONTE_CARLO_SEED", "42"))


def parse_risk(value: str) -> float:
    value = str(value).strip()
    if value.endswith("%"):
        return float(value[:-1]) / 100.0
    return float(value)


RISK_FRACTION = parse_risk(RISK_PER_TRADE)


def stress_enabled() -> bool:
    return (
        STRESS_COST_R != 0
        or STRESS_WINNER_MULT != 1
        or STRESS_LOSS_R is not None
    )


STRONG_MODULES = {
    ("US500_H1D1_PDL_Sweep_EA", "US500.a", "US500 PDL sweep", "long"),
    ("XAUUSD_H1D1_Inside_Breakout_EA", "XAUUSD.a", "XAU inside breakout", "long"),
    ("USTEC_H1D1_EMA20_Reclaim_EA", "USTEC.a", "USTEC EMA20 reclaim", "long"),
    ("BTC_H1_D1_Stacked_Portfolio_EA", "BTCUSD.a", "BTC H4 EMA50 PDH2 sweep short 4R", "short"),
    ("BTC_H1_D1_Stacked_Portfolio_EA", "BTCUSD.a", "BTC D1 EMA50 12h breakdown short 4R", "short"),
    ("JPY_ThreePair_LongShort_Portfolio_EA", "AUDJPY.a", "AUDJPY long", "long"),
    ("JPY_ThreePair_LongShort_Portfolio_EA", "GBPJPY.a", "GBPJPY long", "long"),
    ("JPY_ThreePair_LongShort_Portfolio_EA", "USDJPY.a", "USDJPY short", "short"),
}


def apply_portfolio_preset(trades: pd.DataFrame) -> pd.DataFrame:
    if PORTFOLIO_PRESET in {"", "all"}:
        return trades
    if PORTFOLIO_PRESET != "strong":
        raise ValueError("PORTFOLIO_PRESET must be 'all' or 'strong'")

    keys = list(zip(trades["strategy"], trades["symbol"], trades["module"], trades["side"]))
    mask = [key in STRONG_MODULES for key in keys]
    return trades.loc[mask].copy().reset_index(drop=True)


def money(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def pct(value: float) -> str:
    return f"{value * 100:,.1f}%"


def num(value: float, digits: int = 2) -> str:
    return f"{value:,.{digits}f}"


def load_lab():
    spec = importlib.util.spec_from_file_location("strategy_lab_h1d1", LAB_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {LAB_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lab_ledgers() -> pd.DataFrame:
    lab = load_lab()
    ledgers = []

    # Matches US500_H1D1_PDL_Sweep_EA.mq5 defaults.
    h = lab.prepare("US500.a")
    bull50 = (h["d1_close"] > h["d1_ema50"]) & (h["d1_slope50"] > 0)
    us500_mask = (
        bull50
        & lab.hour_mask(h, "london")
        & (h["low"] < h["d1_prev_low"])
        & (h["close"] > h["d1_prev_low"])
        & (h["close"] > h["open"])
    )
    us500 = lab.simulate(
        h,
        us500_mask,
        1,
        lambda row, entry, side: max(entry - row["low"], row["atr14"] * 0.5),
        4.0,
        24,
        True,
    )
    us500["symbol"] = "US500.a"
    us500["module"] = "US500 PDL sweep"
    us500["side"] = "long"
    us500["strategy"] = "US500_H1D1_PDL_Sweep_EA"
    ledgers.append(us500)

    # Matches USTEC_H1D1_EMA20_Reclaim_EA.mq5 defaults.
    h = lab.prepare("USTEC.a")
    bull200 = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    ustec_mask = (
        bull200
        & h["hour"].between(8, 18)
        & (h["atrpct"] >= 0.50)
        & (h["low"] <= h["ema20"])
        & (h["close"] > h["ema20"])
        & (h["close"] > h["open"])
    )
    ustec = lab.simulate(
        h,
        ustec_mask,
        1,
        lambda row, entry, side: 1.25 * row["atr14"],
        3.0,
        48,
    )
    ustec["symbol"] = "USTEC.a"
    ustec["module"] = "USTEC EMA20 reclaim"
    ustec["side"] = "long"
    ustec["strategy"] = "USTEC_H1D1_EMA20_Reclaim_EA"
    ledgers.append(ustec)

    # Matches XAUUSD_H1D1_Inside_Breakout_EA.mq5 defaults.
    h = lab.prepare("XAUUSD.a")
    bull200 = (h["d1_close"] > h["d1_ema200"]) & (h["d1_slope200"] > 0)
    xau_mask = (
        bull200
        & (h["d1_inside"] == True)
        & (h["high"] > h["hh12"])
        & (h["close"] > h["hh12"])
    )
    xau = lab.simulate(
        h,
        xau_mask,
        1,
        lambda row, entry, side: max(entry - row["ll12"], row["atr14"]),
        4.0,
        48,
    )
    xau["symbol"] = "XAUUSD.a"
    xau["module"] = "XAU inside breakout"
    xau["side"] = "long"
    xau["strategy"] = "XAUUSD_H1D1_Inside_Breakout_EA"
    ledgers.append(xau)

    return pd.concat(ledgers, ignore_index=True)


def load_all_trades() -> pd.DataFrame:
    btc = pd.read_csv(BTC_LEDGER)
    btc = btc[["module", "side", "entry_dt", "exit_dt", "r"]].copy()
    btc["symbol"] = "BTCUSD.a"
    btc["strategy"] = "BTC_H1_D1_Stacked_Portfolio_EA"

    jpy = pd.read_csv(JPY_LEDGER)
    jpy = jpy[["symbol", "module", "side", "entry_dt", "exit_dt", "r"]].copy()
    jpy["strategy"] = "JPY_ThreePair_LongShort_Portfolio_EA"

    lab = lab_ledgers()[["strategy", "symbol", "module", "side", "entry_dt", "exit_dt", "r"]]

    trades = pd.concat([btc, jpy, lab], ignore_index=True)
    trades["entry_dt"] = pd.to_datetime(trades["entry_dt"])
    trades["exit_dt"] = pd.to_datetime(trades["exit_dt"])
    trades["r"] = pd.to_numeric(trades["r"], errors="coerce")
    trades = trades.dropna(subset=["entry_dt", "exit_dt", "r"])
    trades = trades.sort_values(["entry_dt", "exit_dt", "strategy", "symbol", "module"]).reset_index(drop=True)
    trades["trade_id"] = trades.index
    return trades


def apply_stress(trades: pd.DataFrame) -> pd.DataFrame:
    stressed = trades.copy()
    stressed["original_r"] = stressed["r"]
    adjusted = stressed["r"].copy()

    if STRESS_WINNER_MULT != 1:
        adjusted = adjusted.where(adjusted <= 0, adjusted * STRESS_WINNER_MULT)

    if STRESS_LOSS_R is not None:
        adjusted = adjusted.where(adjusted >= 0, STRESS_LOSS_R)

    if STRESS_COST_R != 0:
        adjusted = adjusted - STRESS_COST_R

    stressed["r"] = adjusted
    stressed["stress_delta_r"] = stressed["r"] - stressed["original_r"]
    return stressed


def simulate_shared_account(trades: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    balance = INITIAL_CAPITAL
    pending = trades.to_dict("records")
    entries: dict[pd.Timestamp, list[dict]] = {}
    for row in pending:
        entries.setdefault(row["entry_dt"], []).append(row)

    open_trades: list[dict] = []
    output: dict[int, dict] = {}
    max_active_trades = 0
    max_active_risk = 0.0
    equity_points = []

    events = sorted(set(trades["entry_dt"]).union(set(trades["exit_dt"])))
    for ts in events:
        still_open = []
        for trade in open_trades:
            if trade["exit_dt"] <= ts:
                pnl = trade["risk_amount"] * trade["r"]
                balance += pnl
                output[trade["trade_id"]]["pnl"] = pnl
                output[trade["trade_id"]]["equity_after_exit"] = balance
            else:
                still_open.append(trade)
        open_trades = still_open

        for row in entries.get(ts, []):
            risk_amount = balance * RISK_FRACTION
            output[row["trade_id"]] = {**row, "equity_at_entry": balance, "risk_amount": risk_amount}
            if row["exit_dt"] <= ts:
                pnl = risk_amount * row["r"]
                balance += pnl
                output[row["trade_id"]]["pnl"] = pnl
                output[row["trade_id"]]["equity_after_exit"] = balance
            else:
                open_trades.append(
                    {
                        "trade_id": row["trade_id"],
                        "exit_dt": row["exit_dt"],
                        "r": float(row["r"]),
                        "risk_amount": risk_amount,
                    }
                )

        active_risk = sum(t["risk_amount"] for t in open_trades)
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


def monte_carlo_from_r(ledger: pd.DataFrame) -> pd.DataFrame:
    if MONTE_CARLO_RUNS <= 0:
        return pd.DataFrame()

    import random

    rng = random.Random(MONTE_CARLO_SEED)
    values = list(pd.to_numeric(ledger["r"], errors="coerce").dropna())
    rows = []

    for run in range(MONTE_CARLO_RUNS):
        shuffled = values[:]
        rng.shuffle(shuffled)
        balance = INITIAL_CAPITAL
        peak = balance
        max_dd = 0.0
        for r in shuffled:
            balance += balance * RISK_FRACTION * r
            peak = max(peak, balance)
            if peak > 0:
                max_dd = min(max_dd, balance / peak - 1.0)
        rows.append({"run": run + 1, "final_equity": balance, "max_dd": max_dd})

    return pd.DataFrame(rows)


def drawdown(series: pd.Series) -> pd.Series:
    return series / series.cummax() - 1.0


def metrics(ledger: pd.DataFrame, equity: pd.DataFrame) -> dict:
    wins = ledger[ledger["pnl"] > 0]
    losses = ledger[ledger["pnl"] < 0]
    gross_profit = wins["pnl"].sum()
    gross_loss = losses["pnl"].sum()
    start = ledger["entry_dt"].min()
    end = ledger["exit_dt"].max()
    years = max((end - start).days / 365.25, 1 / 365.25)
    final = float(equity["closed_equity"].iloc[-1])
    dd = drawdown(equity["closed_equity"])
    return {
        "initial": INITIAL_CAPITAL,
        "final": final,
        "net": final - INITIAL_CAPITAL,
        "return": final / INITIAL_CAPITAL - 1,
        "cagr": (final / INITIAL_CAPITAL) ** (1 / years) - 1,
        "trades": len(ledger),
        "win_rate": (ledger["pnl"] > 0).mean(),
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "profit_factor": gross_profit / abs(gross_loss) if gross_loss else math.inf,
        "max_dd": float(dd.min()),
        "sum_r": float(ledger["r"].sum()),
        "avg_r": float(ledger["r"].mean()),
        "avg_trade": float(ledger["pnl"].mean()),
        "start": start,
        "end": end,
        "max_active_trades": ledger.attrs["max_active_trades"],
        "max_active_risk": ledger.attrs["max_active_risk"],
    }


def grouped(ledger: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    rows = []
    for key, group in ledger.groupby(cols, sort=True):
        if not isinstance(key, tuple):
            key = (key,)
        gp = group.loc[group["pnl"] > 0, "pnl"].sum()
        gl = group.loc[group["pnl"] < 0, "pnl"].sum()
        rows.append(
            {
                **dict(zip(cols, key)),
                "Trades": len(group),
                "Win %": (group["pnl"] > 0).mean(),
                "Sum R": group["r"].sum(),
                "P&L": group["pnl"].sum(),
                "Avg R": group["r"].mean(),
                "PF": gp / abs(gl) if gl else math.inf,
            }
        )
    return pd.DataFrame(rows).sort_values("P&L", ascending=False)


def styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle(name="TitleCenter", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=20, alignment=TA_CENTER, textColor=colors.HexColor("#111827"), spaceAfter=8))
    ss.add(ParagraphStyle(name="Section", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=12, textColor=colors.HexColor("#111827"), spaceBefore=10, spaceAfter=6))
    ss.add(ParagraphStyle(name="BodySmall", parent=ss["BodyText"], fontSize=8.5, leading=11, textColor=colors.HexColor("#374151")))
    return ss


def table(data, widths=None, header=True):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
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
    t.setStyle(TableStyle(cmds))
    return t


def grouped_data(df: pd.DataFrame, cols: list[str]) -> list[list[str]]:
    data = [cols + ["Trades", "Win %", "Sum R", "P&L", "Avg R", "PF"]]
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


def page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#6B7280"))
    canvas.drawRightString(10.8 * inch, 0.35 * inch, f"Page {doc.page}")
    canvas.restoreState()


def make_pdf(path: Path, ledger: pd.DataFrame, equity: pd.DataFrame) -> None:
    ss = styles()
    m = metrics(ledger, equity)
    by_strategy = grouped(ledger, ["strategy"])
    by_symbol = grouped(ledger, ["symbol", "side"])
    by_module = grouped(ledger, ["strategy", "symbol", "module", "side"])

    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=0.42 * inch, rightMargin=0.42 * inch, topMargin=0.42 * inch, bottomMargin=0.48 * inch)
    story = []
    title = "All Unique Strategies - Shared CFD Account Report"
    if stress_enabled():
        title += " - Stress Test"
    story.append(Paragraph(title, ss["TitleCenter"]))
    story.append(Paragraph("BTC + JPY basket + US500 + USTEC + XAUUSD | one shared account | every setup accepted | no portfolio cap", ss["BodySmall"]))
    story.append(Spacer(1, 8))

    overview = [
        ["Initial capital", money(m["initial"]), "Final equity", money(m["final"]), "Net profit", money(m["net"])],
        ["Total return", pct(m["return"]), "CAGR", pct(m["cagr"]), "Max closed DD", pct(m["max_dd"])],
        ["Total trades", f"{m['trades']:,}", "Win rate", pct(m["win_rate"]), "Profit factor", num(m["profit_factor"], 2)],
        ["Gross profit", money(m["gross_profit"]), "Gross loss", money(m["gross_loss"]), "Avg trade", money(m["avg_trade"])],
        ["Sum R", num(m["sum_r"], 2), "Avg R", num(m["avg_r"], 3), "Risk per trade", pct(RISK_FRACTION)],
        ["Max active trades", f"{m['max_active_trades']:,}", "Max active risk", pct(m["max_active_risk"]), "Period", f"{m['start']:%Y-%m-%d} to {m['end']:%Y-%m-%d}"],
    ]
    story.append(table(overview, widths=[1.25 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 1.2 * inch, 1.4 * inch], header=False))
    story.append(Paragraph("Methodology", ss["Section"]))
    methodology = (
        "This combines the unique strategy families currently represented in the MT5 Experts folder. "
        "Individual AUDJPY, GBPJPY and USDJPY EAs are not duplicated because their trades are already inside "
        "JPY_ThreePair_LongShort_Portfolio_EA. Each entry risks the configured percentage of closed account equity, "
        "all entries are accepted, and base results are gross of spread, swap, commission and slippage."
    )
    if stress_enabled():
        methodology += (
            f" Stress applied: cost drag {STRESS_COST_R:.3f}R per trade, "
            f"winner multiplier {STRESS_WINNER_MULT:.2f}, "
            f"loss override {STRESS_LOSS_R if STRESS_LOSS_R is not None else 'none'}."
        )
    story.append(Paragraph(methodology, ss["BodySmall"]))

    story.append(Paragraph("Strategy Allocation Results", ss["Section"]))
    story.append(table(grouped_data(by_strategy, ["strategy"]), widths=[2.65 * inch, 0.7 * inch, 0.7 * inch, 0.75 * inch, 0.95 * inch, 0.65 * inch, 0.6 * inch]))

    story.append(PageBreak())
    story.append(Paragraph("Symbol And Side Breakdown", ss["TitleCenter"]))
    story.append(table(grouped_data(by_symbol, ["symbol", "side"]), widths=[1.0 * inch, 0.65 * inch, 0.65 * inch, 0.65 * inch, 0.75 * inch, 0.9 * inch, 0.65 * inch, 0.6 * inch]))

    story.append(PageBreak())
    story.append(Paragraph("Yearly Performance", ss["TitleCenter"]))
    yearly = grouped(ledger, ["year"]).sort_values("year")
    yd = [["Year", "Trades", "Win %", "Sum R", "P&L", "Avg R", "PF"]]
    for _, r in yearly.iterrows():
        yd.append([str(int(r["year"])), f"{int(r['Trades']):,}", pct(r["Win %"]), num(r["Sum R"], 2), money(r["P&L"]), num(r["Avg R"], 3), num(r["PF"], 2)])
    story.append(table(yd, widths=[0.65 * inch, 0.75 * inch, 0.75 * inch, 0.85 * inch, 1.0 * inch, 0.75 * inch, 0.6 * inch]))

    story.append(PageBreak())
    story.append(Paragraph("Module Detail", ss["TitleCenter"]))
    story.append(table(grouped_data(by_module, ["strategy", "symbol", "module", "side"]), widths=[2.35 * inch, 0.75 * inch, 2.05 * inch, 0.55 * inch, 0.58 * inch, 0.65 * inch, 0.72 * inch, 0.9 * inch, 0.62 * inch, 0.6 * inch]))

    story.append(PageBreak())
    story.append(Paragraph("Risk Notes", ss["TitleCenter"]))
    notes = [
        "The report is a shared-account compounding simulation, not separated sleeves.",
        "No portfolio cap means overlapping signals can stack; max active risk is reported in the overview.",
        "Leverage 1:500 affects margin capacity, not the R-multiple edge. Position sizing assumes intended stop-risk can be executed.",
        "Broker-real MT5 results can differ due to spread, swap, commission, slippage, quote gaps, fill model and indicator differences.",
        "The three individual JPY files are treated as components of the JPY basket, not additional strategies, to avoid duplicate JPY exposure.",
    ]
    for note in notes:
        story.append(Paragraph(f"- {note}", ss["BodySmall"]))
        story.append(Spacer(1, 4))

    doc.build(story, onFirstPage=page_number, onLaterPages=page_number)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    trades = load_all_trades()
    trades = apply_portfolio_preset(trades)
    if stress_enabled():
        trades = apply_stress(trades)
    ledger, equity = simulate_shared_account(trades)

    ledger_out = OUT / "all_unique_strategies_shared_10k_trade_ledger.csv"
    equity_out = OUT / "all_unique_strategies_shared_10k_equity.csv"
    strategy_out = OUT / "all_unique_strategies_shared_10k_strategy_summary.csv"
    symbol_out = OUT / "all_unique_strategies_shared_10k_symbol_summary.csv"
    module_out = OUT / "all_unique_strategies_shared_10k_module_summary.csv"
    pdf_out = OUT / PDF_FILENAME
    monte_carlo_out = OUT / "all_unique_strategies_shared_10k_monte_carlo.csv"

    ledger.to_csv(ledger_out, index=False)
    equity.to_csv(equity_out, index=False)
    grouped(ledger, ["strategy"]).to_csv(strategy_out, index=False)
    grouped(ledger, ["symbol", "side"]).to_csv(symbol_out, index=False)
    grouped(ledger, ["strategy", "symbol", "module", "side"]).to_csv(module_out, index=False)
    mc = monte_carlo_from_r(ledger)
    if len(mc):
        mc.to_csv(monte_carlo_out, index=False)
    make_pdf(pdf_out, ledger, equity)

    m = metrics(ledger, equity)
    print(f"Trades: {m['trades']}")
    print(f"Final equity: {m['final']:.2f}")
    print(f"Net profit: {m['net']:.2f}")
    print(f"Total return: {m['return']:.4f}")
    print(f"Max closed DD: {m['max_dd']:.4f}")
    print(f"Profit factor: {m['profit_factor']:.4f}")
    print(f"Max active trades: {m['max_active_trades']}")
    print(f"Max active risk: {m['max_active_risk']:.4f}")
    print(f"Portfolio preset: {PORTFOLIO_PRESET}")
    if stress_enabled():
        print(
            "Stress: "
            f"cost_r={STRESS_COST_R}, winner_mult={STRESS_WINNER_MULT}, loss_r={STRESS_LOSS_R}"
        )
    if len(mc):
        print(f"Monte Carlo runs: {len(mc)}")
        print(f"Monte Carlo median final: {mc['final_equity'].median():.2f}")
        print(f"Monte Carlo 5pct final: {mc['final_equity'].quantile(0.05):.2f}")
        print(f"Monte Carlo worst DD median: {mc['max_dd'].median():.4f}")
    print(f"PDF: {pdf_out}")

    if AUTO_OPEN_PDF:
        try:
            os.startfile(pdf_out)  # type: ignore[attr-defined]
        except Exception:
            pass


if __name__ == "__main__":
    main()
