# GATE AUDIT — COST CALIBRATION (key: cost-calibration)

Date: 2026-07-03. Question: are the cost assumptions that kill most candidates actually right?
Ground truth used: (a) READ-ONLY MT5 pull of ALL BlackBull demo deals 2026-06-27..07-03
(18 deals, 17 fills, 7 round trips; login 912225, BlackBullMarkets-Demo — no orders sent);
(b) measured SPREAD columns from `data/mt5_broker_blackbull/` (145k-173k M15 bars per symbol,
2008-2026); (c) current broker swap specs vs `SWAP_FRAC_NIGHT`.
Artifacts (all in `research/gate_audit/`): `cost_spread_medians.csv`, `live_deals_raw.csv`,
`live_deals_costed.csv`, `live_positions_snapshot.csv`, `live_symbol_specs.csv`,
`swap_spec_vs_model.csv`; scripts `cost_spread_medians.py`, `cost_live_deals.py`,
`cost_swap_reconcile.py`.

**Caveat up front: n = 17 fills over 5 days, demo account.** Demo fills are idealized
(0 adverse slippage observed); real-account slippage is still unmeasured. Treat per-symbol
fill numbers as point estimates, bar-spread medians (n in the thousands) as solid.

---

## 1. VERDICT IN ONE PARAGRAPH

The cost model is **accurate-to-optimistic, not pessimistic** — the account owner's "gates
too tight" suspicion is NOT supported on the cost gate. Per-symbol all-in (spread+commission)
model vs measured: 5 symbols ~accurate (USDJPY, GBPJPY, USDCHF, NAS100, BTC-spread),
2 optimistic (AUDJPY ~1.5x, BTC-swap 1.7x), 1 latent zero (WTI spread key missing in pbf, and
current WTI feed = 2.4x the spread the acceptance campaign charged), 2 pessimistic (XAUUSD
1.5x vs the CURRENT feed only — accurate vs its own 7-yr history; US500 1.4x). Plus one NEW
unmodeled expensive-direction effect: both observed short-side SL exits triggered at
spread-spike moments (3.8x and 4.7x median spread). The "2x cost stress" is defending real,
observed estimation error — realized/modeled ratios within 5 days of live data already span
0.86x-3.2x, and WTI's current spread sits ABOVE its own 2x stressed level — it is NOT
double-counting, except marginally on gold where the base model already exceeds today's feed.

---

## 2. SPREADS — MODEL vs MEASURED vs REALIZED

pbf `SPREAD_PRICE` + $7/lot FX commission vs BlackBull bar SPREAD medians and actual fills.
"All-in equiv" folds the modeled commission into pips for comparability, because the live
account charged **$0.00 commission on all 17 fills** (BlackBull plain symbols are
spread-only; the model still prices the MEX-era raw+commission account).

| symbol | model all-in (RT) | measured bars (median) | realized at fills | verdict |
|---|---|---|---|---|
| EURUSD | 0.3p + $7 = ~1.0 pip | 1.0-1.1 pip (2024-26) | entry 1.1p; RT 3.15p (SL spike) | base accurate; SL-spike optimistic |
| USDJPY | 0.2p + $7 = ~1.33 pip | 1.1-1.2 pip | no fills | ~accurate (1.15x pessimistic) |
| GBPJPY | 0.9p + $7 = ~2.0 pip | 1.8-2.2 pip | no fills | accurate |
| USDCHF | 0.5p + $7 = ~1.06 pip | (no file) tick 1.2p | full 1.2 pip (n=1) | ~accurate |
| AUDJPY | 0.4p + $7 = ~1.53 pip | tick-now 2.0p | RT 2.6 pip; entries 1.9-2.8p (n=3) | **optimistic ~1.5-1.8x** |
| XAUUSD | 0.19 | 0.18 (2019-26); 0.13 (2025); **0.12 (2026)** | no fills | accurate vs history; **pessimistic 1.5x vs current feed** |
| US500 | 0.41 | 0.30 (BB own feed 2024-26) | no fills | pessimistic 1.37x |
| NAS100 | 0.97 | (no file) tick-now 1.0 | RTs 1.40 / 0.65 (n=2); entry spreads 1.2 | ~accurate |
| BTCUSD | 12.05 | bar col unusable (99% zeros; nonzero med 6.9) | entry spread 11.99; RT 10.4 (n=1) | accurate |
| WTI | **0.0 in pbf** (missing key); 0.05 at acceptance | 0.056 (2018-26); 0.040 (2025); **0.120 (2026-06)** | entry half 0.065 (n=1) | acceptance 1x matched history; **current feed = 2.4x that, above the 2x stress (0.10)** |

Notes:
- Bar SPREAD medians pre-2023 on FX show the same 1.0-1.3 pip level back to 2008, so the wide
  FX spreads are the BlackBull feed itself, not a recent regime.
- Gold on the 2026 demo feed is pinned at 12 points (2,150 of 2,165 June bars = 0.12): the
  feed compressed after the 0.19 re-cost (2024 median 0.18, 2025 0.13). The 0.19 was a
  correct 7-yr median at the time it was set; it is now ~1.5x the live feed.
- WTI moved the OTHER way: 2025 median 0.040 -> June 2026 pinned at 0.120 (1,930/2,165 bars).

## 3. SLIPPAGE — CM2's 0.5x-spread buffer

Realized slippage vs touch across all 17 fills: **median 0.000, adverse max 0.000**, four
price improvements (NAS100 SL -2.2 pts, BTC SL -1.57, NAS100 -0.2, AUDJPY -0.003).
Demo executes at-or-better than touch. Therefore:
- CM2's +0.5x-spread slippage is **not double-counting anything measurable on demo** — demo
  realizes zero — it is unpriced insurance for the real account, which is the correct
  posture for a gate. It cannot be validated or falsified until real money trades.
- What demo DOES show is a different, unmodeled cost: **spread-spike SL triggering**. Both
  observed short-position SL exits fired at moments when the tick spread was a multiple of
  its median: EURUSD 5.2 pips (4.7x median 1.1) and NAS100 4.5 pts (3.8x). A short's SL
  triggers on the ASK; a spread spike lifts the ask and stops you out even when the bid
  (what the backtest simulates) never reached the stop. EURUSD fill: bid was 5.2 pips BELOW
  the stop at exit. With an ~18%-win book, ~4 of 5 trades exit at the SL, so this is a
  systematic optimistic bias of roughly half a spread-spike per stopped short. 2/2 is tiny n
  but the mechanism is structural.

## 4. SWAP — MODEL vs BROKER SPEC vs REALIZED ACCRUAL

`SWAP_FRAC_NIGHT` vs live spec (converted to nightly fraction-of-price at current mid),
`swap_spec_vs_model.csv`:
- **8 of 10 symbols match within 1.5%** (EURUSD 0.998, USDCHF 1.003, USDJPY 1.002, AUDJPY
  0.999, GBPJPY 1.001, XAUUSD 0.989, US500 1.008, WTI 0.987). The 2026-07-02 snapshot was
  done correctly.
- **NAS100: model 21% pessimistic** vs today's spec (-7.6%/yr modeled vs -6.2%/yr quoted).
- **BTCUSD: model 41% OPTIMISTIC** — spec is 1.70x the model (-15.4%/yr quoted vs -9.2%/yr
  modeled). BTC swap runs 7 nights/week; BTC holds of days-weeks are under-costed.
- Realized accruals: AUDJPY carry long +$0.13/3 nights = 1.17x model (receiving MORE than
  modeled — favorable); USDCHF +$0.24 = 1.38x model (favorable); EURUSD short +$3.03 =
  exactly spec x 4 units (Wednesday 3x) vs 2 calendar nights modeled — confirms the
  calendar-night model is right on average and only mismatches short Wed-crossing holds.
- **WTI anomaly (flag, n=1): open short accrued -$2.13 over 2 calendar nights vs modeled
  -$0.64** (3.3x; even a Wed-3x reading only explains -$1.29). Either the spec floated or
  there is a charge the model misses. WTI Donchian rides multi-day; reconcile when the
  position closes.

## 5. IS THE "2x STRESS" DEFENDING REAL ERROR OR DOUBLE-COUNTING?

Defending real error. The empirical distribution of model-vs-realized all-in ratios, from
just 5 days of live data plus the bar medians:
0.65x, 0.86x, ~1.0x (x5), 1.15x, 1.37x, ~1.5-1.8x (AUDJPY), 1.70x (BTC swap), 2.4x (WTI
current vs acceptance), 3.2x (EURUSD RT incl. SL spike). The 2x multiplier is the right
ORDER OF MAGNITUDE for how wrong a per-symbol cost estimate actually gets — three legs
exceeded 1.5x in the expensive direction within a week, and WTI's live spread now sits above
the 2x-stressed value the acceptance campaign used (0.12 vs 0.10). WTI is the concrete
existence proof: a module accepted only because it survived 2x is now PAYING ~2.4x.
- The one place 2x currently double-counts: gold. Base 0.19 is already 1.5x the live feed,
  so 2x-stress gold = ~3x today's cost. That is deliberate conservatism against the 7-yr
  median (0.18) and is defensible for a gauntlet that judges 2013-2026 history — but it
  should be stated, not accidental.
- History check: every prior correction went expensive (gold 0.09->0.19; honesty re-cost:
  swap + entry-bar exits + gap fills, maxDD -22 -> -38.5%; MEX carry swap markup). Live
  data MOSTLY continues the pattern (AUDJPY, BTC swap, WTI spread trend, SL-spike effect,
  WTI swap anomaly) — but it is **no longer one-directional**: gold-vs-current-feed, US500,
  NAS100 swap, and the phantom $7 FX commission are all pessimistic. The next recalibration
  is not guaranteed to go the expensive way; it should REBALANCE composition rather than
  ratchet everything up.

## 6. DID ANY PAST COST KILL LOOK WRONG IN HINDSIGHT?

Checked every rejection the inventory attributes to cost:
- **Gold short (killed at real-spread PF 0.96, judged >= 0.19)**: the only kill where the
  2026 feed (0.12) is materially cheaper than the assumption. But the edge was thin (+99R
  Python over 26yr), the tester used real recorded spreads of its era, and 2024-25 medians
  (0.18/0.13) still bracket it. Not overturned; the single "watch" item if the 0.12 regime
  persists for months.
- Tight-stop/lower-TF gold, NR7-at-0.19, MR fades, chop-regime MR, Sugar (spread 2.3% of
  price), metals RV (hedge-beta multiplied leg cost): all killed at costs the BlackBull data
  CONFIRMS or shows too cheap. None overturned.
- TOM/carry-cost kills: swap model verified within 1.5% of spec on FX — kills stand.

## 7. RECALIBRATION PROPOSALS (concrete, ranked)

1. **Re-cost the FX legs for BlackBull plain symbols**: set commission to $0 and spread to
   the measured bar medians (EURUSD 0.00010, USDJPY 0.012, GBPJPY 0.020, AUDJPY 0.024,
   USDCHF ~0.00012). Net effect is roughly neutral for EURUSD/USDJPY/GBPJPY/USDCHF (the
   phantom commission was offsetting the understated spread — right answer, wrong
   composition) and ~1.5x more expensive for AUDJPY. Composition matters for stop-size
   dependence: commission scales per lot, spread scales per stop-distance.
2. **Add "WTI" to pbf `SPREAD_PRICE`** (currently silently 0.0 via `.get(symbol, 0.0)`) at
   0.12 current / 0.056 historical median, or per-bar like breakout_runner. Any pbf-based
   WTI analysis today is zero-spread.
3. **Update BTC swap** to spec (-4.28e-04 long / -1.83e-04 short per night); recheck the BTC
   sleeve's multi-day holds net of it.
4. **Reconcile the WTI swap anomaly** when the open position closes (actual -$1.07/night vs
   modeled -$0.32).
5. **Model SL exits of shorts at ask** (or charge stop-outs an extra half-p90-spread).
   Cheap to implement in pbf's exit check; direction is expensive; the book is SL-exit
   dominated.
6. Keep gold at 0.19 for history-spanning gauntlets, but ADD a note that 2x-stress gold =
   ~3x the 2026 live feed, so a marginal 2x-stress gold failure deserves a look at current
   spread before burial (none pending — nothing was killed by 2x-stress alone).
7. Keep the 2x stress rule unchanged. Evidence says it matches, not exceeds, realized
   estimation error.

## 8. GATE SCORECARD (this fleet's lane)

| gate | verdict | one-line evidence |
|---|---|---|
| G-C net-of-real-cost | **right overall, composition stale** | 5/10 symbols accurate, 3 optimistic (AUDJPY 1.5-1.8x, BTC swap 1.7x, WTI 0-spread/2.4x drift), 2 pessimistic (gold 1.5x vs current feed only, US500 1.4x) |
| G-E 2x stress | **correctly calibrated — keep** | realized/model errors hit 1.5-3.2x within 5 days; WTI live spread already exceeds its 2x level; only gold double-counts (knowingly) |
| CM2 0.5x-spread slippage | **not double-counting; unvalidated insurance** | demo slippage = 0.000 on 17/17 fills (4 improvements); real-account slippage unmeasured |
| swap model | **verified 8/10 within 1.5%** | BTC 1.7x optimistic, NAS100 1.2x pessimistic, WTI accrual anomaly (n=1) |

Bottom line for the owner: the cost gate is not why edges die. Where it errs, it errs
CHEAP (FX/BTC/WTI legs) as often as expensive (gold today, US500), and the one candidate
whose kill could be revisited on current spreads (the gold short) was a thin edge the
7-year spread history still buries.
