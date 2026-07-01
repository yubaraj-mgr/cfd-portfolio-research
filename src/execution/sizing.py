"""
Position sizing — risk-based lot calculation from LIVE account equity.

Risk a fixed % of equity, derive lot size from the stop distance and the symbol's
tick economics, then round to the NEAREST broker volume step (unbiased — round-down
systematically under-risks, badly on coarse-step index symbols). A trade whose ideal
lot is below the broker minimum is SKIPPED, never forced up to min lot (that oversizes
the wide tail). NOTE: the deprecated MQL5 strategy EAs still round down — this Python
live path is the source of truth (see architecture-python-brain-mql5-hands).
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

    # SKIP if we can't even reach the broker minimum. We never force a too-wide-stop
    # trade up to min lot — that oversizes the wildest setups and doubles gold's
    # drawdown (tested & rejected). The wide tail stays skipped.
    if raw_lot < vol_min:
        return 0.0, (f"computed lot {raw_lot:.6f} below broker min {vol_min} "
                     f"(risk_money={risk_money:.2f}, risk_per_lot={risk_per_lot:.6f})")

    # For a tradeable trade, round to the NEAREST volume step (not down). Round-down
    # systematically under-risks — worst on coarse-step symbols like the indices
    # (0.10 step): a 0.158-lot ideal floored to 0.10 risks ~35% under target. Nearest
    # is unbiased, so realized risk tracks the intended risk_pct. The wide tail is
    # already skipped above, so this never over-bets it.
    steps = math.floor(raw_lot / vol_step + 0.5)
    lot = steps * vol_step
    lot = min(lot, vol_max)
    lot = round(lot, 8)              # guard floating-point dust from the step multiply
    if lot < vol_min:               # safety: a tradeable trade never rounds below min
        lot = vol_min
    return lot, "ok"
