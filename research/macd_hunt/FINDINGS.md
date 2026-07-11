# MACD family test = MOMENTUM COSTUME, family CLOSED (2026-07-11)

**Ask:** user brought CM_MacD_Ult_MTF (ChrisMoody colored MACD) — "can we test this?"
**Pre-registered** (spec + kill lines written BEFORE the run, macd_hunt.py docstring):
canonical MACD(12,26,9) only, long-only, xsig (cross signal line) + xzero (cross zero),
RR {3,7}, 1.25x ATR stop, ~1mo hold, deep Dukascopy H1 (clean windows), honest costs,
3-block holdout; any survivor must ALSO show day-overlap <60% vs the live book AND
monthly-R corr <+0.15 to count as new alpha.

**Prediction on record:** positive avgR in trends but a momentum costume — dies on the
redundancy gate like squeeze (+0.245 corr) and sess_momentum (79% overlap).

## Result: 9/28 clear the holdout -> ALL 9 fail the redundancy gate. 0 new alpha.
| survivor | avgR | PF | day-overlap | monthly corr | verdict |
|---|---|---|---|---|---|
| XAUUSD xsig rr7  | +0.106 | 1.11 | **80%** | +0.484 | costume |
| XAUUSD xzero rr7 | +0.155 | 1.17 | **83%** | +0.413 | costume |
| USDCHF xzero rr7 | +0.026 | 1.03 | **75%** | -0.101 | costume (overlap) |
| USDJPY xsig rr3  | +0.029 | 1.04 | **71%** | -0.075 | costume (overlap) |
| USDJPY xsig rr7  | +0.123 | 1.14 | **71%** | -0.105 | costume (overlap) |
| USDJPY xzero rr7 | +0.144 | 1.16 | **73%** | -0.017 | costume (overlap) |
| AUDJPY xsig rr7  | +0.040 | 1.04 | **78%** | +0.208 | costume |
| US500 xzero rr3  | +0.045 | 1.06 | **87%** | +0.165 | costume |
| US500 xzero rr7  | +0.233 | 1.25 | **87%** | +0.256 | costume |

Reading: exactly the predicted shape. MACD longs earn positive avgR at RR7 (momentum
works on our assets — known) but **71-87% of their trade-days are days the book already
trades**, and the biggest earners (gold, US500) carry +0.41..+0.48 monthly correlation
to the book. The USDJPY configs' low corr is a small-module artifact; the 71-73% overlap
shows they fire on the same days USDJPY_Long already owns. EURUSD all negative (MR
instrument, momentum-long loses — same as every prior hunt). 19/28 fail the holdout
outright, RR3 broadly dead (cost + chop), RR7-only survival = the book's own fat-tail
geometry re-discovered.

## Verdict (pre-registered rule): MACD family CLOSED.
MACD(12,26,9) long = the book's momentum edge re-expressed through a slower smoother.
No deploy, no re-runs, no smoothing sweeps (that would be data mining post-null).
Joins [[tradingview-hunt]] (squeeze), [[portfolio-edge-concentration]] (costume test),
[[ny-session-us500-null]] (sess_momentum). Kill script: research/macd_hunt/macd_hunt.py.
