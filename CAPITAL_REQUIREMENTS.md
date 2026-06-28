# Capital requirements — how much to run the live book

**TL;DR:** You do **not** need $20K. The hard floor is **~$6,260** (drop one module) or
**~$11,000** (full 21-module book). $20K was only the "every single trade sizes perfectly"
number, and it isn't required.

*Derived 2026-06-28 from **verified live IC Markets specs** (not assumptions) — see
[reports/broker_specs/BROKER_SPECS.md](reports/broker_specs/BROKER_SPECS.md). All numbers
reproducible via `python reports/broker_specs/compute_floors.py`.*

---

## The answer, in tiers

| Capital | What you get | % of trades that size cleanly |
|---:|---|---:|
| **~$6,260** | **Bare floor.** Full book *minus* `USTEC_NR7_Short` (a 0.05 %-risk drought-bleeder; dropping it costs ≈1.6 % of returns and *helps* drought survival). Gold over-risks its widest-stop tail. | **79.5 %** |
| **~$11,000** | **Full book, all 21 modules.** Every module's median trade sizes correctly. This is the real practical minimum. | **90.9 %** |
| **~$15,000** | Comfortable headroom. | 94.3 % |
| **~$20,000** | "Perfectionist" tier — even wide-stop gold + the index NR7 shorts size cleanly. **Optional, not required.** | 96.7 % |

> "Sizes cleanly" = the ideal position is ≥ the broker minimum lot, so risk isn't forced
> above target by lot-rounding. Below the floor, the smallest-risk / coarsest-lot trades
> (USTEC_NR7 at 0.05 %, wide-stop gold) round *up* and over-risk.

## What sets the floor — the binding modules

The book floor = the **most demanding module's** capital floor (median stop):

| Rank | Module | Symbol | Risk % | Min lot | Median floor |
|---|---|---|---:|---:|---:|
| 1 | `USTEC_NR7_Short` | USTEC.a | 0.050 | 0.10 | **$10,837** ← full-book floor |
| 2 | `XAUUSD_EMA20_Reclaim` | XAUUSD.a | 0.100 | 0.01 | **$6,260** ← floor if #1 dropped |
| 3 | `XAUUSD_InsideBreakout` | XAUUSD.a | 0.520 | 0.01 | $3,988 |
| 4 | `USTEC_D1EMA50_Reclaim` | USTEC.a | 0.100 | 0.10 | $3,766 |
| … | (core FX/BTC/ORB modules) | | | | $75 – $1,900 |

The cheap core of the book (FX majors, ORB longs, BTC) runs on **< $2,000**. It's the two
tiny-risk index shorts and the low-risk gold reclaim that pull the floor up.

## Why $11K, not $20K — the math

- **$/pricept/lot** = `tick_value / tick_size`; **floor** = `min_lot × stop × $/pricept/lot ÷ (risk%/100)`.
- `USTEC_NR7_Short`: `0.10 × 54.2pts × $1 ÷ 0.0005 = $10,837` → rounds to the **~$11K** full-book floor.
- `XAUUSD_EMA20_Reclaim`: `0.01 × $6.26 × $100 ÷ 0.0010 = $6,260` → the **floor if you drop USTEC_NR7**.
- The $20K "p90" figure only matters if you insist the *worst* module's *widest* trades also
  size perfectly — at $11K that already covers **91 % of all trades**.

## Leverage / margin — not the binding constraint

With **1:500** (easily obtained on IC), peak-concurrent margin needs only **~$3.3K** — far below
the lot-granularity floor, so margin never binds. (At a retail 1:30 cap, margin would force ~$55K;
that's why 1:500 matters.) **Conclusion: the lot-granularity floor above is the real minimum.**

## Recommendation

- **Have ~$11K?** Run the full book. 91 % clean sizing, margin a non-issue at 1:500.
- **Tighter than that?** Start at **~$6.3K** dropping `USTEC_NR7_Short` (you lose ≈1.6 % return and
  *gain* drought resilience). Add it back once you're past ~$11K.
- **$20K is the ceiling of usefulness, not the entry price.** Don't let it gate you.

> ⚠️ These are *lot-sizing* floors — the capital at which the strategy can be *expressed* faithfully.
> They are **not** risk-of-ruin floors. The book's verified deep-history drawdown is **−56 % (drought)**
> to **−72 % (thin-FX 2002-05 era)**; size your starting capital so a drawdown of that depth is
> survivable for you, not just so the lots round.
