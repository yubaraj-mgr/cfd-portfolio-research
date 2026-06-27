"""
Portfolio Weekly + Monthly Consistency — FLAT % (non-compounded)
Shows honest period-by-period % based on SumR * risk_pct per trade.
No compound blowup. Shows what % your account moves each week/month.
"""
import pandas as pd
from pathlib import Path

CSV   = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\portfolio_trades.csv")
df    = pd.read_csv(CSV, parse_dates=["entry_dt", "exit_dt"])
SPLIT = 2023

# ── Risk % per module ──────────────────────────────────────────────────────────
RISK_MAP = {
    "USTEC_EMA20_Reclaim" : 0.25,
    "USTEC_NR7_Short"     : 0.25,
    "US500_NR7_Short"     : 0.25,
}
DEFAULT_RISK = 1.0
df["risk_pct"] = df["module"].map(RISK_MAP).fillna(DEFAULT_RISK)

# % contribution per trade = r_net * risk_pct (flat, NOT compounded)
df["pct_contrib"] = df["r_net"] * df["risk_pct"]

df = df.sort_values("entry_dt").reset_index(drop=True)
df["month"] = df["entry_dt"].dt.to_period("M")
df["week"]  = df["entry_dt"].dt.to_period("W")

def summarise(grouped_col):
    rows = []
    for period, grp in df.groupby(grouped_col):
        pct = grp["pct_contrib"].sum()   # flat % for the period
        rows.append({
            "period" : period,
            "N"      : len(grp),
            "pct"    : round(pct, 2),
            "oos"    : period.year >= SPLIT
        })
    return rows

month_rows = summarise("month")
week_rows  = summarise("week")

# ─── MONTHLY ──────────────────────────────────────────────────────────────────
print("="*65)
print("  MONTHLY % ACCOUNT MOVE  (flat, non-compounded)")
print("="*65)
print(f"  {'Month':<10} {'N':>5}  {'% Move':>8}  ")
print("  " + "-"*40)

m_pos = m_neg = oos_pos = oos_neg = 0
for r in month_rows:
    sign = "✅" if r["pct"] > 0 else "❌"
    oos  = "← OOS" if r["oos"] else ""
    print(f"  {str(r['period']):<10} {r['N']:>5}  {r['pct']:>+7.2f}%  {sign} {oos}")
    if r["pct"] > 0: m_pos += 1
    else: m_neg += 1
    if r["oos"]:
        if r["pct"] > 0: oos_pos += 1
        else: oos_neg += 1

tm = m_pos + m_neg
om = oos_pos + oos_neg
print()
print(f"  TOTAL MONTHS : {tm}  →  ✅ {m_pos}  ❌ {m_neg}  ({round(m_pos/tm*100,1)}% positive)")
print(f"  OOS MONTHS   : {om}  →  ✅ {oos_pos}  ❌ {oos_neg}  ({round(oos_pos/om*100,1) if om else 0}% positive)")
print(f"  Avg positive month : +{round(sum(r['pct'] for r in month_rows if r['pct']>0)/max(m_pos,1),1)}%")
print(f"  Avg negative month :  {round(sum(r['pct'] for r in month_rows if r['pct']<0)/max(m_neg,1),1)}%")

# ─── WEEKLY SUMMARY ───────────────────────────────────────────────────────────
print()
print("="*65)
print("  WEEKLY % ACCOUNT MOVE — SUMMARY")
print("="*65)

w_pos = w_neg = oos_wpos = oos_wneg = 0
for r in week_rows:
    if r["pct"] > 0: w_pos += 1
    else: w_neg += 1
    if r["oos"]:
        if r["pct"] > 0: oos_wpos += 1
        else: oos_wneg += 1

tw = w_pos + w_neg
ow = oos_wpos + oos_wneg
print(f"  TOTAL WEEKS  : {tw}  →  ✅ {w_pos}  ❌ {w_neg}  ({round(w_pos/tw*100,1)}% positive)")
print(f"  OOS WEEKS    : {ow}  →  ✅ {oos_wpos}  ❌ {oos_wneg}  ({round(oos_wpos/ow*100,1) if ow else 0}% positive)")
print(f"  Avg positive week  : +{round(sum(r['pct'] for r in week_rows if r['pct']>0)/max(w_pos,1),1)}%")
print(f"  Avg negative week  :  {round(sum(r['pct'] for r in week_rows if r['pct']<0)/max(w_neg,1),1)}%")

wdf = sorted(week_rows, key=lambda x: x["pct"])
print()
print("  WORST 10 WEEKS:")
for r in wdf[:10]:
    oos = "← OOS" if r["oos"] else ""
    print(f"    {str(r['period']):<20}  N={r['N']:>4}  {r['pct']:>+8.2f}%  {oos}")
print()
print("  BEST 10 WEEKS:")
for r in wdf[-10:]:
    oos = "← OOS" if r["oos"] else ""
    print(f"    {str(r['period']):<20}  N={r['N']:>4}  {r['pct']:>+8.2f}%  {oos}")

# ─── FULL WEEKLY LIST ─────────────────────────────────────────────────────────
print()
print("="*65)
print("  FULL WEEKLY LIST")
print("="*65)
print(f"  {'Week':<22} {'N':>5}  {'% Move':>8}")
print("  " + "-"*42)
for r in week_rows:
    sign = "✅" if r["pct"] > 0 else "❌"
    oos  = "← OOS" if r["oos"] else ""
    print(f"  {str(r['period']):<22} {r['N']:>5}  {r['pct']:>+7.2f}%  {sign} {oos}")

# ─── OVERALL FLAT RETURN ──────────────────────────────────────────────────────
total_flat = df["pct_contrib"].sum()
print(f"\n  Total flat % return (non-compounded) : +{round(total_flat,1)}%")
print(f"  If compounded realistically at low risk, annual return would be much lower than 875% CAGR")
print("Done.")
