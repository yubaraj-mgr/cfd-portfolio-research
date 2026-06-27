# LOCAL ENVIRONMENT — YUBI Systematic Trading Portfolio

---

## 1. LOCAL PATHS AND ENVIRONMENT CONFIGURATION

### Project root

| Path | Purpose | Exists | Actively used |
|---|---|---|---|
| `C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new` | Project root — all Python scripts, outputs, reports | YES | YES |

> **All relative paths in this document are relative to the project root above.**

---

### Python script locations

| Path | Purpose | Exists | Status |
|---|---|---|---|
| `portfolio_backtest_full.py` | Main portfolio simulator — source of truth | YES | STABLE |
| `portfolio_weekly_monthly.py` | Weekly/monthly performance tables | YES | STABLE |
| `generate_report.py` | PDF audit report generator (reportlab) | YES | STABLE |
| `scan_ustec_all.py` | USTEC strategy family scanner | YES | RESEARCH |
| `scan_us500_all.py` | US500 strategy family scanner | YES | RESEARCH |
| `scan_xauusd_all.py` | XAUUSD strategy family scanner | YES | RESEARCH |
| `scan_usdcad_all.py` | USDCAD strategy family scanner | YES | RESEARCH |
| `scan_gbpjpy_short_rr.py` | GBPJPY short RR sweep | YES | RESEARCH |
| `scan_rr7.py` | Generic RR7 scanner | YES | RESEARCH |
| `scan_mean_reversion.py` | Mean reversion family scanner | YES | RESEARCH |
| `scan_scalping.py` | Scalping family scanner | YES | RESEARCH |
| `test_ustec_combined.py` | USTEC combined module backtest | YES | RESEARCH |
| `test_us500_combined.py` | US500 combined module backtest | YES | RESEARCH |
| `test_xauusd_combined.py` | XAUUSD combined module backtest | YES | RESEARCH |
| `test_usdcad_short.py` | USDCAD short strategy test | YES | RESEARCH |
| `run_gbpjpy_short.py` | GBPJPY short standalone test | YES | RESEARCH |
| `work/strategy_lab_h1d1.py` | Early multi-family strategy lab | YES | SUPERSEDED |
| `work/short_only_hunt.py` | Short-only strategy hunt | YES | SUPERSEDED |
| `work/short_hunt_4_scan.py` | Short hunt v4 (slow) | YES | SUPERSEDED |
| `work/short_hunt_4_scan_fast.py` | Short hunt v4 fast | YES | SUPERSEDED |
| `work/long_hunt_aud_gbp_scan.py` | AUD/GBP long strategy hunt | YES | SUPERSEDED |
| `work/verify_jpy_portfolio_counts.py` | JPY portfolio trade count verification | YES | RESEARCH |
| `work/btc_short_hunt.py` | BTC short family hunt | YES | SUPERSEDED |
| `work/btc_short_hunt_fast.py` | BTC short hunt fast | YES | SUPERSEDED |
| `work/verify_btc_long_short_combined.py` | BTC L/S combined verification | YES | RESEARCH |
| `work/calc_margin_requirement.py` | Margin calculation tool | YES | UTILITY |
| `work/funded_challenge_check.py` | Funded challenge constraint check | YES | UTILITY |
| `work/rr_sweep_all_unique_portfolio.py` | RR parameter sweep full portfolio | YES | RESEARCH |
| `work/generate_walk_forward_validation_report.py` | Walk-forward validation PDF | YES | RESEARCH |

---

### Output files

| Path | Purpose | Exists | Should keep |
|---|---|---|---|
| `portfolio_trades.csv` | All trades from last backtest run | YES | YES — do not delete |
| `portfolio_equity.csv` | Equity curve from last backtest run | YES | YES — do not delete |
| `portfolio_report.txt` | Text audit report from last backtest | YES | YES |
| `portfolio_audit_report_2026_06_23.pdf` | Full PDF audit report | YES | YES — do not delete |

---

### Data folder — Main candle exports (2018)

| Path | Purpose | Exists | Used by |
|---|---|---|---|
| `C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018` | Primary historical candle data (H1, H4, Daily from 2018) | YES | `portfolio_backtest_full.py` and all scan scripts |

Symbols in this folder (as of 2026-06-24):
- `US500.a_H1.csv`, `US500.a_H4.csv`, `US500.a_Daily.csv`
- `USTEC.a_H1.csv`, `USTEC.a_H4.csv`, `USTEC.a_Daily.csv`
- `XAUUSD.a_H1.csv`, `XAUUSD.a_H4.csv`, `XAUUSD.a_Daily.csv`
- `EURUSD.a_H1.csv`, `EURUSD.a_H4.csv`, `EURUSD.a_Daily.csv`
- `USDJPY.a_H1.csv`, `USDJPY.a_H4.csv`, `USDJPY.a_Daily.csv`
- `USDCAD.a_H1.csv`, `USDCAD.a_H4.csv`, `USDCAD.a_Daily.csv`

**File naming convention:** `{SYMBOL}_{TIMEFRAME}.csv` where TIMEFRAME is `H1`, `H4`, or `Daily`.

**Hardcoded in Python as:** `CANDLE_2018` constant.

---

### Data folder — ShortHunt_6 (secondary assets)

| Path | Purpose | Exists | Used by |
|---|---|---|---|
| `C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\ShortHunt_6` | Extended data for secondary assets | YES | `portfolio_backtest_full.py` (fallback) |

Symbols in this folder:
- `AUDJPY.a_H1.csv`, `AUDJPY.a_H4.csv`, `AUDJPY.a_Daily.csv`
- `GBPJPY.a_H1.csv`, `GBPJPY.a_H4.csv`, `GBPJPY.a_Daily.csv`
- `XTIUSD.a_H1.csv`, `XTIUSD.a_Daily.csv` — **WARNING: Only March 2025 to August 2025 (5 months). Incomplete.**
- `XAGUSD.a_H1.csv`, `XAGUSD.a_Daily.csv` — date range unknown, verify before use
- `ETHUSD.a_H1.csv`, `ETHUSD.a_Daily.csv` — date range unknown, verify before use

**Hardcoded in Python as:** `SHORT_HUNT` constant.

---

### Data folder — BTC

| Path | Purpose | Exists | Used by |
|---|---|---|---|
| `C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new\work\candles\BTC` | BTC OHLCV data (different source) | YES | `portfolio_backtest_full.py` |

Files:
- `BTCUSD.a_H1.csv`
- `BTCUSD.a_H4.csv`
- `BTCUSD.a_Daily.csv`
- `BTCUSD.a_M15.csv`

**Hardcoded in Python as:** `BTC_DIR` constant.

---

### MT5 installation and data paths

| Path | Purpose | Exists | Notes |
|---|---|---|---|
| `C:\Program Files\MetaTrader 5` | MT5 terminal installation | LIKELY YES | Standard install path |
| `C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844` | MT5 data directory for ICMarkets terminal | YES | This is the active terminal |
| `...MQL5\Experts\` | Live EA source files | YES | Source of truth for MQL5 code |
| `...MQL5\Scripts\` | MT5 scripts (including VPS setup) | YES | `Setup_Strategy_Charts_For_VPS.mq5` |
| `...MQL5\Files\` | EA file I/O directory (FILE_COMMON=false) | YES | Not currently used by deployed EAs |
| `...MQL5\Profiles\Templates\` | Chart templates (.tpl) for VPS deployment | YES | 6 strategy templates saved here |
| `C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\Common\Files\` | Shared files accessible by all terminals (FILE_COMMON=true) | YES | `portfolio_risk_percent.txt` lives here |

**The terminal hash `F762D69EEEA9B4430D7F17C82167C844` identifies the ICMarkets terminal specifically.** If a second broker terminal is installed, it will have a different hash.

---

### MT5 broker/server details

| Item | Value |
|---|---|
| Broker | International Capital Markets Pty. Ltd. (IC Markets) |
| Account type | Demo |
| Server | ICMarketsAU-Demo |
| Account | UNKNOWN — Claude Code should not need this |
| Leverage | 1:30 |
| Platform | MetaTrader 5 |

**Do not hardcode account credentials or login details in any file.**

---

### VPS details

| Item | Value |
|---|---|
| VPS provider | MetaTrader VPS (built-in MT5 service) |
| VPS location | Boston 02 |
| Access method | MT5 → VPS button → Manage VPS |
| Migration command | MT5 → VPS → Migrate All |
| Last migration | 2026-06-23 23:23 |

---

### Common Files (shared across MT5 terminals)

| File | Path | Purpose | Should stay hardcoded? |
|---|---|---|---|
| `portfolio_risk_percent.txt` | `Common\Files\portfolio_risk_percent.txt` | Global EA risk override | YES — read by MQL5 EAs |
| `strategy_historical_spread_summary_fast.csv` | `Common\Files\` | Live spread data for cost model | NO — should be in data/ folder |
| Spread/cost CSVs | `Common\Files\strategy_*.csv` | Historical broker cost data | NO — should be in data/ folder |

---

### Strategy lab outputs

| Path | Purpose | Exists |
|---|---|---|
| `work/strategy_lab/` | All scan output CSVs | YES |
| `work/strategy_lab/ALL_MARKETS_ALL_FAMILIES_LEADERBOARD.csv` | Full cross-market leaderboard | YES |
| `work/strategy_lab/BEST_BY_SYMBOL.csv` | Best strategy per symbol | YES |
| `work/short_hunt_4/SHORT_HUNT_4_FAST_LEADERBOARD.csv` | Short hunt v4 leaderboard | YES |
| `work/long_hunt_aud_gbp/LONG_HUNT_AUD_GBP_LEADERBOARD.csv` | AUD/GBP long leaderboard | YES |

---

### Hardcoded paths that MUST become configurable

The following paths appear hardcoded in multiple Python files. They must be centralized into `config.py`:

```python
# Currently hardcoded in portfolio_backtest_full.py, scan_*.py, work/*.py:
CANDLE_2018 = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
                   r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\CandleExports_2018")

SHORT_HUNT  = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal"
                   r"\F762D69EEEA9B4430D7F17C82167C844\MQL5\Files\ShortHunt_6")

BTC_DIR     = Path(r"C:\Users\yubar\Documents\Codex\2026-06-20"
                   r"\files-mentioned-by-the-user-new\work\candles\BTC")

COMMON_FILES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\Common\Files")
```

**Recommended `config.py`:**
```python
from pathlib import Path

# MT5 terminal hash — change this if a different terminal is used
MT5_TERMINAL_HASH = "F762D69EEEA9B4430D7F17C82167C844"
MT5_BASE = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal") / MT5_TERMINAL_HASH

# Data folders
CANDLE_2018  = MT5_BASE / "MQL5" / "Files" / "CandleExports_2018"
SHORT_HUNT   = MT5_BASE / "MQL5" / "Files" / "ShortHunt_6"
COMMON_FILES = Path(r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\Common\Files")

# Project folders
PROJECT_ROOT = Path(__file__).parent
BTC_DIR      = PROJECT_ROOT / "work" / "candles" / "BTC"
REPORTS_DIR  = PROJECT_ROOT / "reports"
OUTPUTS_DIR  = PROJECT_ROOT  # currently same as project root

# MT5 EA paths
MT5_EXPERTS  = MT5_BASE / "MQL5" / "Experts"
MT5_SCRIPTS  = MT5_BASE / "MQL5" / "Scripts"
MT5_TEMPLATES = MT5_BASE / "MQL5" / "Profiles" / "Templates"
```

---

### Databento data path

| Path | Purpose | Exists |
|---|---|---|
| UNKNOWN | Planned Databento data cache | NO — not started |

When Databento integration is built, the cache path should go in `config.py`.

---

## 2. ENVIRONMENT SETUP

### Python version

**Active environment: Python 3.14.6** (verified via `python --version` on 2026-06-24).

> **VERSION MISMATCH NOTE (updated 2026-06-24):**
> This document previously stated **Python 3.12**, inferred from `.cpython-312`
> `__pycache__` files in `work/`. The interpreter actually on `PATH` is now
> **Python 3.14.6**, with **numpy 2.4.6** and **pandas 3.0.3**. The main
> backtest (`portfolio_backtest_full.py`) runs cleanly on 3.14.6 and produces
> identical trade/equity output.
>
> Multiple Python versions appear to be installed on this machine
> (`.cpython-312` and `.cpython-314` pycache folders both exist), but **3.14.6
> is what runs** when `python` is invoked. If you need 3.12 specifically, select
> it explicitly (e.g. via `py -3.12`).

Check: `python --version`

### Required packages

Based on imports found across all Python files:

```
numpy
pandas
pathlib          (stdlib)
datetime         (stdlib)
reportlab        (for PDF generation)
warnings         (stdlib)
itertools        (stdlib)
sys              (stdlib)
```

Optional (for future):
```
MetaTrader5      (MT5 Python package — for live trading)
pyarrow          (Parquet support)
pytest           (unit testing)
```

### requirements.txt status

**Created 2026-06-24** (Step 2 of ROADMAP.md). Lives in the project root.

A full-codebase import scan confirmed only three third-party packages are
imported anywhere in the project — `numpy`, `pandas`, `reportlab`. Everything
else used is in the Python standard library. The file pins exactly those three:

```
numpy>=1.26
pandas>=2.2
reportlab>=4.0
```

**Caveat:** `reportlab` is required by `generate_report.py` (and several `work/`
report scripts) but was **not installed** in the active environment as of
2026-06-24 — install it before generating the PDF audit report.

`pyarrow` (Parquet), `MetaTrader5` (live trading), and `pytest` (tests) are
intentionally **excluded for now** — they are future dependencies and will be
added when their respective roadmap steps begin, per ROADMAP.md Step 2 ("keep
only numpy, pandas, reportlab").

### Virtual environment setup

No virtual environment documented. Recommended setup:

```bash
# From project root
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

Or with conda:
```bash
conda create -n trading python=3.12
conda activate trading
pip install -r requirements.txt
```

### How to install dependencies

```bash
pip install numpy pandas reportlab
```

### How to run the project

**Full portfolio backtest:**
```bash
cd "C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new"
python portfolio_backtest_full.py
```
Output: prints full report to console, writes `portfolio_trades.csv`, `portfolio_equity.csv`, `portfolio_report.txt`

**Generate PDF report:**
```bash
python generate_report.py
```
Output: `portfolio_audit_report_2026_06_23.pdf` (project root + Desktop copy)

**Run a strategy scanner:**
```bash
python scan_ustec_all.py
```
Output: ranked CSV in `work/strategy_lab/`

**Run weekly/monthly analysis:**
```bash
python portfolio_weekly_monthly.py
```

### How to run tests

No test suite exists yet. When created:
```bash
pytest tests/
```

### How to run backtests

See "How to run the project" above. The main backtest is `python portfolio_backtest_full.py`.

### How to generate reports

```bash
python generate_report.py
```

### Required API keys

None currently. Databento will need an API key when integrated — store in `.env` file (never in code).

### Environment variables

None currently. When Databento is added:
```bash
DATABENTO_API_KEY=your_key_here
```

### Config files

None currently — this is a gap. The `config.py` file described above must be created.

---

## 3. WORKFLOW

### Tool roles

| Tool | Role |
|---|---|
| **Claude Code** | Lead coding engineer — write code, fix bugs, refactor, test |
| **ChatGPT** | Architecture review, risk review, validation critique — second opinion |
| **Perplexity** | Documentation, API research, library lookup |

### Language roles

| Language | Role |
|---|---|
| **Python** | Primary research, backtesting, all strategy logic, future live trading |
| **MQL5** | Broker execution layer only — translates Python signals to MT5 orders |
| **Python (reportlab)** | PDF report generation |

### Development loop

```
Research (scan_*.py)
    → Validate (portfolio_backtest_full.py, IS+OOS)
    → Approve decision
    → Translate to MQL5 EA
    → Test EA on demo VPS
    → Monitor
```

### Self-hosting plan

1. **Now:** MT5 on local PC (or via remote desktop). Python research on local PC.
2. **Soon:** Python live trading via MT5 Python package on local PC. MT5 terminal must be running.
3. **Later:** If uptime is a concern, a Windows VPS can host both Python and MT5.

### Where Claude Code should ask for approval

- Before changing any strategy signal logic (even a small one)
- Before restructuring `portfolio_backtest_full.py`
- Before deploying any change to VPS
- Before adding or removing a strategy module
- Before changing the IS/OOS split
- Before changing the cost model

### Where Claude Code can proceed without asking

- Creating `config.py` (moving paths out of scripts)
- Creating `requirements.txt`
- Creating the folder structure (src/, tests/, etc.)
- Adding unit tests
- Improving code documentation
- Adding print/logging improvements

---

## 4. MT5 DEPLOYMENT WORKFLOW (for reference)

When an EA change needs to go live on VPS:

1. Edit EA source in `MQL5\Experts\{EA_NAME}.mq5`
2. Open MetaEditor (`metaeditor64.exe`)
3. Open the file, press `F7` (Compile)
4. Confirm: 0 errors, 0 warnings
5. In MT5: close any charts that have the old EA attached
6. Run `Setup_Strategy_Charts_For_VPS.mq5` script (from any chart, with `RiskPercentForAll=0.25`)
7. Verify: 6 charts open with correct EAs
8. MT5 → VPS → Migrate All
9. Check VPS Journal for: "X charts, X experts" confirmation and EA init messages

**Current VPS state:** 6 charts, 6 experts, all deployed 2026-06-23 23:23. No action needed unless an EA is changed.
