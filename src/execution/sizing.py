"""
Position sizing — risk-based lot calculation from LIVE account equity.

Mirrors the EA's LotByRisk / the backtest sizing convention: risk a fixed % of
equity, derive lot size from the stop distance and the symbol's tick economics,
and ALWAYS round the lot DOWN to the broker's volume step (conservative).
"""

import math


def lot_by_risk(equity, risk_pct, stop_dist, tick_size, tick_value,
                vol_min, vol_step, vol_max):
    """
    Returns (lot, reason).

    equity      : account equity (currency units)
    risk_pct    : percent of equity to risk on this trade (e.g. 0.25)
    stop_dist   : stop distance in PRICE units (positive)
    tick_size   : symbol minimum price increment
    tick_value  : account-currency value of one tick for one lot
    vol_min/step/max : broker volume constraints

    lot == 0.0 means "do not trade" and `reason` explains why.
    """
    if stop_dist is None or stop_dist <= 0 or math.isnan(stop_dist):
        return 0.0, f"invalid stop_dist={stop_dist}"
    if tick_size <= 0 or tick_value <= 0:
        return 0.0, f"invalid tick economics tick_size={tick_size} tick_value={tick_value}"
    if equity <= 0:
        return 0.0, f"non-positive equity={equity}"

    risk_money = equity * risk_pct / 100.0
    value_per_price_per_lot = tick_value / tick_size      # currency per 1.0 price move, per lot
    risk_per_lot = stop_dist * value_per_price_per_lot
    if risk_per_lot <= 0:
        return 0.0, "risk_per_lot<=0"

    raw_lot = risk_money / risk_per_lot
    # round DOWN to the broker volume step
    steps = math.floor(raw_lot / vol_step)
    lot = steps * vol_step
    lot = min(lot, vol_max)
    # guard floating point dust from the step multiply
    lot = round(lot, 8)

    if lot < vol_min:
        return 0.0, (f"computed lot {raw_lot:.6f} rounds below broker min {vol_min} "
                     f"(risk_money={risk_money:.2f}, risk_per_lot={risk_per_lot:.6f})")
    return lot, "ok"
