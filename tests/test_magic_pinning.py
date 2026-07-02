"""
Magic numbers are DERIVED from MODULE_META insertion order (990000 + index + 1).
If anyone inserts or reorders a module, every later module's magic silently
SHIFTS — and on the next engine start, live open positions are attributed to the
WRONG modules (wrong timeouts, wrong sleeve handling, wrong alerts). Audit
finding HIGH-3 (2026-07-02).

This test freezes the exact assignment that live positions currently carry at
the broker. APPENDING a new module (new magic) is safe and passes; any shift of
an existing module fails loudly. If this test ever blocks you: append, never
insert — or migrate the live positions' magics deliberately first.
"""
from src.strategy.module_meta import MODULE_MAGIC

FROZEN_MAGIC = {
    "AUDJPY_Long":                 990001,
    "AUDJPY_Short":                990002,
    "GBPJPY_Long":                 990003,
    "USDJPY_Long":                 990004,
    "USDJPY_Short":                990005,
    "EURUSD_FailedNR7_Short":      990006,
    "EURUSD_MR_DipFade_Long":      990007,
    "USDJPY_MR_DipFade_Long":      990008,
    "USDCHF_MR_StretchFade_Short": 990009,
    "USTEC_D1EMA50_Reclaim":       990010,
    "USTEC_NR7_Short":             990011,
    "US500_PDL_Sweep":             990012,
    "US500_NR7_Short":             990013,
    "USTEC_ORB_Long":              990014,
    "US500_ORB_Long":              990015,
    "XAUUSD_InsideBreakout":       990016,
    "XAUUSD_EMA20_Reclaim":        990017,
    "BTC_EMA50_Long":              990018,
    "BTC_Momentum_Long":           990019,
    "BTC_PDL_Sweep_Long":          990020,
    "BTC_D1Bear_Short":            990021,
    "BTC_H4PDH2_Short":            990022,
    "WTI_Donchian55_Short":        990023,
    "EQ_Friday_Long":              990024,
    "Carry_Long":                  990025,
    "RV_Spread_MR":                990026,
    "RV_Spread_XAUWTI":            990027,
}


def test_every_frozen_magic_is_unchanged():
    for module, magic in FROZEN_MAGIC.items():
        assert MODULE_MAGIC.get(module) == magic, (
            f"MAGIC SHIFT: {module} is now {MODULE_MAGIC.get(module)}, was {magic}. "
            f"A module was inserted/reordered in MODULE_META — live open positions "
            f"under the old magics would be MISATTRIBUTED. Append new modules at the "
            f"END, or migrate live positions first."
        )


def test_no_magic_collisions():
    seen = {}
    for module, magic in MODULE_MAGIC.items():
        assert magic not in seen, f"magic {magic} assigned to both {seen[magic]} and {module}"
        seen[magic] = module


def test_new_modules_only_appended():
    # every frozen module must still exist; new ones must use magics above the max
    missing = [m for m in FROZEN_MAGIC if m not in MODULE_MAGIC]
    assert not missing, f"frozen modules removed from MODULE_META: {missing}"
    ceiling = max(FROZEN_MAGIC.values())
    for module, magic in MODULE_MAGIC.items():
        if module not in FROZEN_MAGIC:
            assert magic > ceiling, (
                f"new module {module} got magic {magic} <= {ceiling} — it was "
                f"INSERTED, not appended"
            )
