# CFD Portfolio Research & Live Engine

A Python-first systematic CFD trading project. **Python is the brain** (all strategy,
signal, portfolio, risk, sizing and analytics logic); **MetaTrader 5 is only the hands**
(place / close / modify orders, report account & position status). See
[docs/PROJECT_JOURNEY_REPORT.html](docs/PROJECT_JOURNEY_REPORT.html) for the full story,
and [ARCHITECTURE.md](ARCHITECTURE.md) for the design.

## Repository layout

| Path | What's in it |
|---|---|
| `portfolio_backtest_full.py` | **The backtest monolith** (`pbf`) — source of truth for every strategy's signal logic. Imported across the repo. |
| `run_portfolio_live.py` | **The** live engine entry point (demo-gated). Run by `START_ENGINE.bat`, `start_live.bat`, `tools/watchdog.py`. |
| `config.py`, `fred.py`, `notify.py`, `dq.py`, `setup_telegram.py` | Shared config + integrations (FRED, Telegram, DuckDB). |
| `generate_report.py`, `portfolio_report_auto.py` | Report builders. |
| `portfolio_trades.csv`, `portfolio_equity.csv` | The canonical backtest trade list & equity curve (read by report/floor tools — **do not move**). |
| `src/` | The live engine: `execution/` (the MT5 "hands" + portfolio engine), `strategy/` (module metadata, sleeves, live adapter), `data/`, `risk/`. |
| `tests/` | Pytest suite + the parity / drift / regression guards run by the git hooks. |
| `reports/` | Generated reports & reconciliations (broker specs, deep history, MT5 headless, dashboards). |
| `research/` | Research campaigns (drought hunt, diversifiers, relative-value, carry, etc.). |
| `docs/` | Project write-ups: reviews, plans, findings, runbooks, edge reports, the journey report. |
| `archive/` | Dead/superseded artifacts (old per-asset report variants, orphan scan CSVs, MT5 deal logs). Kept for reference, not used by code. Includes the **deprecated** single-strategy live path `run_live.py` + `engine.py` (retired 2026-07-14: defaulted to a CUT module, no single-instance mutex, and stamped orders with a magic that collided with AUDJPY_Long's — **do not run**). |
| `data/`, `outputs/`, `logs/` | Market data, scratch outputs, run logs. |
| `VPS_Migration_Package/` | The **deprecated** MQL5 EA package (kept for reference; the live path is the Python engine). |
| `liquidity_sweep_research/`, `failed_continuation_research/`, `diversifier_scan/`, `work/` | Self-contained, mostly-closed research sub-projects. |

Root also holds the one-off research/analysis scripts (`scan_*.py`, `gold_*.py`,
`*_study.py`, …). These stay at root because they `import portfolio_backtest_full`
and read the canonical CSVs by relative path; run them from the repo root.

## Living docs (kept at root)

- [CLAUDE.md](CLAUDE.md) — project guidance / context-safety rule.
- [PROJECT_STATE.md](PROJECT_STATE.md) — current state: what we're testing, latest results, next step.
- [ARCHITECTURE.md](ARCHITECTURE.md) — system design (Python brain → MT5 hands).
- [ROADMAP.md](ROADMAP.md) — roadmap & backlog.

## Quick start

```bash
pip install -r requirements.txt -r requirements-live.txt   # live needs the MetaTrader5 pkg
python run_portfolio_live.py --mode dry-run --once          # connect + evaluate, send nothing
```

The live engine is **demo-only** by hard gate (`ALLOW_REAL_TRADING = False` + a demo-account
check). Deployment guide: [docs/VPS_PYTHON_DEPLOYMENT.md](docs/VPS_PYTHON_DEPLOYMENT.md).
Capital / leverage requirements: [docs/CAPITAL_REQUIREMENTS.md](docs/CAPITAL_REQUIREMENTS.md).
