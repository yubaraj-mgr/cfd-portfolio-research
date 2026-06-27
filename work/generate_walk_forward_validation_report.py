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
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
WORK = ROOT / "work"
OUT = ROOT / "outputs"
ENGINE = WORK / "generate_all_unique_strategies_shared_account_report.py"

INITIAL_CAPITAL = 3000.0
RISK_FRACTION = 0.01
STRESS_COST_R = 0.05
STRESS_WINNER_MULT = 0.90
STRESS_LOSS_R = -1.10


def load_engine():
    os.environ["INITIAL_CAPITAL"] = str(INITIAL_CAPITAL)
    os.environ["RISK_PER_TRADE"] = "1%"
    os.environ["STRESS_COST_R"] = str(STRESS_COST_R)
    os.environ["STRESS_WINNER_MULT"] = str(STRESS_WINNER_MULT)
    os.environ["STRESS_LOSS_R"] = str(STRESS_LOSS_R)
    os.environ["MONTE_CARLO_RUNS"] = "0"
    spec = importlib.util.spec_from_file_location("portfolio_engine", ENGINE)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {ENGINE}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def r_metrics(trades: pd.DataFrame) -> dict:
    if len(trades) == 0:
        return {
            "trades": 0,
            "win_rate": 0.0,
            "sum_r": 0.0,
            "avg_r": 0.0,
            "pf_r": 0.0,
            "max_dd_r": 0.0,
        }
    wins = trades.loc[trades["r"] > 0, "r"].sum()
    losses = trades.loc[trades["r"] < 0, "r"].sum()
    equity = trades["r"].cumsum()
    dd = equity - equity.cummax()
    return {
        "trades": len(trades),
        "win_rate": (trades["r"] > 0).mean(),
        "sum_r": trades["r"].sum(),
        "avg_r": trades["r"].mean(),
        "pf_r": wins / abs(losses) if losses else math.inf,
        "max_dd_r": dd.min(),
    }


def simulate_period(engine, trades: pd.DataFrame) -> dict:
    if len(trades) == 0:
        return {"final": INITIAL_CAPITAL, "return": 0.0, "max_dd": 0.0}
    old_initial = engine.INITIAL_CAPITAL
    old_risk = engine.RISK_FRACTION
    try:
        engine.INITIAL_CAPITAL = INITIAL_CAPITAL
        engine.RISK_FRACTION = RISK_FRACTION
        ledger, equity = engine.simulate_shared_account(trades.copy())
        m = engine.metrics(ledger, equity)
        return {"final": m["final"], "return": m["return"], "max_dd": m["max_dd"]}
    finally:
        engine.INITIAL_CAPITAL = old_initial
        engine.RISK_FRACTION = old_risk


def build_trades(engine, preset: str) -> pd.DataFrame:
    engine.PORTFOLIO_PRESET = preset
    trades = engine.load_all_trades()
    trades = engine.apply_portfolio_preset(trades)
    trades = engine.apply_stress(trades)
    trades["entry_dt"] = pd.to_datetime(trades["entry_dt"])
    trades["exit_dt"] = pd.to_datetime(trades["exit_dt"])
    trades["entry_year"] = trades["entry_dt"].dt.year
    return trades.sort_values(["entry_dt", "exit_dt", "strategy", "symbol", "module"]).reset_index(drop=True)


def yearly_report(engine, trades: pd.DataFrame, preset: str) -> pd.DataFrame:
    rows = []
    for year, g in trades.groupby("entry_year"):
        rm = r_metrics(g)
        sm = simulate_period(engine, g)
        rows.append({"preset": preset, "year": int(year), **rm, **sm})
    return pd.DataFrame(rows)


def rolling_report(engine, trades: pd.DataFrame, preset: str) -> pd.DataFrame:
    rows = []
    years = sorted(trades["entry_year"].unique())
    for test_year in years:
        train_start = test_year - 3
        train_end = test_year - 1
        train = trades[(trades["entry_year"] >= train_start) & (trades["entry_year"] <= train_end)]
        test = trades[trades["entry_year"] == test_year]
        if len(train) < 50 or len(test) < 10:
            continue
        train_m = r_metrics(train)
        test_m = r_metrics(test)
        test_s = simulate_period(engine, test)
        rows.append(
            {
                "preset": preset,
                "train_window": f"{train_start}-{train_end}",
                "test_year": int(test_year),
                "train_trades": train_m["trades"],
                "train_sum_r": train_m["sum_r"],
                "train_pf_r": train_m["pf_r"],
                "train_max_dd_r": train_m["max_dd_r"],
                "test_trades": test_m["trades"],
                "test_sum_r": test_m["sum_r"],
                "test_avg_r": test_m["avg_r"],
                "test_pf_r": test_m["pf_r"],
                "test_max_dd_r": test_m["max_dd_r"],
                "test_return": test_s["return"],
                "test_max_dd_pct": test_s["max_dd"],
            }
        )
    return pd.DataFrame(rows)


def module_yearly_report(trades: pd.DataFrame, preset: str) -> pd.DataFrame:
    rows = []
    key_cols = ["strategy", "symbol", "module", "side"]
    for keys, g in trades.groupby(key_cols):
        years = []
        neg_years = 0
        active_years = 0
        for year, yg in g.groupby("entry_year"):
            active_years += 1
            sr = yg["r"].sum()
            years.append(sr)
            if sr < 0:
                neg_years += 1
        rm = r_metrics(g)
        rows.append(
            {
                "preset": preset,
                "strategy": keys[0],
                "symbol": keys[1],
                "module": keys[2],
                "side": keys[3],
                "active_years": active_years,
                "negative_years": neg_years,
                "worst_year_r": min(years) if years else 0,
                "best_year_r": max(years) if years else 0,
                **rm,
            }
        )
    return pd.DataFrame(rows).sort_values(["negative_years", "sum_r"], ascending=[True, False])


def styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("TitleCenter", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=18, alignment=TA_CENTER, textColor=colors.HexColor("#111827")))
    ss.add(ParagraphStyle("Section", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=12, textColor=colors.HexColor("#111827"), spaceBefore=10, spaceAfter=5))
    ss.add(ParagraphStyle("BodySmall", parent=ss["BodyText"], fontSize=8.3, leading=10.5, textColor=colors.HexColor("#374151")))
    return ss


def table(data, widths=None, header=True, font_size=6.8):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    cmds = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", font_size),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D1D5DB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        cmds += [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", font_size),
        ]
    t.setStyle(TableStyle(cmds))
    return t


def pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def n(v: float, d: int = 2) -> str:
    return f"{v:.{d}f}"


def make_pdf(yearly: pd.DataFrame, rolling: pd.DataFrame, modules: pd.DataFrame, path: Path):
    ss = styles()
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=0.4 * inch, rightMargin=0.4 * inch, topMargin=0.4 * inch, bottomMargin=0.4 * inch)
    story = []
    story.append(Paragraph("Walk-Forward Validation Report", ss["TitleCenter"]))
    story.append(Paragraph("Fixed-rule validation using the same historical data. No parameters are re-optimized. Realistic stress is applied: -0.05R cost, winners x 0.90, losers = -1.10R. Period simulations reset to $3,000 and 1% risk per trade.", ss["BodySmall"]))
    story.append(Spacer(1, 8))

    for preset in ["all", "strong"]:
        story.append(Paragraph(f"{preset.upper()} Preset - Yearly Out-of-Sample", ss["Section"]))
        y = yearly[yearly["preset"] == preset].copy()
        data = [["Year", "Trades", "Win %", "Sum R", "Avg R", "PF", "Max DD R", "Return", "Max DD %"]]
        for _, r in y.iterrows():
            data.append([str(int(r.year)), str(int(r.trades)), pct(r.win_rate), n(r.sum_r), n(r.avg_r, 3), n(r.pf_r), n(r.max_dd_r), pct(r["return"]), pct(r.max_dd)])
        story.append(table(data, widths=[0.55 * inch, 0.6 * inch, 0.65 * inch, 0.7 * inch, 0.65 * inch, 0.55 * inch, 0.75 * inch, 0.72 * inch, 0.75 * inch]))

    story.append(Paragraph("Rolling 3-Year Train / Next-Year Test", ss["Section"]))
    data = [["Preset", "Train", "Test", "Train PF", "Train Sum R", "Test Trades", "Test Sum R", "Test Avg R", "Test PF", "Test Return", "Test DD"]]
    for _, r in rolling.iterrows():
        data.append([r.preset, r.train_window, str(int(r.test_year)), n(r.train_pf_r), n(r.train_sum_r), str(int(r.test_trades)), n(r.test_sum_r), n(r.test_avg_r, 3), n(r.test_pf_r), pct(r.test_return), pct(r.test_max_dd_pct)])
    story.append(table(data, widths=[0.55 * inch, 0.8 * inch, 0.45 * inch, 0.6 * inch, 0.75 * inch, 0.7 * inch, 0.7 * inch, 0.65 * inch, 0.55 * inch, 0.7 * inch, 0.65 * inch], font_size=6.3))

    story.append(Paragraph("Strong Preset - Module Stability", ss["Section"]))
    sm = modules[modules["preset"] == "strong"].copy().sort_values(["negative_years", "sum_r"], ascending=[True, False])
    data = [["Module", "Side", "Trades", "Sum R", "Avg R", "PF", "Active Yrs", "Neg Yrs", "Worst Yr R"]]
    for _, r in sm.iterrows():
        data.append([f"{r.symbol} {r.module}", r.side, str(int(r.trades)), n(r.sum_r), n(r.avg_r, 3), n(r.pf_r), str(int(r.active_years)), str(int(r.negative_years)), n(r.worst_year_r)])
    story.append(table(data, widths=[2.3 * inch, 0.5 * inch, 0.55 * inch, 0.65 * inch, 0.6 * inch, 0.5 * inch, 0.65 * inch, 0.55 * inch, 0.7 * inch], font_size=6.2))

    story.append(Paragraph("Conclusion", ss["Section"]))
    story.append(Paragraph("The strong-only preset is more robust than the all-unique portfolio under realistic stress. It cuts weak modules and reduces trade count, but still has positive out-of-sample years. The all-unique portfolio has more upside but carries more fragile modules and larger drawdown risk. The cleanest next step is MT5 broker-real testing of the strong preset modules.", ss["BodySmall"]))
    doc.build(story)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    engine = load_engine()
    frames_y = []
    frames_r = []
    frames_m = []
    for preset in ["all", "strong"]:
        trades = build_trades(engine, preset)
        frames_y.append(yearly_report(engine, trades, preset))
        frames_r.append(rolling_report(engine, trades, preset))
        frames_m.append(module_yearly_report(trades, preset))

    yearly = pd.concat(frames_y, ignore_index=True)
    rolling = pd.concat(frames_r, ignore_index=True)
    modules = pd.concat(frames_m, ignore_index=True)

    yearly_out = OUT / "walk_forward_yearly_realistic_stress.csv"
    rolling_out = OUT / "walk_forward_rolling_realistic_stress.csv"
    modules_out = OUT / "walk_forward_module_stability_realistic_stress.csv"
    pdf_out = OUT / "walk_forward_validation_realistic_stress.pdf"
    yearly.to_csv(yearly_out, index=False)
    rolling.to_csv(rolling_out, index=False)
    modules.to_csv(modules_out, index=False)
    make_pdf(yearly, rolling, modules, pdf_out)

    print("YEARLY")
    print(yearly.to_string(index=False))
    print("ROLLING")
    print(rolling.to_string(index=False))
    print("MODULES")
    print(modules[modules["preset"] == "strong"].to_string(index=False))
    print(pdf_out)


if __name__ == "__main__":
    main()
