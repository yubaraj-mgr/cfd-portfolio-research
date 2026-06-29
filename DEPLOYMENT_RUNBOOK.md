# DEPLOYMENT RUNBOOK — making the post-campaign book the main portfolio

_Generated 2026-06-29. Everything below is LOCALLY ready; the VPS/live steps are the user's._

## 0. Pre-flight DECISIONS (resolve first — these block a correct deploy)
- [ ] **Override file** — `VPS_Migration_Package/Common_Files/portfolio_risk_percent.txt` is `0.5000`.
      This forces a FLAT 0.5%/trade and IGNORES every per-module weight in `module_meta.py`.
      DECIDE: keep flat 0.5% (global drought-trim lever) **OR** remove/disable it to use per-module
      drawdown-parity weights. Set the file on the VPS to match your choice. You cannot have both.
- [ ] **XAU-WTI cost confirm** — run the live-terminal real-spread gate on the broker's actual
      XAUUSD + WTI before turning RV_Spread_XAUWTI_EA on (same final gate the USTEC-US500 spread had).

## 1. Sync the two corrected EAs to the VPS
- [ ] `US500_H1D1_PDL_Sweep_EA` — M2 risk now **0.085** (was stale 0.17). Recompile + redeploy.
- [ ] `XAUUSD_H1D1_Inside_Breakout_EA` — M2 reward now **8.8** (was stale 7.0). Terminal copy already
      8.8 + parity MATCH; just make sure the VPS .ex5 is the 8.8 build.

## 2. Deploy the new market-neutral spread (after gate 0)
- [ ] `RV_Spread_XAUWTI_EA.ex5` (magic **26270009**) — already compiled 0/0, parity-verified, in
      `VPS_Migration_Package/MQL5/Experts/`. Attach to a **XAUUSD (gold)** chart; set **SymbolB** to your
      broker's WTI CFD symbol (verify it — default is `XTIUSD`). Risk 0.10%. Must stay running (soft z-stop).

## 3. Confirm the rest of the live set is attached + running
- [ ] Momentum/MR book EAs (the core engine)
- [ ] `WTI_Donchian55_Short_EA` (crude, 26270005) · `EQ_Friday_Long` · `Carry_Long` (26270007)
- [ ] `RV_Spread_USTEC_US500_EA` (26270008) — NOTE: this one is in the terminal + outputs/ but was NOT in
      `VPS_Migration_Package/MQL5/Experts/`; confirm it's actually live on the VPS or copy it over.

## 4. Post-deploy verification
- [ ] Each EA logs its module + magic on init; confirm no "symbol not available" / "lot rounds to 0" warnings.
- [ ] Spread EAs: confirm BOTH legs fill (one-legged-fill guard should auto-unwind).
- [ ] Start small — these are backtest numbers; live will differ.

## Source-of-truth integrity (already green locally)
- Golden master `portfolio_backtest_full.py` reproduces 15,449 trades / -30.4% DD / 641% CAGR (unchanged).
- EA-vs-source drift guard `tests/test_ea_source_parity.py` = 12/12 green (every EA risk%/RR matches source).
- Full test suite 54 passed.
