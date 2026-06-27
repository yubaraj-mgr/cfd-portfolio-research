"""
Money-denominated portfolio report (NOT R-multiples).

Shows, per module and for the whole book: win%, average $ win, average $ loss,
average $ per trade, $ per year, and total $ — under FIXED risk (non-compounding)
so the averages are actually meaningful (the compounding equity curve is not).

Usage (cmd):
    set PYTHONUTF8=1
    python money_report.py            # default $10,000 account
    python money_report.py 10371      # your live demo equity
"""
import sys
import pandas as pd

ACCOUNT = float(sys.argv[1]) if len(sys.argv) > 1 else 10000.0

# per-module fixed risk % (kept in sync with src/strategy/module_meta.py)
try:
    from src.strategy.module_meta import MODULE_RISK_PCT
except Exception:
    MODULE_RISK_PCT = {
        "XAUUSD_EMA20_Reclaim": 0.10, "USTEC_D1EMA50_Reclaim": 0.10,
        "XAUUSD_InsideBreakout": 0.52, "US500_NR7_Short": 0.17, "USTEC_NR7_Short": 0.10,
        "USDJPY_Long": 0.68, "AUDJPY_Long": 0.42, "GBPJPY_Long": 0.67,
        "USDJPY_MR_DipFade_Long": 0.97, "AUDJPY_Short": 0.65, "US500_PDL_Sweep": 1.00,
        "EURUSD_FailedNR7_Short": 1.00, "EURUSD_MR_DipFade_Long": 0.83,
        "USDCHF_MR_StretchFade_Short": 1.00, "BTC_EMA50_Long": 1.00, "BTC_D1Bear_Short": 1.00,
        "USDJPY_Short": 1.00, "BTC_PDL_Sweep_Long": 1.00, "BTC_Momentum_Long": 1.00,
    }

df = pd.read_csv("portfolio_trades.csv")
df["entry_dt"] = pd.to_datetime(df["entry_dt"])
df["risk_pct"] = df["module"].map(MODULE_RISK_PCT).fillna(1.0)
# $ P&L per trade at FIXED risk on a constant account (no compounding)
df["usd"] = ACCOUNT * df["risk_pct"] / 100.0 * df["r_net"]
yrs = max((df["entry_dt"].max() - df["entry_dt"].min()).days / 365.25, 0.01)


def block(g):
    w = g[g.usd > 0]["usd"]; l = g[g.usd < 0]["usd"]
    return pd.Series({
        "N": len(g), "Win%": round((g.usd > 0).mean() * 100, 1),
        "AvgWin$": round(w.mean(), 2) if len(w) else 0.0,
        "AvgLoss$": round(l.mean(), 2) if len(l) else 0.0,
        "Avg$/trade": round(g.usd.mean(), 2),
        "$/year": round(g.usd.sum() / yrs, 0),
        "Total$": round(g.usd.sum(), 0),
    })


print("=" * 104)
print(f"  MONEY REPORT — fixed risk, NON-compounding, account = ${ACCOUNT:,.0f}   (period {yrs:.1f} yrs)")
print("=" * 104)
per = df.groupby("module").apply(block).sort_values("Total$", ascending=False)
print(f"{'Module':<28}{'N':>6}{'Win%':>6}{'AvgWin$':>9}{'AvgLoss$':>10}{'Avg$/trade':>12}{'$/year':>10}{'Total$':>11}")
print("-" * 104)
for mod, r in per.iterrows():
    print(f"{mod:<28}{int(r['N']):>6}{r['Win%']:>6.1f}{r['AvgWin$']:>9.2f}{r['AvgLoss$']:>10.2f}"
          f"{r['Avg$/trade']:>12.2f}{r['$/year']:>10,.0f}{r['Total$']:>11,.0f}")

p = block(df)
print("-" * 104)
print(f"{'PORTFOLIO':<28}{int(p['N']):>6}{p['Win%']:>6.1f}{p['AvgWin$']:>9.2f}{p['AvgLoss$']:>10.2f}"
      f"{p['Avg$/trade']:>12.2f}{p['$/year']:>10,.0f}{p['Total$']:>11,.0f}")

# ── Yearly breakdown ────────────────────────────────────────────────────────
df["year"] = df["entry_dt"].dt.year
df["month"] = df["entry_dt"].dt.month
print("\n" + "=" * 64)
print(f"  YEARLY ($, fixed risk, account ${ACCOUNT:,.0f})")
print("=" * 64)
print(f"{'Year':>6}{'N':>7}{'Win%':>7}{'Avg$/trade':>13}{'Total$':>13}")
print("-" * 64)
for y, g in df.groupby("year"):
    print(f"{y:>6}{len(g):>7}{(g.usd > 0).mean() * 100:>6.1f}%{g.usd.mean():>13.2f}{g.usd.sum():>13,.0f}")

# ── Monthly grid (year x month) ─────────────────────────────────────────────
piv = df.pivot_table(index="year", columns="month", values="usd", aggfunc="sum", fill_value=0)
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
hdr = f"{'Yr':>4}" + "".join(f"{m:>8}" for m in months) + f"{'TOTAL':>10}"
print("\n" + "=" * len(hdr))
print(f"  MONTHLY ($, fixed risk) — rows = year, cols = Jan..Dec, last col = year total")
print("=" * len(hdr))
print(hdr)
print("-" * len(hdr))
for y in piv.index:
    row = f"{y:>4}"
    tot = 0.0
    for mn in range(1, 13):
        v = float(piv.loc[y, mn]) if mn in piv.columns else 0.0
        tot += v
        row += f"{v:>8,.0f}"
    row += f"{tot:>10,.0f}"
    print(row)
# month-of-year seasonality (which calendar months are best/worst on average)
print("\n  Avg $ by calendar month (all years pooled):")
mo = df.groupby("month")["usd"].sum() / df["year"].nunique()
print("   " + "  ".join(f"{months[mn-1]} {mo.get(mn, 0):>6,.0f}" for mn in range(1, 13)))

print("\nReading it:")
print(f"  - On average you make ${p['Avg$/trade']:.2f} per trade (win {p['Win%']:.1f}% of the time).")
print(f"  - Average winner ${p['AvgWin$']:.2f}  vs  average loser ${p['AvgLoss$']:.2f}  "
      f"(win/loss size ratio {abs(p['AvgWin$']/p['AvgLoss$']):.1f}x).")
print(f"  - About ${p['$/year']:,.0f}/year on a flat ${ACCOUNT:,.0f} (no compounding).")
print(f"  - That's {p['Total$']/ACCOUNT*100:.0f}% total return over {yrs:.1f} yrs at flat risk "
      f"(compounding makes it far more, but this is the honest per-trade view).")
