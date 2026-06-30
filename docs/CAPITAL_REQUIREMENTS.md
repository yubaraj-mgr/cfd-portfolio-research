# Capital requirements — how much to run the live book

**TL;DR:** You do **not** need $20K. The hard floor is **~$6,260** (drop one module) or
**~$11,000** (full 21-module book). $20K was only the "every single trade sizes perfectly"
number, and it isn't required.

*Derived 2026-06-28 from **verified live IC Markets specs** (not assumptions) — see
[reports/broker_specs/BROKER_SPECS.md](../reports/broker_specs/BROKER_SPECS.md). All numbers
reproducible via `python reports/broker_specs/compute_floors.py` (run from repo root).*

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

## Leverage — the *other* binding constraint (and why 1:30 breaks the book)

The lot-granularity floor above assumes **high leverage** (1:500). At **low leverage,
margin — not lot size — becomes the binding constraint**, and capital *cannot* fix it.

**The key identity (spec- & currency-independent, so it holds on any broker):**
> per-trade `notional / equity = (risk% / 100) × entry_px / stop_dist`
>
> The contract size and tick value **cancel** — so `notional/equity` is
> **capital-independent**. Adding capital scales the positions too; the ratio
> (and the margin requirement as a % of equity) does **not** change.

Measured from the full 14,190-trade live book (`compute_margin.py`):

> **Peak-concurrent exposure = 82.5× equity** (worst moment 2020-02-17, pre-COVID;
> 27 positions open, 14 of them stacked gold-reclaim longs).

Margin required to hold that peak, at each leverage:

| Leverage | Margin at peak (% of equity) | Verdict |
|---|---:|---|
| **1:500** | **16.5%** | ✅ comfortable — margin never binds |
| 1:200 | 41.2% | ✅ fits (tighter) |
| 1:100 | 82.5% | ✅ fits, no buffer |
| 1:50 | 165% | ❌ impossible |
| **1:30** | **275%** | ❌ **impossible at ANY capital** |
| 1:20 | 412% | ❌ impossible |

At **1:30** the peak needs **2.75× the equity it's sized for** — so the full book
**cannot run at 1:30 at any account size**. Even the single largest momentum trade
(a tight-stop `US500_ORB_Long`) momentarily needs **34.7× notional = 116% of equity
in margin at 1:30** → that one order alone gets rejected, at any balance. In practice
1:30 makes the broker **silently reject new orders** once free margin hits zero (~36%
of the book's peak) and **force-liquidate** in a clustering event — gutting the edge
exactly when momentum clusters pay.

### "How much capital for 1:30?" — the fund-big / size-small answer
The only way to use 1:30 is to **deposit far more than the book is sized for**. To run
the **full book** (sized at its $11K lot-floor) at 1:30 you must deposit
`2.75 × $11K`:

| Leverage | Margin multiple | Bare deposit (full book) | With −56% drought-DD buffer |
|---|---:|---:|---:|
| **1:30** | 2.75× sized-equity | **~$30K** | **~$55K** |
| 1:20 | 4.12× sized-equity | ~$45K | ~$82K |

(The old "~$55K for 1:30" estimate = 2.75 × the $20K perfectionist tier — consistent.)
**$12K @ 1:30 fails twice over:** it only supports ~$4.4K of effective sizing —
*below* the $11K lot-floor *and* margin-truncated.

### Recommendation
**Don't run this book at 1:30.** The $30–55K is a pure *tax* for low leverage — 3–5×
the cash and ~3–5× diluted return-on-deposit, for zero strategy benefit. This is a
tight-stop momentum book; it needs **leverage ≥ ~1:200 (1:500 ideal)**, which MEX
Atlantic (offshore) offers. **At 1:500, $12K runs the entire book** (16.5% peak margin)
and the **$11K lot-granularity floor is the real minimum.** Regenerate any of these
numbers with `python reports/broker_specs/compute_margin.py`.

## Recommendation

- **Have ~$11K?** Run the full book. 91 % clean sizing, margin a non-issue at 1:500.
- **Tighter than that?** Start at **~$6.3K** dropping `USTEC_NR7_Short` (you lose ≈1.6 % return and
  *gain* drought resilience). Add it back once you're past ~$11K.
- **$20K is the ceiling of usefulness, not the entry price.** Don't let it gate you.

> ⚠️ These are *lot-sizing* floors — the capital at which the strategy can be *expressed* faithfully.
> They are **not** risk-of-ruin floors. The book's verified deep-history drawdown is **−56 % (drought)**
> to **−72 % (thin-FX 2002-05 era)**; size your starting capital so a drawdown of that depth is
> survivable for you, not just so the lots round.
