"""
generate_combined_pdf.py — render the combined post-campaign portfolio report to a polished PDF.
Reuses the metrics from build_combined_report.py; reportlab + matplotlib (in-memory charts).
Output: COMBINED_PORTFOLIO_REPORT.pdf
"""
import io, sys, pathlib, importlib.util
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("bcr", ROOT / "reports/combined_portfolio/build_combined_report.py")
B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)   # computes everything

NAVY = colors.HexColor("#1a2b4a"); BLUE = colors.HexColor("#2e6da4"); GREEN = colors.HexColor("#2e8b57")
LIGHT = colors.HexColor("#eef2f7"); GREY = colors.HexColor("#666666")
ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Title"], textColor=NAVY, fontSize=20, spaceAfter=4)
SUB = ParagraphStyle("SUB", parent=ss["Normal"], textColor=GREY, fontSize=9, spaceAfter=10)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], textColor=BLUE, fontSize=13, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("BODY", parent=ss["Normal"], fontSize=9.5, leading=13)
WARN = ParagraphStyle("WARN", parent=ss["Normal"], fontSize=8.5, leading=12, textColor=colors.HexColor("#8a4b00"),
                      backColor=colors.HexColor("#fff5e6"), borderPadding=6, leftIndent=2, rightIndent=2, spaceAfter=8)


def tbl(data, widths, header=True, hl=None):
    t = Table(data, colWidths=widths)
    st = [("FONTSIZE", (0, 0), (-1, -1), 8.5), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
          ("ALIGN", (0, 0), (0, -1), "LEFT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("LINEBELOW", (0, 0), (-1, 0), 0.8, NAVY) if header else ("FONTSIZE", (0, 0), (-1, -1), 8.5),
          ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]), ("TOPPADDING", (0, 0), (-1, -1), 3),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header: st.append(("BACKGROUND", (0, 0), (-1, 0), NAVY)); st.append(("TEXTCOLOR", (0, 0), (-1, 0), colors.white))
    if hl:
        for r in hl: st.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#e6f0ff")))
    t.setStyle(TableStyle(st)); return t


def chart(fig):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=130, bbox_inches="tight"); plt.close(fig); buf.seek(0)
    return buf


mb, mc, peryr, crash = B.mb, B.mc, B.peryr, B.crash
base_m, combo_m = B.base_m, B.combo_m
story = []
story.append(Paragraph("Combined Portfolio — Institutional Report", H1))
story.append(Paragraph("Post-campaign: 21-module momentum book + crude crash-short + carry (5 pairs) + Friday-long · "
                       "risk-weighted · Dukascopy deep history incl. the 2013–17 drought · generated 2026-06-28", SUB))

story.append(Paragraph("Headline — baseline vs full portfolio", H2))
def pct(x): return f"{x*100:.1f}%"
hdr = ["Metric", "Baseline", "Full portfolio"]
rows = [["Sharpe (ann)", f"{mb['sharpe']:.2f}", f"{mc['sharpe']:.2f}"],
        ["Sortino (ann)", f"{mb['sortino']:.2f}", f"{mc['sortino']:.2f}"],
        ["Drought (2013–17) drawdown", pct(mb['drought_dd']), pct(mc['drought_dd'])],
        ["Max drawdown", pct(mb['maxdd']), pct(mc['maxdd'])],
        ["Calmar", f"{mb['calmar']:.2f}", f"{mc['calmar']:.2f}"],
        ["% positive months", pct(mb['pos']), pct(mc['pos'])],
        ["Annualised vol", pct(mb['vol']), pct(mc['vol'])],
        ["Worst month", pct(mb['worst']), pct(mc['worst'])]]
story.append(tbl([hdr] + rows, [7.5 * cm, 4 * cm, 4 * cm], hl=[1, 3, 6]))
story.append(Spacer(1, 6))
story.append(Paragraph("<b>The honest read:</b> Sharpe %.2f → %.2f, drought drawdown %s → %s, Calmar %.2f → %.2f, "
                       "%%-positive-months %s → %s, crash protection stronger — <b>higher risk-adjusted return AND a "
                       "shallower drought.</b>" % (mb['sharpe'], mc['sharpe'], pct(mb['drought_dd']), pct(mc['drought_dd']),
                       mb['calmar'], mc['calmar'], pct(mb['pos']), pct(mc['pos'])), BODY))
story.append(Paragraph("⚠️ Total/annualised/per-year return %s are fixed-fractional COMPOUNDING FANTASY (reinvested, "
                       "no withdrawals/size-caps) — not a forecast. Trust the ratios &amp; drawdowns above, which are "
                       "capital/leverage-independent.", WARN))
story.append(Paragraph("Crash / regime survival (risk-weighted): 2008 GFC <b>%+.0f%%</b> · 2020 COVID <b>%+.0f%%</b> · "
                       "2022 bear <b>%+.0f%%</b>." % (crash[2008], crash[2020], crash[2022]), BODY))

# equity curve (log) + per-year bars
cb = (1 + base_m).cumprod(); cc = (1 + combo_m).cumprod()
fig, ax = plt.subplots(figsize=(7.4, 2.7))
ax.semilogy(cb.index, cb.values, color="#999999", lw=1.4, label="Baseline (21-module)")
ax.semilogy(cc.index, cc.values, color="#2e6da4", lw=1.8, label="Full portfolio")
ax.axvspan(B.D0, B.D1, color="#ffd9d9", alpha=0.5, label="2013–17 drought")
ax.set_title("Risk-weighted equity (log) — fantasy-scaled, shape is what matters", fontsize=9)
ax.legend(fontsize=7, loc="upper left"); ax.grid(True, which="both", alpha=0.25); ax.tick_params(labelsize=7)
story.append(Image(chart(fig), width=16 * cm, height=5.8 * cm))

story.append(PageBreak())
story.append(Paragraph("Per-year return (risk-weighted %)", H2))
story.append(Paragraph("Compounding-fantasy scale; read the <i>direction</i> (drought years going green/flatter), not the magnitudes.", SUB))
pr = [["Year", "Baseline", "Full"]] + [[str(y), f"{r['baseline']:+.1f}%", f"{r['combined']:+.1f}%"] for y, r in peryr.iterrows()]
# split into two columns for compactness
half = (len(pr) + 1) // 2
left = pr[:half]; right = [pr[0]] + pr[half:]
story.append(Table([[tbl(left, [2 * cm, 2.3 * cm, 2.3 * cm]), tbl(right, [2 * cm, 2.3 * cm, 2.3 * cm])]],
                    colWidths=[8 * cm, 8 * cm], style=[("VALIGN", (0, 0), (-1, -1), "TOP")]))

story.append(Spacer(1, 10))
story.append(Paragraph("Edge-family diversification — 3 → 6 families", H2))
fam = [["Family", "Role", "Status"],
       ["Momentum (15)", "trends + crashes", "core engine"],
       ["Mean-reversion (4)", "range snap-back", "book"],
       ["Sweep (2)", "stop-run reversal", "book"],
       ["Crude crash-short", "drought crash side", "deployed 0.5%"],
       ["Carry (5 pairs)", "drought calm side", "deployed 0.06%×5"],
       ["Calendar (Friday)", "uncorrelated return", "deployed 0.25%"],
       ["Relative-value spread", "market-neutral", "validated (DSR 0.61)"]]
story.append(tbl(fam, [4.5 * cm, 5.5 * cm, 5 * cm], hl=[4, 5, 6, 7]))
story.append(Spacer(1, 8))
story.append(Paragraph("Sleeve attribution (standalone)", H2))
sl = [["Sleeve", "Drought", "Corr", "Note"],
      ["Crude short", "+37R @2× cost", "−0.05", "crash hedge; PF 1.02 real spread"],
      ["Carry basket (5)", "+13.7%", "−0.06", "calm hedge; swap 89–99% real"],
      ["Friday-long", "+29R", "+0.01", "return booster (net-long)"],
      ["RV spread", "+29R", "+0.07", "market-neutral; DSR 0.61"]]
story.append(tbl(sl, [3.5 * cm, 3 * cm, 2 * cm, 6.5 * cm]))
story.append(Spacer(1, 8))
story.append(Paragraph("Honest caveats", H2))
for c in ["Backtested on Dukascopy deep history — live will differ; start small.",
          "Carry shown at ~20% notional proxy; fat-tailed unwinds offset by the crash hedges.",
          "Full-curve max drawdown is dominated by the 2002–05 thin-FX era (pre-sleeve data), not the drought.",
          "Relative-value spread not yet in the curve (needs the 2-leg EA).",
          "Return %s are compounding fantasy; only the ratios/drawdowns are real."]:
    story.append(Paragraph("• " + c, BODY))

out = ROOT / "reports/combined_portfolio/COMBINED_PORTFOLIO_REPORT.pdf"
SimpleDocTemplate(str(out), pagesize=A4, topMargin=1.4 * cm, bottomMargin=1.2 * cm,
                  leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                  title="Combined Portfolio Institutional Report").build(story)
print(f"wrote {out}  ({out.stat().st_size//1024} KB)")
