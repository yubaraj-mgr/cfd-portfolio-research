"""
Human-readable "why am I standing aside" status for the trend-gated long books.

Several modules (all gold + the index longs) only fire when the instrument is in
a confirmed DAILY uptrend: D1 close > D1 EMA200 AND EMA200 sloping up. When that
gate is FAIL the modules generate no signal at all — which from the outside looks
like silence. This logs the gate state each bar so the silence is explained.

Reuses add_d1_features (the SAME indicator the strategies use) on the SAME candles
the engine just evaluated (LIVE_DIR), so it can't drift from the real gate.
"""
from pathlib import Path

import portfolio_backtest_full as pbf
from src.data.indicators import add_d1_features

# (symbol, friendly name) for the D1-EMA200-bull-gated long books.
GATED = [("XAUUSD.a", "gold"), ("USTEC.a", "Nasdaq"), ("US500.a", "S&P")]


def gate_summary(data_dir):
    """One compact line summarising each trend-gated book's D1 regime, e.g.
    'GATES | gold: DOWNTREND (longs off; 4016<EMA200 4367) | Nasdaq: uptrend armed'.
    Returns None if no candles are available yet."""
    parts = []
    for sym, name in GATED:
        p = Path(data_dir) / f"{sym}_Daily.csv"
        if not p.exists():
            continue
        try:
            r = add_d1_features(pbf._read_csv(p)).iloc[-1]
            bull = (r["close"] > r["ema200"]) and (r["slope200"] > 0)
            if bull:
                parts.append(f"{name}: uptrend armed")
            else:
                why = "close<EMA200" if r["close"] <= r["ema200"] else "EMA200 falling"
                parts.append(f"{name}: DOWNTREND (longs off; {why} {r['close']:.0f}/EMA200 {r['ema200']:.0f})")
        except Exception as e:  # noqa: BLE001 — a logging aid must never break the bar
            parts.append(f"{name}: gate n/a ({type(e).__name__})")
    return ("GATES | " + " | ".join(parts)) if parts else None
