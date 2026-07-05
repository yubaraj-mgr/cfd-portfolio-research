# BACKTEST REALISM RULEBOOK

The consolidated rule set that makes this desk's backtests broker-exact. Built across
three audits: the HONESTY RE-COST (baseline 8, `docs/FABLE5_DESK_AUDIT.md`), the gate
calibration (baseline 9, `docs/GATE_CALIBRATION_AUDIT.md`), and the broker-reality sim
(`research/broker_reality/`). Any new sim/study that violates one of these is
unvalidated by definition.

**The punchline these rules bought:** return barely moved — the RISK was what was
understated (maxDD -22% -> -39.9%, drought net-negative, ~9.8yr max underwater).
Realism doesn't make a backtest worse; it makes it honest.

## A. Fills & execution
1. **The entry bar can kill you.** Exits (incl. the stop) are checked on the SAME bar
   you enter — no free first bar. (`pbf` sim)
2. **Gapped stops fill at the OPEN**, not at the stop price — you eat the whole gap,
   both directions.
3. **Shorts stop out at the ASK** — spread surcharge on short SL fills.
4. **No lookahead, ever:** signal on a CLOSED bar, entry next bar's open, stop captured
   at the trigger bar (indicators use completed bars only).

## B. Costs
5. **Measured spreads from OUR broker only** — never vendor claims. Gold 0.19 (not
   0.09), WTI 0.12 (was a zero-spread bug), US500 0.41, USTEC 0.97, EURUSD 0.00010.
   Judge tight-stop gold at >= 0.19. (`pbf.SPREAD_PRICE`)
6. **FX commission folded into the spread** — no commission-free fantasy.
7. **Swap per calendar night, scale-free**, verified vs the LIVE terminal: model = 0.97x
   of BB spec; Wednesday-3x rollover gold/FX, Friday-3x indices; BTC swap to spec.
8. **2x spread stress in every gauntlet.** Failing 2x ALONE = PARK + re-measure the
   live spread (never a solo kill). Spread doubles; swap stays 1x. Report 3x, never
   gate on it.

## C. Sizing & broker limits
9. **No impossible micro-lots:** size rounds to the NEAREST real broker volume step
   (`src/execution/sizing.py`, `lot_by_risk`).
10. **Trades below min lot are SKIPPED** — never forced up to min lot (flooring
    doubles gold's DD; settled null).
11. **Real lot CAPS from the live terminal** (gold vol_max 50, US500 500...). No
    unlimited compounding — ORB saturates ~$250K equity; below ~$250K the frozen
    numbers are broker-exact.
12. **Leverage reality:** peak concurrent exposure = 82.5x equity -> the book needs
    >= 1:200 (1:500 ideal); 1:30 silently guts the edge at any capital.

## D. Accounting
13. **Money-accounting verify (MANDATORY):** multi-leg/managed P&L is re-booked on the
    POSITION (entry-frozen hedge/lots) — never on a drifting indicator. Parity must
    verify MONEY, not signals. (The rule that exposed the fake RV sleeve: +67R -> -1.3R.)
14. **Judge on r_net, never gross:** every trade passes `pbf.apply_costs`
    (cost_r = spread/stop_dist + swap nights).

## E. Data
15. **Trust windows:** no study uses a file outside its `clean_from` window in
    `research/data_quality/DEEP_DATA_MANIFEST.md`. Re-run the generator after any data
    refresh. Fake bars fabricate fake trades.
16. **Mid-file holes need a span guard** (2026-07-05 lesson): `clean_from` alone misses
    holes INSIDE the window — any hold-N-days sim must check the TRUE calendar span of
    each trade (entry->exit) and reject trades that silently bridge a data hole (the
    USTEC 2023 hole minted a +11.9R "weekend" hold that was really 11 weeks).
17. **Deep validation on second-broker data** (Dukascopy 26yr) — 2018+ data alone hides
    the 2013-17 drought that decides whether an edge is real.

## F. Live reconciliation (where the rules get enforced after deploy)
18. **Realized-vs-intended risk/lot on live tickets is checked; a mismatch is a BUG,
    not noise.** (Caught the $7.58-vs-$12 coarse-step index trade and the too-cheap
    gold spread.) Any sub-0.95-DSR waiver deploy owes a realized-vs-modeled cost
    reconcile within weeks of going live.
