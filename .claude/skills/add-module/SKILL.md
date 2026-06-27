---
name: add-module
description: >
  Use when adding a new strategy module to the portfolio (after edge-research has VALIDATED it) —
  e.g. "add this strategy to the portfolio", "wire up the new module", "deploy this edge into the
  live engine". Encodes the exact 6-step source-of-truth-first pattern (build func -> module_meta ->
  src/strategy -> registry -> parity test -> verify + re-baseline) so every module is added
  consistently and stays parity-clean.
---

# Add a Strategy Module

Only do this AFTER the edge is validated (see the `edge-research` skill). Python is the source of
truth; mirror to MQL5 after (see `mql5-parity`). The live engine is **demo-gated** — adding a module
does not put real money at risk, but treat it as production.

## The 6 steps (mirror an existing add, e.g. EURUSD_FailedNR7 or the MR sleeve)

1. **`portfolio_backtest_full.py` (source of truth)** — add a `build_<name>()` / `<name>()` function
   that returns the trade list via `sim(...)`. Add the call in `main()` so it joins `all_trades`.
   Keep the signal no-lookahead (closed bar -> next-bar entry); apply the right stop_fn / RR / max_hold
   / one_per_day / allow_overlap.

2. **`src/strategy/module_meta.py`** — add an entry to `MODULE_META`:
   `"<Name>": ("<SYMBOL>.a", "long"|"short", <max_hold_bars>, <allow_overlap bool>)`, and a
   `MODULE_RISK_PCT["<Name>"] = <pct>` (per-strategy fixed risk; new magic auto-assigns at 990000+i+1).

3. **`src/strategy/<name>.py`** — the live module: `build()`, `stop_dist_fn`, and the
   `NAME / SYMBOL / SIDE / RR / MAX_HOLD` constants. Reuse `src/data/indicators.py` (its
   `atr14/ema/slope` are byte-identical to the research lab -> no drift).

4. **`src/strategy/registry.py`** — register the new module so the live engine serves it.

5. **`tests/test_<name>_parity.py`** — assert the live module reproduces the monolith
   **trade-for-trade** (same count, identical trades). This is the no-drift gate.

6. **Verify + re-baseline.** Run `python -m pytest tests/ -q` (the parity test + the rest) and a full
   backtest. The output `portfolio_trades.csv` CHANGES (a module was added) -> the golden-master
   regression will go red. If the change is intended, **re-baseline the 3 hashes in
   `tests/test_regression.py`** to the new verified output, then commit.

## Sanity checks before declaring done
- Run `python dq.py "SELECT module, COUNT(*) n, AVG(r_net) avgR, ... FROM 'portfolio_trades.csv'
  GROUP BY 1"` and confirm the new module's stats match the research numbers (count, avgR, PF).
- Confirm it's a **distinct** edge, not concentration — a diversifier that lowers drawdown beats a
  thin edge that only adds R (see `edge-research` decision protocol).
- Drawdown is controlled by the module's **risk %**, never by exit-meddling.

## Then (only if it also runs as a live MQL5 EA)
Follow the `mql5-parity` skill to mirror the logic into the EA, recompile, run the headless parity
backtest, and have the user re-migrate the VPS. The repo pre-push hook will block the push until the
parity tests + (re-baselined) golden-master are green.
