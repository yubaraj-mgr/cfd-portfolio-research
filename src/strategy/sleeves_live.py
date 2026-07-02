"""
Live multi-leg SLEEVE logic — pure functions, NO MT5.

The single-symbol modules flow through portfolio_live.evaluate() (one signal ->
one order). The three composite sleeves can't: they are either calendar-driven
(Friday), regime-gated and held continuously (Carry), or genuinely 2-leg and
beta-neutral (the RV spreads). Their EXECUTION glue lives in
src/execution/sleeve_manager.py; the DECISION logic lives here so it is unit-
testable with plain DataFrames and parity-checkable against the research source.

Source of truth these mirror (research/new_portfolio_dollar_curve.py):
  * friday()   — D1 resample, dayofweek==4 -> LONG, exit +3 days, risk unit = H1 ATR14.
  * rv_trades() — rolling-beta spread, z>=entry short-A/long-B (and mirror), exit on
                  z-cross-0 / |z|>=stop / held>=hold (in D1 bars). beta-neutral legs.
  * carry      — monthly-return overlay: hold the 5 long pairs while the crude
                  stress flag is calm (0); flatten on stress (1). Risk unit = D1 ATR14.

tests/test_sleeves_parity.py asserts these reproduce the research trades exactly.
"""

from src.data.indicators import atr as _atr
from src.strategy.module_meta import MODULE_RISK_PCT

# ── sleeve specs (the live registry mirrors the research call sites) ─────────────
# Friday: two index longs, each at the EQ_Friday_Long risk, held ~3 days.
FRIDAY = {
    "module":     "EQ_Friday_Long",
    "symbols":    ["US500.a", "USTEC.a"],
    "hold_hours": 72,                       # entry Fri close -> exit Mon close (+3 days)
}

# Carry: long pairs at the Carry_Long per-pair risk, held while calm. BlackBull pays
# POSITIVE swap_long ONLY on AUDJPY/GBPJPY/USDCHF (+5.15/+6.31/+4.89). NZDJPY (-0.56) and
# CADJPY (-0.35) are NEGATIVE swap on BlackBull -> DROPPED 2026-07-02: holding them long is
# anti-carry (you PAY swap for FX risk with no carry pay). GBPJPY still auto-skips <~$12K
# (min-lot). Existing NZDJPY/CADJPY demo positions flatten on the next crude-stress event.
CARRY = {
    "module": "Carry_Long",
    "pairs":  ["AUDJPY.a", "GBPJPY.a", "USDCHF.a"],
}

# RV spreads: a = the "rich/expensive when z high" leg, b = the hedge leg.
RV_SPECS = [
    {"module": "RV_Spread_MR",     "a": "USTEC.a",  "b": "US500.a",
     "win": 20, "entry": 2.5, "stop": 3.5, "hold_days": 40},
    {"module": "RV_Spread_XAUWTI", "a": "XAUUSD.a", "b": "WTI",
     "win": 20, "entry": 3.0, "stop": 3.5, "hold_days": 40},
]


def risk_pct(module):
    """The calibrated per-trade risk % (single source of truth = MODULE_RISK_PCT).
    For Carry this is PER PAIR (5 x 0.06% = 0.30% total carry book)."""
    return float(MODULE_RISK_PCT[module])


# ── Friday ───────────────────────────────────────────────────────────────────────
def atr14_last(ohlc_df):
    """Last ATR14 value (SMA-14 of true range — byte-identical to the backtest's
    indicators.atr). Risk unit for the no-hard-stop sleeves. NaN if too few bars."""
    if ohlc_df is None or len(ohlc_df) < 15:
        return None
    v = _atr(ohlc_df, 14).iloc[-1]
    return None if v != v else float(v)        # NaN -> None


def latest_d1_is_friday(d1_df):
    """True when the most recent CLOSED daily bar is a Friday (dayofweek==4). The
    backtest enters at Friday's daily close; live fires once that bar has closed."""
    if d1_df is None or len(d1_df) == 0:
        return False
    return int(d1_df["dt"].iloc[-1].dayofweek) == 4


# ── RV spreads ────────────────────────────────────────────────────────────────────
def rv_compute(a_close, b_close, win):
    """Rolling-beta spread z-score, transcribed verbatim from rv_trades():
        beta = cov(a,b)/var(b) over `win`;  sp = a - beta*b
        z    = (sp - mean_win(sp)) / std_win(sp);  sd = std_win(sp)
    Returns (z_last, beta_last, sd_last) using the most recent COMPLETED bar, or
    (None, None, None) if there isn't enough overlapping history."""
    import pandas as pd
    df = pd.concat([a_close.rename("a"), b_close.rename("b")], axis=1).dropna()
    if len(df) < win + 2:
        return None, None, None
    beta = df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var()
    sp = df["a"] - beta * df["b"]
    sd = sp.rolling(win).std()
    z = (sp - sp.rolling(win).mean()) / sd
    zl, bl, sdl = z.iloc[-1], beta.iloc[-1], sd.iloc[-1]
    if any(v != v for v in (zl, bl, sdl)):     # any NaN
        return None, None, None
    return float(zl), float(bl), float(sdl)


def rv_entry_side(z, entry):
    """Desired NEW position from a flat book, mirroring rv_trades' open rule:
        z >= +entry -> spread rich  -> SHORT a / LONG b   ('short_a')
        z <= -entry -> spread cheap -> LONG a / SHORT b   ('long_a')
    None when |z| < entry (no entry)."""
    if z is None:
        return None
    if z >= entry:
        return "short_a"
    if z <= -entry:
        return "long_a"
    return None


def rv_should_exit(side, z, held_days, stop, hold_days):
    """rv_trades' exit rule (any of): revert through 0, soft z-stop, or time stop.
        long_a  exits when z >= 0   (spread reverted up)
        short_a exits when z <= 0   (spread reverted down)
        either  exits when |z| >= stop  or  held_days >= hold_days
    """
    if z is None:
        return False
    if side == "long_a" and z >= 0:
        return True
    if side == "short_a" and z <= 0:
        return True
    if abs(z) >= stop:
        return True
    if hold_days > 0 and held_days >= hold_days:
        return True
    return False


def rv_gap(entry_z, stop):
    """Entry-z risk normalization, clamped — verbatim from rv_trades:
        gap = max(stop - |entry_z|, 0.25)."""
    return max(stop - abs(entry_z), 0.25)


def rv_leg_lots(equity, risk_pct_val, gap, sd, beta,
                va, vb, a_min, a_step, a_max, b_min, b_step, b_max):
    """Beta-neutral 2-leg sizing for one spread trade.

    Spread S = P_a - beta*P_b (in A-price units). Holding +lot_a of A and a
    matched B hedge, the dollar P&L for a 1.0 move in S is lot_a*va, where
    va = tick_value/tick_size (currency per 1.0 price move per lot). The trade
    risks risk_pct of equity over a `gap*sd` adverse spread move:

        lot_a = risk_money / (va * gap * sd)
        lot_b = beta * lot_a * va / vb          (neutralizes A's sensitivity to B)

    Lots are rounded DOWN to each leg's step (conservative). Returns
    (lot_a, lot_b, reason); lot_a<=0 means "don't trade".
    """
    import math
    if None in (equity, gap, sd, beta, va, vb) or sd <= 0 or gap <= 0 or va <= 0 or vb <= 0:
        return 0.0, 0.0, "invalid sizing inputs"
    if equity <= 0:
        return 0.0, 0.0, f"non-positive equity={equity}"

    risk_money = equity * risk_pct_val / 100.0
    raw_a = risk_money / (va * gap * sd)
    lot_a = math.floor(raw_a / a_step) * a_step
    lot_a = round(min(lot_a, a_max), 8)
    if lot_a < a_min:
        return 0.0, 0.0, (f"leg-A lot {raw_a:.4f} rounds below min {a_min} "
                          f"(risk_money={risk_money:.2f}, gap={gap:.3f}, sd={sd:.5f})")

    raw_b = abs(beta) * lot_a * va / vb
    lot_b = math.floor(raw_b / b_step) * b_step
    lot_b = round(min(lot_b, b_max), 8)
    if lot_b < b_min:
        return 0.0, 0.0, (f"leg-B lot {raw_b:.4f} rounds below min {b_min} "
                          f"(beta={beta:.4f})")
    return lot_a, lot_b, "ok"


def rv_leg_sides(spread_side, beta):
    """Map a spread side to concrete ('long'|'short') for each leg.
    long_a  -> A long;  B is the hedge: short if beta>0 else long.
    short_a -> A short; B is the hedge: long  if beta>0 else short."""
    if spread_side == "long_a":
        a_side = "long"
    elif spread_side == "short_a":
        a_side = "short"
    else:
        raise ValueError(f"bad spread_side {spread_side}")
    # B opposes A scaled by beta; a negative beta flips the hedge direction.
    b_opposes = (beta >= 0)
    if a_side == "long":
        b_side = "short" if b_opposes else "long"
    else:
        b_side = "long" if b_opposes else "short"
    return a_side, b_side
