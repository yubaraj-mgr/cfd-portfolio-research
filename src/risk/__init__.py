"""
Risk layer.

Position sizing (LotByRisk / risk%) and, in future, portfolio-level limits:
max open trades, daily loss limit, margin monitoring. Risk% is applied to equity
at trade entry and lot sizes always round down (conservative).

See ARCHITECTURE.md §2 (Risk Layer) and PROJECT_HANDOVER.md §7. Empty until the
sizing logic is extracted, verified against current behavior.
"""
