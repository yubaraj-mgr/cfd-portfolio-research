"""
Backtest reporting — extended stats, returns tables, curves, and a self-contained
HTML report. Pure numpy/pandas + hand-rolled SVG (no matplotlib/reportlab needed).

Reuses portfolio_backtest_full.compute_stats for the headline metrics so the
numbers match the canonical engine; adds expectancy, longest losing streak,
monthly/yearly returns, and the drawdown curve.
"""

import html

import numpy as np
import pandas as pd

import portfolio_backtest_full as pbf

# All modules main() attempts (GBPJPY_Short is intentionally commented out there).
EXPECTED_MODULES = [
    "AUDJPY_Long", "AUDJPY_Short", "GBPJPY_Long",
    "USDJPY_Long", "USDJPY_Short", "EURUSD_FailedNR7_Short",
    "BTC_EMA50_Long", "BTC_Momentum_Long", "BTC_PDL_Sweep_Long",
    "BTC_D1Bear_Short", "BTC_H4PDH2_Short",
    "USTEC_EMA20_Reclaim", "USTEC_NR7_Short",
    "US500_PDL_Sweep", "US500_NR7_Short",
    "XAUUSD_InsideBreakout", "XAUUSD_EMA20_Reclaim",
]
SKIP_REASONS = {
    "GBPJPY_Short": "Commented out in main() (regime failure 2023-2026) — excluded by design.",
    "BTC_H4PDH2_Short": "Requires BTC H4 data; skipped automatically if H4 candles are absent.",
}


# ───────────────────────────── STATS ──────────────────────────────────────────

def longest_losing_streak(equity_df):
    """Max run of consecutive losing closed trades (pnl < 0), in trade order."""
    if equity_df.empty:
        return 0
    s = equity_df.sort_values("exit_dt")["pnl"].values
    streak = best = 0
    for p in s:
        if p < 0:
            streak += 1
            best = max(best, streak)
        else:
            streak = 0
    return int(best)


def full_stats(trades_df, equity_df, initial):
    base = pbf.compute_stats(trades_df, equity_df, initial)
    r = trades_df["r_net"].dropna()
    base["expectancy_R"]     = float(r.mean()) if len(r) else 0.0
    base["expectancy_money"] = float(equity_df["pnl"].mean()) if len(equity_df) else 0.0
    base["longest_losing_streak"] = longest_losing_streak(equity_df)
    base["initial_capital"]  = initial
    return base


def _period_returns(equity_df, initial, freq):
    """End-of-period equity and period-over-period % return."""
    if equity_df.empty:
        return pd.DataFrame(columns=["period", "end_equity", "return_pct"])
    e = equity_df.copy()
    e["exit_dt"] = pd.to_datetime(e["exit_dt"])
    series = e.sort_values("exit_dt").set_index("exit_dt")["equity"].resample(freq).last().dropna()
    rows, prev = [], float(initial)
    label = "%Y-%m" if freq == "ME" else "%Y"
    for ts, eq in series.items():
        rows.append({"period": ts.strftime(label),
                     "end_equity": round(float(eq), 2),
                     "return_pct": round((eq / prev - 1) * 100, 2)})
        prev = float(eq)
    return pd.DataFrame(rows)


def monthly_returns(equity_df, initial):
    return _period_returns(equity_df, initial, "ME")


def yearly_returns(equity_df, initial):
    return _period_returns(equity_df, initial, "YE")


def drawdown_curve(equity_df, initial):
    if equity_df.empty:
        return pd.DataFrame(columns=["exit_dt", "equity", "peak", "dd_pct"])
    e = equity_df.sort_values("exit_dt").copy()
    eq = e["equity"].values.astype(float)
    peak = np.maximum.accumulate(np.concatenate([[initial], eq]))[1:]
    e["peak"] = peak
    e["dd_pct"] = (eq - peak) / peak * 100
    return e[["exit_dt", "equity", "peak", "dd_pct"]]


def per_strategy(trades_df):
    rows = []
    for mod, grp in trades_df.groupby("module"):
        r = grp["r_net"].dropna()
        gp = float(r[r > 0].sum()); gl = float(abs(r[r < 0].sum()))
        rows.append({
            "Module": mod, "Symbol": grp["symbol"].iloc[0], "N": len(r),
            "WR%": round(float((r > 0).mean() * 100), 1) if len(r) else 0,
            "AvgR": round(float(r.mean()), 3) if len(r) else 0,
            "SumR": round(float(r.sum()), 1),
            "PF": round(gp / gl, 2) if gl > 0 else "inf",
        })
    return pd.DataFrame(rows).sort_values("SumR", ascending=False)


def per_symbol(trades_df):
    rows = []
    for sym, grp in trades_df.groupby("symbol"):
        r = grp["r_net"].dropna()
        gp = float(r[r > 0].sum()); gl = float(abs(r[r < 0].sum()))
        rows.append({
            "Symbol": sym, "N": len(r),
            "WR%": round(float((r > 0).mean() * 100), 1) if len(r) else 0,
            "AvgR": round(float(r.mean()), 3) if len(r) else 0,
            "SumR": round(float(r.sum()), 1),
            "PF": round(gp / gl, 2) if gl > 0 else "inf",
        })
    return pd.DataFrame(rows).sort_values("SumR", ascending=False)


def module_status(trades_df):
    present = set(trades_df["module"].unique())
    rows = []
    for m in EXPECTED_MODULES:
        if m in present:
            n = int((trades_df["module"] == m).sum())
            rows.append({"Module": m, "Status": "ACTIVE", "Trades": n, "Reason": ""})
        else:
            rows.append({"Module": m, "Status": "SKIPPED", "Trades": 0,
                         "Reason": SKIP_REASONS.get(m, "No trades produced (no signals or data missing).")})
    rows.append({"Module": "GBPJPY_Short", "Status": "EXCLUDED", "Trades": 0,
                 "Reason": SKIP_REASONS["GBPJPY_Short"]})
    return pd.DataFrame(rows)


# ───────────────────────────── DATA AUDIT ─────────────────────────────────────

_TF_SECONDS = {"H1": 3600, "H4": 14400, "Daily": 86400}


def _gap_stats(dt_series, tf_seconds):
    """(approx intra-week missing bars, duplicate bars). Weekend/holiday gaps
    are excluded from 'missing' on a best-effort basis."""
    dt = pd.to_datetime(dt_series)
    dups = int(len(dt) - dt.nunique())
    s = pd.Series(sorted(dt.unique()))
    missing = 0
    for i in range(1, len(s)):
        a, b = pd.Timestamp(s.iloc[i - 1]), pd.Timestamp(s.iloc[i])
        gap = (b - a).total_seconds()
        if gap > tf_seconds * 1.5:
            spans_weekend = any((a + pd.Timedelta(days=d)).weekday() >= 5
                                for d in range(0, int(gap // 86400) + 1))
            if not spans_weekend:
                missing += int(round(gap / tf_seconds)) - 1
    return int(missing), dups


def data_audit(files, broker, server, tz_note):
    """files: list of (symbol, timeframe, path). Reads each via the engine's own
    loader for consistency and returns an audit DataFrame."""
    rows = []
    for symbol, tf, path in files:
        rec = {"symbol": symbol, "timeframe": tf, "mt5_broker_server": f"{broker} / {server}",
               "file_path": str(path), "start_date": "", "end_date": "", "row_count": 0,
               "missing_bars": "", "duplicate_bars": "", "timezone_server_time": tz_note,
               "status": "MISSING"}
        try:
            if not path.exists():
                rec["status"] = "MISSING"; rec["start_date"] = "(file not found)"
            else:
                df = pbf._read_csv(path)
                rec["row_count"] = len(df)
                rec["start_date"] = str(df["dt"].iloc[0])
                rec["end_date"] = str(df["dt"].iloc[-1])
                miss, dups = _gap_stats(df["dt"], _TF_SECONDS.get(tf, 3600))
                rec["missing_bars"] = miss
                rec["duplicate_bars"] = dups
                rec["status"] = "OK" if len(df) > 0 and dups == 0 else "CHECK"
        except Exception as e:  # noqa: BLE001
            rec["status"] = "ERROR"; rec["missing_bars"] = f"{type(e).__name__}: {e}"
        rows.append(rec)
    return pd.DataFrame(rows)


# ───────────────────────────── SVG CHARTS ─────────────────────────────────────

def _svg_line(values, color, width=880, height=240, pad=34, zero_line=False):
    vals = [float(v) for v in values if v == v]  # drop NaN
    if len(vals) < 2:
        return "<svg></svg>"
    if len(vals) > 1500:                          # downsample for size
        step = len(vals) / 1500.0
        vals = [vals[int(i * step)] for i in range(1500)]
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1.0
    n = len(vals)

    def x(i): return pad + (width - 2 * pad) * i / (n - 1)
    def y(v): return pad + (height - 2 * pad) * (1 - (v - lo) / rng)

    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals))
    parts = [f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" '
             f'style="width:100%;height:auto;background:#fafafa;border:1px solid #ddd">']
    parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.5" points="{pts}"/>')
    if zero_line and lo < 0 < hi:
        y0 = y(0.0)
        parts.append(f'<line x1="{pad}" y1="{y0:.1f}" x2="{width - pad}" y2="{y0:.1f}" '
                     f'stroke="#999" stroke-dasharray="4 3" stroke-width="1"/>')
    parts.append(f'<text x="4" y="{pad}" font-size="11" fill="#555">{hi:,.2f}</text>')
    parts.append(f'<text x="4" y="{height - pad + 10}" font-size="11" fill="#555">{lo:,.2f}</text>')
    parts.append("</svg>")
    return "".join(parts)


# ───────────────────────────── HTML ───────────────────────────────────────────

def _table(df, title):
    h = [f"<h3>{html.escape(title)}</h3>", '<table>']
    h.append("<tr>" + "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns) + "</tr>")
    for _, row in df.iterrows():
        h.append("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in row) + "</tr>")
    h.append("</table>")
    return "\n".join(h)


def write_html(path, meta, stats, eq_svg, dd_svg, per_strat, per_sym,
               yearly, monthly, modstatus, audit_df):
    s = stats
    headline = [
        ("Data source", meta["data_source"]),
        ("Broker / server", meta["broker_server"]),
        ("Initial capital", f"${s['initial_capital']:,.0f}"),
        ("Leverage", meta["leverage"]),
        ("Risk model", meta["risk_model"]),
        ("Final equity", f"${s['final_equity']:,.2f}"),
        ("Net profit", f"${s['net_profit']:,.2f}"),
        ("Total return", f"{s['total_return_pct']:,.1f}%"),
        ("CAGR", f"{s['cagr_pct']:,.2f}%"),
        ("Max drawdown", f"{s['max_dd_pct']:,.2f}%"),
        ("Profit factor", f"{s['profit_factor']:.2f}" if s['profit_factor'] != float('inf') else "inf"),
        ("Win rate", f"{s['win_rate_pct']:.1f}%"),
        ("Total trades", f"{s['trades']:,}"),
        ("Average R", f"{s['avg_r']:.3f}"),
        ("Expectancy (R)", f"{s['expectancy_R']:.3f}"),
        ("Expectancy ($/trade)", f"${s['expectancy_money']:,.2f}"),
        ("Longest losing streak", f"{s['longest_losing_streak']}"),
        ("Span (years)", f"{s['years']:.2f}"),
    ]
    hl = "".join(f"<tr><td><b>{html.escape(k)}</b></td><td>{html.escape(v)}</td></tr>" for k, v in headline)
    css = ("body{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#222}"
           "table{border-collapse:collapse;margin:8px 0 20px;font-size:13px}"
           "th,td{border:1px solid #ccc;padding:4px 8px;text-align:right}"
           "th{background:#f0f0f0}td:first-child,th:first-child{text-align:left}"
           "h1{font-size:20px}h3{margin-top:26px}.note{color:#a00;font-size:13px}")
    parts = [f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style>",
             "<title>MT5 Portfolio Backtest</title></head><body>",
             "<h1>Whole-Portfolio Backtest — MT5 Broker-CFD Candles</h1>",
             f"<p class='note'>{html.escape(meta['banner'])}</p>",
             "<h3>Headline</h3><table>", hl, "</table>",
             "<h3>Equity curve (closed-trade equity)</h3>", eq_svg,
             "<h3>Drawdown curve (%)</h3>", dd_svg,
             _table(modstatus, "Active / skipped modules"),
             _table(per_strat, "Per-strategy performance"),
             _table(per_sym, "Per-symbol performance"),
             _table(yearly, "Yearly returns"),
             _table(monthly, "Monthly returns"),
             _table(audit_df, "Data audit (MT5 candles used)"),
             "</body></html>"]
    path.write_text("\n".join(parts), encoding="utf-8")
