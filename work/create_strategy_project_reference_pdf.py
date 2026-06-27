from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new")
OUT = ROOT / "outputs"
PDF = OUT / "strategy_project_reference_manual.pdf"

MT5_EXPERTS = Path(
    r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Experts"
)


def styles():
    ss = getSampleStyleSheet()
    ss.add(
        ParagraphStyle(
            "TitleCenter",
            parent=ss["Title"],
            fontName="Helvetica-Bold",
            fontSize=20,
            leading=24,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#111827"),
            spaceAfter=12,
        )
    )
    ss.add(
        ParagraphStyle(
            "Section",
            parent=ss["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=colors.HexColor("#111827"),
            spaceBefore=12,
            spaceAfter=6,
        )
    )
    ss.add(
        ParagraphStyle(
            "BodySmall",
            parent=ss["BodyText"],
            fontSize=8.8,
            leading=11.5,
            textColor=colors.HexColor("#374151"),
            spaceAfter=5,
        )
    )
    ss.add(
        ParagraphStyle(
            "Tiny",
            parent=ss["BodyText"],
            fontSize=7.4,
            leading=9.2,
            textColor=colors.HexColor("#374151"),
        )
    )
    return ss


def table(data, widths=None, header=True, font_size=7.2):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    cmds = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", font_size),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D1D5DB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        cmds += [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", font_size),
        ]
    t.setStyle(TableStyle(cmds))
    return t


def page_number(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#6B7280"))
    canvas.drawRightString(7.65 * inch, 0.35 * inch, f"Page {doc.page}")
    canvas.restoreState()


def code_block(text: str, ss):
    return Preformatted(text.strip(), ss["Tiny"])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ss = styles()
    doc = SimpleDocTemplate(
        str(PDF),
        pagesize=A4,
        leftMargin=0.52 * inch,
        rightMargin=0.52 * inch,
        topMargin=0.48 * inch,
        bottomMargin=0.5 * inch,
    )
    story = []

    story.append(Paragraph("Trading Strategy Project Reference Manual", ss["TitleCenter"]))
    story.append(
        Paragraph(
            "Purpose: a clean reference for the MT5 and Python strategy research we built together. "
            "This document explains what each strategy is, where the files are, how the reports are generated, "
            "what passed stress testing, what was removed, and what must still be validated in MT5.",
            ss["BodySmall"],
        )
    )

    story.append(Paragraph("1. Current Project Goal", ss["Section"]))
    story.append(
        Paragraph(
            "The goal is to run a diversified CFD strategy portfolio on one account using H1/D1 style setups. "
            "Every setup is accepted unless a selected preset removes weaker modules. Position sizing is risk based: "
            "each trade risks a fixed percent of current closed account equity. The Python reports are research tools; "
            "MT5 must still be used for broker-exact execution checks.",
            ss["BodySmall"],
        )
    )

    story.append(Paragraph("2. Important Folders", ss["Section"]))
    story.append(
        table(
            [
                ["Item", "Path"],
                ["Codex workspace", str(ROOT)],
                ["User-facing reports", str(OUT)],
                ["MT5 Experts folder", str(MT5_EXPERTS)],
                ["BTC local candle copy", str(ROOT / "work" / "candles" / "BTC")],
                ["MT5 candle exports", r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018"],
            ],
            widths=[1.55 * inch, 5.35 * inch],
            font_size=6.8,
        )
    )

    story.append(Paragraph("3. MT5 Strategy Files", ss["Section"]))
    strategy_rows = [
        ["EA", "Role", "Status"],
        ["BTC_H1_D1_Stacked_Portfolio_EA", "BTC portfolio: 3 long modules + 2 short modules", "Active"],
        ["JPY_ThreePair_LongShort_Portfolio_EA", "JPY basket: AUDJPY, GBPJPY, USDJPY long/short modules", "Active"],
        ["US500_H1D1_PDL_Sweep_EA", "S&P 500 previous-day-low sweep long", "Active"],
        ["USTEC_H1D1_EMA20_Reclaim_EA", "Nasdaq/USTEC H1 EMA20 reclaim long", "Active"],
        ["XAUUSD_H1D1_Inside_Breakout_EA", "Gold inside-day H1 breakout long", "Active"],
        ["AUDJPY_H1D1_LongShort_Combined_EA", "Individual JPY component", "Do not double-count with JPY basket"],
        ["GBPJPY_H1H4_LongShort_Combined_EA", "Individual JPY component", "Do not double-count with JPY basket"],
        ["USDJPY_H1D1_LongShort_Combined_EA", "Individual JPY component", "Do not double-count with JPY basket"],
    ]
    story.append(table(strategy_rows, widths=[2.35 * inch, 3.35 * inch, 1.2 * inch]))

    story.append(Paragraph("4. Unique Portfolio Definition", ss["Section"]))
    story.append(
        Paragraph(
            "The all-unique portfolio includes BTC, the JPY basket, US500, USTEC, and XAUUSD. "
            "The individual AUDJPY, GBPJPY and USDJPY EAs are not added separately because the JPY basket already contains those trades. "
            "Counting both would duplicate exposure and inflate performance.",
            ss["BodySmall"],
        )
    )

    story.append(Paragraph("5. Base All-Unique Report Result", ss["Section"]))
    story.append(
        table(
            [
                ["Metric", "Value"],
                ["Initial capital", "$10,000"],
                ["Risk", "0.5% per trade"],
                ["Trades", "2,594"],
                ["Final equity", "$891,632"],
                ["Net profit", "$881,632"],
                ["Total return", "8,816.3%"],
                ["CAGR", "70.9%"],
                ["Max closed drawdown", "-15.1%"],
                ["Profit factor", "1.75"],
                ["Max active trades", "6"],
                ["Max active risk", "3.0%"],
            ],
            widths=[2.2 * inch, 2.0 * inch],
        )
    )
    story.append(
        Paragraph(
            "Important: these base numbers are intentionally optimistic because they are gross of spread, commission, swap, slippage and MT5 fill behavior. "
            "We do not trust the final compounded dollar number as live expectation. We trust it as a signal-ranking and portfolio-shape research result.",
            ss["BodySmall"],
        )
    )

    story.append(PageBreak())
    story.append(Paragraph("6. Realistic Stress Test", ss["Section"]))
    story.append(
        Paragraph(
            "After measuring stop size versus daily ATR, 0.05R was selected as a realistic portfolio-wide cost stress. "
            "Some modules, especially US500 and BTC sweep-style trades, have tighter stops and are more cost sensitive. "
            "XAU and some wider breakout modules are less cost sensitive.",
            ss["BodySmall"],
        )
    )
    stress_rows = [
        ["Stress setting", "Value"],
        ["Cost drag", "-0.05R every trade"],
        ["Winner haircut", "Winners multiplied by 0.90"],
        ["Loser slippage", "Losers forced to -1.10R"],
        ["Monte Carlo", "1,000 shuffled runs"],
        ["Purpose", "Realistic broker/live execution drag"],
    ]
    story.append(table(stress_rows, widths=[2.0 * inch, 3.3 * inch]))

    story.append(Paragraph("7. Brutal Stress Test", ss["Section"]))
    story.append(
        Paragraph(
            "The brutal stress used -0.10R cost, winners multiplied by 0.80, and losers forced to -1.20R. "
            "This destroyed the portfolio even at very low risk. We concluded this is a disaster survival test, not a fair normal pass/fail test. "
            "Most H1/D1 strategies would fail that because 2,594 trades x -0.10R alone removes 259.4R before other penalties.",
            ss["BodySmall"],
        )
    )

    story.append(Paragraph("8. Stop Tightness Findings", ss["Section"]))
    stop_rows = [
        ["Module", "Median stop vs daily ATR", "Comment"],
        ["BTC H4 EMA50 PDH2 short", "14%", "Very cost sensitive"],
        ["US500 PDL sweep", "17%", "Cost sensitive; spread median about 0.056R"],
        ["GBPJPY short", "17%", "Tight and weak under stress"],
        ["BTC PDL sweep", "17.5%", "Weak after stress"],
        ["AUDJPY long/short", "22-24%", "Medium"],
        ["BTC EMA50 reclaim", "25%", "Medium, weak under stress"],
        ["USTEC EMA20 reclaim", "31%", "Cleaner"],
        ["BTC D1 EMA50 short", "40%", "Wider and good"],
        ["USDJPY long", "41%", "Wider but not selected strong"],
        ["XAU inside breakout", "55%", "Wide and clean"],
        ["BTC D1 green breakout", "81%", "Wide but failed stress"],
    ]
    story.append(table(stop_rows, widths=[2.4 * inch, 1.35 * inch, 2.6 * inch], font_size=6.9))

    story.append(Paragraph("9. Strong-Only Preset", ss["Section"]))
    story.append(
        Paragraph(
            "The strong-only preset keeps modules that carried the portfolio under realistic stress and removes weaker/dragging modules. "
            "This preset is activated by setting PORTFOLIO_PRESET='strong' in PowerShell.",
            ss["BodySmall"],
        )
    )
    strong_rows = [
        ["Kept module", "Reason"],
        ["US500 PDL sweep", "Strong R contribution, PF about 1.79 under stress"],
        ["XAU inside breakout", "Clean wide-stop module, PF about 1.57 under stress"],
        ["USTEC EMA20 reclaim", "Small count but high quality, PF about 2.12 under stress"],
        ["BTC H4 EMA50 PDH2 short", "Useful BTC short exposure"],
        ["BTC D1 EMA50 breakdown short", "Good BTC short, low standalone DD"],
        ["AUDJPY long", "Major JPY contributor"],
        ["GBPJPY long", "Useful positive contributor"],
        ["USDJPY short", "Good short module and diversification"],
    ]
    story.append(table(strong_rows, widths=[2.45 * inch, 4.15 * inch], font_size=6.9))

    story.append(Paragraph("10. Removed / Weak Modules", ss["Section"]))
    weak_rows = [
        ["Removed module", "Reason"],
        ["BTC D1 green 12h breakout long", "Negative under realistic stress"],
        ["BTC PDL sweep long", "Basically flat/weak after stress"],
        ["BTC EMA50 reclaim long", "PF below 1 under realistic stress"],
        ["AUDJPY short", "Weak and removing it improved DD"],
        ["GBPJPY short", "Very weak after stress, PF near 1"],
        ["USDJPY long", "Positive but weaker than USDJPY short for DD-focused preset"],
    ]
    story.append(table(weak_rows, widths=[2.45 * inch, 4.15 * inch], font_size=6.9))

    story.append(PageBreak())
    story.append(Paragraph("11. No-Skip Trade Counts", ss["Section"]))
    story.append(
        table(
            [
                ["Portfolio", "Trade count"],
                ["All unique portfolio", "2,594 trades"],
                ["Strong-only preset", "1,324 trades"],
                ["Trades removed by strong-only preset", "1,270 trades"],
                ["BTC contribution in all-unique", "793 trades"],
                ["JPY basket contribution in all-unique", "1,398 trades"],
                ["US500 contribution", "159 trades"],
                ["USTEC contribution", "82 trades"],
                ["XAUUSD contribution", "162 trades"],
            ],
            widths=[3.1 * inch, 2.0 * inch],
        )
    )
    story.append(
        Paragraph(
            "The report scripts are designed to accept every setup in the selected portfolio. For the all-unique and strong-only reports, no portfolio cap is applied. "
            "Trade removal only happens when PORTFOLIO_PRESET='strong' is used intentionally.",
            ss["BodySmall"],
        )
    )

    story.append(Paragraph("12. Main Python Report Scripts", ss["Section"]))
    script_rows = [
        ["Script", "Purpose"],
        ["generate_all_unique_strategies_shared_account_report.py", "Main all-unique / strong-only portfolio report, stress tests, Monte Carlo"],
        ["generate_btc_jpy_shared_account_report.py", "BTC + JPY shared account report"],
        ["generate_btc_long_short_report.py", "BTC-only institutional report"],
        ["generate_jpy_cfd_10k_report.py", "JPY basket institutional report"],
        ["verify_btc_long_short_combined.py", "BTC combined count verification"],
        ["verify_jpy_portfolio_counts.py", "JPY basket count verification"],
    ]
    story.append(table(script_rows, widths=[3.0 * inch, 3.5 * inch], font_size=6.8))

    story.append(Paragraph("13. PowerShell Commands", ss["Section"]))
    story.append(Paragraph("All-unique realistic stress, 3K account, 1% risk:", ss["BodySmall"]))
    story.append(
        code_block(
            r'''
cd "C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new"
$env:INITIAL_CAPITAL="3000"
$env:RISK_PER_TRADE="1%"
$env:AUTO_OPEN_PDF="1"
$env:PDF_FILENAME="all_unique_3k_1risk_realistic_stress_report.pdf"
$env:PORTFOLIO_PRESET="all"
$env:STRESS_COST_R="0.05"
$env:STRESS_WINNER_MULT="0.90"
$env:STRESS_LOSS_R="-1.10"
$env:MONTE_CARLO_RUNS="1000"
$env:MONTE_CARLO_SEED="42"
& "C:\Users\yubar\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" ".\work\generate_all_unique_strategies_shared_account_report.py"
''',
            ss,
        )
    )

    story.append(Paragraph("Strong-only realistic stress, 3K account, 2% risk:", ss["BodySmall"]))
    story.append(
        code_block(
            r'''
cd "C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new"
$env:INITIAL_CAPITAL="3000"
$env:RISK_PER_TRADE="2%"
$env:AUTO_OPEN_PDF="1"
$env:PDF_FILENAME="strong_only_3k_2risk_realistic_stress_report.pdf"
$env:PORTFOLIO_PRESET="strong"
$env:STRESS_COST_R="0.05"
$env:STRESS_WINNER_MULT="0.90"
$env:STRESS_LOSS_R="-1.10"
$env:MONTE_CARLO_RUNS="1000"
$env:MONTE_CARLO_SEED="42"
& "C:\Users\yubar\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" ".\work\generate_all_unique_strategies_shared_account_report.py"
''',
            ss,
        )
    )

    story.append(PageBreak())
    story.append(Paragraph("14. MT5 Validation Notes", ss["Section"]))
    story.append(
        Paragraph(
            "Python reports are not broker-exact. Before live use, each EA must be tested in MT5 with the broker's symbol, spread, commissions, swap, tick model and account mode. "
            "For exact comparison, export MT5 Strategy Tester deals and compare row by row against the Python ledger.",
            ss["BodySmall"],
        )
    )
    mt5_rows = [
        ["Risk", "Why it matters"],
        ["Spread/slippage", "Tight stops turn small spread into larger R-cost"],
        ["Swap/commission", "Python reports are gross of these costs"],
        ["Hedging vs netting", "Stacked modules need independent positions/magic numbers"],
        ["Date range mismatch", "MT5 and Python must use same data window"],
        ["Indicator mismatch", "MT5 EMA/ATR can differ slightly from pandas calculations"],
        ["Open PDF lock", "If a report PDF is open in Adobe, Python cannot overwrite it; change PDF_FILENAME or close the file"],
    ]
    story.append(table(mt5_rows, widths=[1.7 * inch, 4.8 * inch], font_size=7.0))

    story.append(Paragraph("15. Current Working Conclusion", ss["Section"]))
    story.append(
        Paragraph(
            "The original all-unique portfolio has strong upside but too many weaker modules if the goal is lower drawdown. "
            "The cleaner direction is the strong-only preset, especially under realistic stress. The strongest current pieces are US500, XAU, USTEC, BTC shorts, AUDJPY long, GBPJPY long and USDJPY short. "
            "The weakest pieces are several BTC long modules and weaker JPY shorts. The next professional step is MT5 tester validation for the strong-only set using broker-real costs.",
            ss["BodySmall"],
        )
    )

    doc.build(story, onFirstPage=page_number, onLaterPages=page_number)
    print(PDF)


if __name__ == "__main__":
    main()
