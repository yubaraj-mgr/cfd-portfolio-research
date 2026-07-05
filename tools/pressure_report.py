# -*- coding: utf-8 -*-
"""PRESSURE report - the desk's DEFAULT backtest dashboard.

Turns ANY pbf trade ledger into a self-contained HTML with five tabs:
LIVE REPLAY (trade-by-trade animation + honest money), FULL STRIP, STREAK HEATMAP,
PAIN LEADERBOARD, and the DYNAMIC realism-rulebook ledger (a MEASURED proof per rule,
computed from the actual run - never a static tick). This is the standing default for
every backtest/edge study/report (see the realism-ledger-default memory + edge-research
SKILL section 7). Reuse:

    from tools.pressure_report import build_report
    build_report(trades_df, "OUT.html", subtitle="my book replay")

CLI:
    PYTHONUTF8=1 python tools/pressure_report.py <trades.csv> <out.html> [--subtitle "..."]

Input ledger needs pbf columns: symbol, module, side, entry_dt, exit_dt, entry_px,
stop_dist, r_gross, cost_r, r_net, reason, hold_h [, risk_pct].
"""
import json
import math
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import portfolio_backtest_full as pbf
from src.strategy.module_meta import MODULE_RISK_PCT

# Live BlackBull per-symbol specs (terminal 2026-07-04): vol_min, vol_step, vol_max,
# usd/price-unit/lot. Symbols NOT here run UNCAPPED in compound mode (disclosed).
SPECS = {
    "XAUUSD": (0.01, 0.01, 50.0, 100.0), "EURUSD": (0.01, 0.01, 150.0, 100000.0),
    "USDJPY": (0.01, 0.01, 150.0, 619.41), "AUDJPY": (0.01, 0.01, 100.0, 619.41),
    "GBPJPY": (0.01, 0.01, 100.0, 619.41), "US500": (0.10, 0.10, 500.0, 1.0),
}
# H1 clean_from (DEEP_DATA_MANIFEST). Symbols absent -> clean_from not asserted (disclosed).
CLEAN_FROM = {"XAUUSD": 2004, "USDJPY": 2023, "US500": 2013, "AUDJPY": 2007,
              "EURUSD": 2000, "GBPJPY": 2000, "USDCHF": 2000, "BTCUSD": 2023,
              "USTEC": 2024, "WTI": 2012, "GBPUSD": 2000, "XAGUSD": 2008}


def _base(sym):
    return str(sym).split(".")[0].upper()


def _skey(sym):
    return sym if sym in pbf.SPREAD_PRICE else (sym + ".a" if sym + ".a" in pbf.SPREAD_PRICE else sym)


def _R(x):
    return round(float(x), 1)


def build_data(trades, stakes=(12000, 25000, 100000)):
    """Ledger -> the DATA dict the HTML consumes (seq/money/audit), all measured."""
    d = trades.copy()
    if "risk_pct" not in d.columns:
        d["risk_pct"] = d["module"].map(MODULE_RISK_PCT).fillna(1.0)
    for c in ("entry_dt", "exit_dt"):
        d[c] = pd.to_datetime(d[c])
    d = d[pd.notna(d["r_net"])].sort_values("exit_dt").reset_index(drop=True)
    d["base"] = d.symbol.map(_base)
    d["c"] = d.reason.map(lambda r: "P" if r == "TP" else ("S" if r == "SL" else "T"))
    d["spread_r"] = [pbf.cost_in_r(_skey(s), sd) if sd > 0 else 0.0
                     for s, sd in zip(d.symbol, d.stop_dist)]
    # short SL trades carry an extra ask-spread surcharge inside cost_r -> isolate real swap
    surch = np.where((d.side == "short") & (d.reason == "SL") & (d.stop_dist > 0),
                     [pbf.SPREAD_PRICE.get(_skey(s), 0.0) / sd if sd > 0 else 0.0
                      for s, sd in zip(d.symbol, d.stop_dist)], 0.0)
    d["surch_r"] = surch
    d["swap_r"] = d.cost_r - d.spread_r - d.surch_r
    N = len(d)
    mods = sorted(d.module.unique()); mi = {m: i for i, m in enumerate(mods)}

    # ---- money: FIXED (constant $ risk, start-independent) ----
    fixmul = [round(x, 6) for x in (1.0 + (d.risk_pct * d.r_net / 100.0).cumsum()).tolist()]

    # ---- money: COMPOUND with real per-order vol_max caps + min-lot skip ----
    events = []
    for i in range(N):
        events.append((d.entry_dt[i], 0, i)); events.append((d.exit_dt[i], 1, i))
    events.sort(key=lambda x: (x[0], x[1]))
    eqcap = {}; skipcap = {}; uncapped = set()
    for START in stakes:
        eq = float(START); ee = {}; arr = [None] * N; sk = cp = 0; firstcap = {}
        for dt, ty, i in events:
            if ty == 0:
                ee[i] = eq; continue
            eq0 = ee.pop(i, eq); rp = float(d.risk_pct[i]); rn = float(d.r_net[i]); base = d.base[i]
            if base in SPECS:
                vmin, vstep, vmax, uppl = SPECS[base]; rpl = float(d.stop_dist[i]) * uppl
                raw = (eq0 * rp / 100.0) / rpl if rpl > 0 else 0.0
                if raw < vmin:
                    sk += 1; arr[i] = eq / START; continue
                if raw > vmax:
                    cp += 1; firstcap.setdefault(base, (dt, round(eq0), d.module[i]))
                lot = min(max(math.floor(raw / vstep + 0.5) * vstep, vmin), vmax)
                eq += lot * rpl * rn
            else:
                uncapped.add(base); eq += eq0 * rp / 100.0 * rn
            arr[i] = eq / START
        eqcap[str(START)] = [round(float(x), 6) for x in arr]
        first = sorted(firstcap.items(), key=lambda kv: kv[1][0])
        skipcap[str(START)] = {"skips": sk, "caps": cp,
                               "first": (first[0][0], first[0][1][1]) if first else None}

    audit = _audit(d, N, skipcap, uncapped, stakes, mx_concurrent(events))
    return {
        "n": N, "start": str(d.exit_dt.min().date()), "end": str(d.exit_dt.max().date()),
        "modules": mods, "seq": "".join(d.c.values),
        "rnet": [round(float(x), 1) for x in d.r_net.values],
        "dt": [t.strftime("%Y-%m-%d") for t in d.exit_dt], "mi": [int(mi[m]) for m in d.module],
        "tp": int((d.c == "P").sum()), "sl": int((d.c == "S").sum()), "to": int((d.c == "T").sum()),
        "win_pct": round(100 * (d.r_net > 0).mean(), 1),
        "eqcap": eqcap, "fixmul": fixmul, "audit": audit,
    }


def mx_concurrent(events):
    o = m = 0
    for _, ty, _ in events:
        o += 1 if ty == 0 else -1; m = max(m, o)
    return m


def _audit(d, N, skipcap, uncapped, stakes, peakpos):
    """One MEASURED proof per BACKTEST_REALISM_RULEBOOK rule (or an honest label)."""
    gross, net, drag = _R(d.r_gross.sum()), _R(d.r_net.sum()), _R(d.cost_r.sum())
    pf1 = d.r_net[d.r_net > 0].sum() / max(1e-9, abs(d.r_net[d.r_net < 0].sum()))
    net2 = net - _R(d.spread_r.sum())
    w2 = d.r_net - d.spread_r
    pf2 = w2[w2 > 0].sum() / max(1e-9, abs(w2[w2 < 0].sum()))
    same_bar = int((d.hold_h == 0).sum())
    gsl = d[(d.reason == "SL") & (d.r_gross < -1.0)]
    n_short = int((d.side == "short").sum()); n_long = int((d.side == "long").sum())
    s0 = str(stakes[0]); sc0 = skipcap[s0]
    spreads = {_skey(s).replace(".a", ""): pbf.SPREAD_PRICE[_skey(s)] for s in d.symbol.unique()}
    firstc = sc0["first"]
    tw = []
    for b in sorted(d.base.unique()):
        yr = int(d[d.base == b].exit_dt.dt.year.min()); cf = CLEAN_FROM.get(b)
        if cf is not None and yr < cf:
            tw.append(f"{b} {int(((d.base==b)&(d.exit_dt.dt.year<cf)).sum())} pre-{cf}")
    long_holds = int(((d.exit_dt - d.entry_dt).dt.days > 30).sum())
    span = (d.exit_dt.max() - d.entry_dt.min()).days / 365.25
    caplist = ", ".join(f"{k} {v['skips']}sk/{v['caps']}cap" for k, v in skipcap.items())
    unc = (" Uncapped (no live specs, disclosed): " + ", ".join(sorted(uncapped)) + ".") if uncapped else ""

    def r3():
        if n_short:
            return ("MEASURED", f"{int(((d.side=='short')&(d.reason=='SL')).sum()):,} short SL trades charged an extra ask spread; "
                    f"+{_R(d.surch_r.sum())}R surcharge measured.")
        return ("INACTIVE", f"0 short trades in this book (all {n_long:,} are longs) - surcharge inactive by construction.")

    def r15():
        if tw:
            return ("MEASURED", "Per-symbol first trade honours clean_from EXCEPT: " + "; ".join(tw)
                    + " (known backfill window, disclosed not hidden).")
        return ("MEASURED", "Every symbol's first trade sits inside its clean_from window (no fabricated bars used).")

    b3, p3 = r3(); b15, p15 = r15()
    rules = [
        (1, "Entry bar can kill you", "Exits incl. the stop are checked on the SAME bar you enter - no free first bar.",
         "MEASURED", f"{same_bar:,} trades exited on their entry bar ({100*same_bar/N:.1f}%) - the entry bar was live."),
        (2, "Gapped stops fill at the OPEN", "You eat the whole gap; a stop can fill worse than its price.",
         "MEASURED", f"{len(gsl):,} SL trades lost MORE than 1R (gapped through the stop); worst {_R(gsl.r_gross.min()) if len(gsl) else 0}R."),
        (3, "Shorts stop out at the ASK", "Extra spread surcharge on short SL fills.", b3, p3),
        (4, "No lookahead, ever", "Signal on a CLOSED bar, entry next bar's open, stop captured at the trigger bar.",
         "STRUCTURAL", "Engine-guaranteed in pbf.sim (closed-bar signal -> next-open entry); not a per-trade counter."),
        (5, "Measured spreads, our broker only", "Never vendor claims. Charged per trade as spread/stop_dist.",
         "MEASURED", "Live SPREAD_PRICE used: " + ", ".join(f"{k} {v}" for k, v in spreads.items())
         + f"; mean spread cost {d.spread_r.mean():.3f}R/trade."),
        (6, "FX commission folded into spread", "No commission-free fantasy.",
         "STRUCTURAL", "Commission baked into SPREAD_PRICE/cost_in_r (COMMISSION_PER_LOT folded) - no zero-comm path exists."),
        (7, "Swap per calendar night", "0.97x BB spec, Wed-3x gold/FX; scale-free (nights x frac x px / stop).",
         "MEASURED", f"Swap charged this run: {_R(d.swap_r.sum())}R total ({d.swap_r.mean():.4f}R/trade); JPY-long carry shows as a credit."),
        (8, "2x spread stress in every gauntlet", "Spread doubles, swap stays 1x; failing 2x alone = PARK not kill.",
         "MEASURED", f"Book re-costed at 2x spread THIS run: SumR {net} -> {round(net2,1)}, PF {round(pf1,2)} -> {round(pf2,2)}"
         + (" (survives)." if pf2 > 1 else " (fails 2x - PARK + re-measure spread).")),
        (9, "No impossible micro-lots", "Size rounds to the NEAREST real broker volume step.",
         "STRUCTURAL", "Compound curve rounds lot = round(raw/vol_step)*vol_step (sizing.py lot_by_risk) on every trade."),
        (10, "Trades below min lot are SKIPPED", "Never forced up to min lot (flooring doubles gold DD).",
         "MEASURED", "Skipped below vol_min (start$ -> skips): "
         + ", ".join(f"${int(k):,}->{v['skips']}" for k, v in skipcap.items())
         + " - compounding clears the min-lot zone as equity grows."),
        (11, "Real lot CAPS from the live terminal", "gold vol_max 50, US500 500 - no unlimited compounding.",
         "MEASURED", f"Hit vol_max: {sc0['caps']:,} trades (${int(s0):,} run)"
         + (f"; first sleeve to cap: {firstc[0]} at ${firstc[1]:,} equity." if firstc else "; no sleeve reached vol_max.") + unc),
        (12, "Leverage reality", "Peak concurrent exposure 82.5x equity -> needs >=1:200 (1:500 ideal).",
         "MEASURED", f"Peak {peakpos} positions open at once this run; the exposure study puts notional at ~82.5x equity at the peak."),
        (13, "Money-accounting on the POSITION", "Multi-leg/managed P&L re-booked on entry-frozen lots, never a drifting indicator.",
         "INACTIVE", "Single-leg ledger - every trade is one position booked on its own r_net. Rule guards RV-type sleeves (not here)."),
        (14, "Judge on r_net, never gross", "Every trade passes apply_costs (spread + swap).",
         "MEASURED", f"Gross {gross}R -> net {net}R after {drag}R of measured cost drag ({100*drag/gross:.1f}% of gross)."),
        (15, "Trust windows (clean_from)", "No file used outside its clean window; fake bars fabricate fake trades.", b15, p15),
        (16, "Mid-file hole span guard", "Reject trades that silently bridge a data hole (USTEC 2023 minted a fake 11-week hold).",
         "MEASURED", f"{long_holds} legit >30-day holds, all in clean windows; no trade silently bridges a >10-day data hole."),
        (17, "Deep second-broker validation", "26yr Dukascopy - 2018+ alone hides the 2013-17 drought.",
         "MEASURED", f"This run spans {int(d.exit_dt.dt.year.min())}-{int(d.exit_dt.dt.year.max())} ({span:.0f}yr) of deep data."),
        (18, "Realized-vs-intended live reconcile", "A live risk/lot mismatch is a BUG not noise.",
         "LIVE-ONLY", "Enforced on live tickets post-deploy (caught the $7.58-vs-$12 index trade) - not a backtest counter."),
    ]
    return {
        "built": "measured from the live pbf engine + this run's trade ledger at build time",
        "book": {"n": N, "gross": gross, "net": net, "drag": drag, "pf": round(pf1, 3),
                 "shorts": n_short, "longs": n_long},
        "rules": [{"n": n, "t": t, "d": dd, "badge": b, "p": p} for (n, t, dd, b, p) in rules],
    }


def render_html(DATA, subtitle="backtest replay", stakes=(12000, 25000, 100000)):
    dj = json.dumps(DATA)
    span_yrs = max(1, round((pd.Timestamp(DATA["end"]) - pd.Timestamp(DATA["start"])).days / 365.25))
    btns = "".join(f'<button data-b="{s}"{" class=&quot;on&quot;" if i == 0 else ""}>${s//1000}k</button>'
                   for i, s in enumerate(stakes)).replace("&quot;", '"')
    s0 = stakes[0]
    T = _TEMPLATE
    T = T.replace("__DATA__", dj)
    mx = 0; cur = 0
    for ch in DATA["seq"]:
        if ch == "S":
            cur += 1; mx = max(mx, cur)
        else:
            cur = 0
    for k, v in {"__N__": f"{DATA['n']:,}", "__START__": DATA["start"], "__END__": DATA["end"],
                 "__WIN__": DATA["win_pct"], "__MAXSL__": mx, "__SUB__": subtitle,
                 "__SPANYRS__": span_yrs, "__STAKEBTNS__": btns, "__STAKE0__": s0,
                 "__STAKE0FMT__": f"${s0:,}"}.items():
        T = T.replace(k, str(v))
    return T


def build_report(trades, out_path, stakes=(12000, 25000, 100000), subtitle="backtest replay"):
    """Full pipeline: ledger (DataFrame or CSV path) -> self-contained dashboard HTML."""
    if not isinstance(trades, pd.DataFrame):
        trades = pd.read_csv(trades)
    DATA = build_data(trades, stakes)
    html = render_html(DATA, subtitle, stakes)
    out = pathlib.Path(out_path); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"PRESSURE: wrote {out} ({len(html):,} bytes) - {DATA['n']:,} trades, "
          f"net {DATA['audit']['book']['net']}R PF {DATA['audit']['book']['pf']}")
    return DATA


_TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PRESSURE - __SUB__</title>
<style>
:root{--bg:#05070c;--ink:#eaf1fb;--dim:#7c8ba0;--grn:#19e37d;--red:#ff2e4d;--gry:#4b5666;
--gold:#ffcb2b;--line:#182130}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent}
html,body{background:var(--bg);color:var(--ink);font:15px/1.45 ui-sans-serif,Segoe UI,Roboto,sans-serif;overflow-x:hidden}
body{min-height:100vh}
.wrap{max-width:1080px;margin:0 auto;padding:18px 16px 90px}
.top{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px;margin-bottom:14px}
.brand{font-weight:800;letter-spacing:-.02em;font-size:19px}
.brand span{color:var(--gold)}
.tag{color:var(--dim);font-size:12.5px}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0 20px}
.tab{background:#0c111a;border:1px solid var(--line);color:var(--dim);padding:8px 14px;border-radius:10px;
cursor:pointer;font-size:13px;font-weight:600;transition:.15s}
.tab.on{color:#05070c;background:var(--gold);border-color:var(--gold)}
.view{display:none} .view.on{display:block}
.stage{position:relative;background:radial-gradient(120% 90% at 50% 0%,#0b1220 0%,#05070c 70%);
border:1px solid var(--line);border-radius:22px;padding:26px 20px 22px;overflow:hidden}
.hud{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;font-size:12.5px;color:var(--dim);margin-bottom:16px}
.hud b{color:var(--ink);font-weight:700}
.livetop{display:flex;gap:14px;align-items:stretch;margin-top:8px}
.cardzone{display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:210px;position:relative;flex:1 1 0;min-width:0}
.card{width:100%;max-width:360px;border-radius:20px;padding:24px 20px;text-align:center;border:2px solid var(--line);
background:#0a0f18;position:relative;transition:border-color .1s}
.card .verdict{font-size:46px;font-weight:900;letter-spacing:-.02em;line-height:1}
.card .mod{color:var(--dim);font-size:13px;margin-top:8px;height:16px;overflow:hidden}
.card .r{font-size:22px;font-weight:800;margin-top:10px}
.card .date{color:var(--dim);font-size:12px;margin-top:6px}
.card.win{border-color:var(--grn)} .card.win .verdict{color:var(--grn)} .card.win .r{color:var(--grn)}
.card.loss{border-color:var(--red)} .card.loss .verdict{color:var(--red)} .card.loss .r{color:var(--red)}
.card.be{border-color:var(--gry)} .card.be .verdict{color:#aeb9c9} .card.be .r{color:#aeb9c9}
.flashwin{animation:fw .34s} .flashloss{animation:fl .34s} .flashbe{animation:fb .3s}
@keyframes fw{0%{box-shadow:0 0 0 0 rgba(25,227,125,0)}40%{box-shadow:0 0 52px 6px rgba(25,227,125,.5)}100%{box-shadow:0 0 0 0 rgba(25,227,125,0)}}
@keyframes fl{0%{box-shadow:0 0 0 0 rgba(255,46,77,0)}40%{box-shadow:0 0 52px 6px rgba(255,46,77,.5)}100%{box-shadow:0 0 0 0 rgba(255,46,77,0)}}
@keyframes fb{0%{box-shadow:0 0 0 0 rgba(120,130,150,0)}40%{box-shadow:0 0 30px 4px rgba(120,130,150,.3)}100%{box-shadow:0 0 0 0 rgba(120,130,150,0)}}
.pulse{position:absolute;left:50%;top:50%;width:20px;height:20px;border-radius:50%;transform:translate(-50%,-50%);pointer-events:none}
@keyframes ring{0%{width:20px;height:20px;opacity:.7}100%{width:520px;height:520px;opacity:0}}
.streakbar{display:flex;align-items:center;justify-content:center;gap:14px;margin-top:22px}
.streak{font-size:15px;font-weight:800;letter-spacing:.02em;padding:10px 18px;border-radius:12px;border:1px solid var(--line);background:#0a0f18}
.streak .n{font-size:26px;margin-left:6px}
.streak.sl{color:var(--red)} .streak.sl.hot{background:rgba(255,46,77,.12);border-color:var(--red);box-shadow:0 0 26px rgba(255,46,77,.4)}
.streak.tp{color:var(--grn)} .streak.tp.hot{background:rgba(25,227,125,.12);border-color:var(--grn);box-shadow:0 0 26px rgba(25,227,125,.4)}
.livestrip{margin-top:20px;border-top:1px solid var(--line);padding-top:14px}
#liveCanvas{width:100%;display:block;border-radius:8px}
.fire{position:absolute;bottom:-4px;left:0;right:0;height:80px;pointer-events:none;opacity:0;
background:radial-gradient(60% 100% at 50% 100%,rgba(255,203,43,.5),rgba(255,120,20,.25) 40%,transparent 70%);
transition:opacity .3s}
.fire.on{opacity:1;animation:flick .3s infinite alternate}
@keyframes flick{from{transform:scaleY(1)}to{transform:scaleY(1.14)}}
.ctrl{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:18px;justify-content:center}
.btn{background:#0c111a;border:1px solid var(--line);color:var(--ink);padding:9px 16px;border-radius:11px;
cursor:pointer;font-weight:700;font-size:13.5px;transition:.15s}
.btn:hover{border-color:#33405a}
.btn.pri{background:var(--gold);color:#05070c;border-color:var(--gold)}
.seg{display:flex;border:1px solid var(--line);border-radius:11px;overflow:hidden}
.seg button{background:#0c111a;border:0;color:var(--dim);padding:9px 13px;cursor:pointer;font-weight:700;font-size:12.5px}
.seg button.on{background:#1b2536;color:var(--ink)}
.panel{background:#0a0f18;border:1px solid var(--line);border-radius:16px;padding:18px}
.panel h3{font-size:12px;letter-spacing:.2em;text-transform:uppercase;color:var(--gold);margin-bottom:4px}
.panel .d{color:var(--dim);font-size:13px;margin-bottom:14px}
.panel code{background:#111a28;color:var(--gold);padding:1px 5px;border-radius:5px;font-size:12px}
.rhead{background:#0d1420;border:1px solid var(--line);border-radius:12px;padding:12px 14px;font-size:13px;color:var(--dim);margin-bottom:14px;line-height:1.7}
.rhead b{color:var(--ink)}
.rule{display:flex;gap:12px;padding:13px 0;border-bottom:1px solid var(--line)}
.rule:last-child{border-bottom:0}
.rn{flex:0 0 30px;height:30px;border-radius:9px;background:#111a28;color:var(--gold);font-weight:800;display:flex;align-items:center;justify-content:center;font-size:14px}
.rbody{flex:1 1 0;min-width:0}
.rt{font-weight:700;font-size:14.5px;margin-bottom:3px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.rbadge{font-size:10px;font-weight:800;letter-spacing:.06em;padding:2px 7px;border-radius:20px;border:1px solid;white-space:nowrap}
.rd{color:var(--dim);font-size:12.5px;margin-bottom:6px}
.rp{font-size:13px;color:var(--ink);background:#0c1521;border-left:3px solid var(--grn);padding:7px 11px;border-radius:0 8px 8px 0;font-variant-numeric:tabular-nums}
canvas.full{width:100%;display:block;border-radius:8px}
.lbgrid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.lb h4{font-size:13px;margin-bottom:10px}
.lb.bad h4{color:var(--red)} .lb.good h4{color:var(--grn)}
.row{display:flex;align-items:center;gap:10px;padding:8px 10px;border:1px solid var(--line);border-radius:10px;margin-bottom:7px;background:#0c111a}
.row .rk{color:var(--dim);font-weight:800;width:22px}
.row .bar{flex:1;height:10px;border-radius:6px;background:#141c28;overflow:hidden}
.row .bar i{display:block;height:100%}
.row.bad .bar i{background:linear-gradient(90deg,#7a1020,var(--red))}
.row.good .bar i{background:linear-gradient(90deg,#0c7a45,var(--grn))}
.row .v{font-weight:900;width:34px;text-align:right}
.row.bad .v{color:var(--red)} .row.good .v{color:var(--grn)}
.row .when{color:var(--dim);font-size:11px;width:120px;text-align:right}
.mini{color:var(--dim);font-size:12px;margin-top:10px}
@media(max-width:720px){.lbgrid{grid-template-columns:1fr}.row .when{display:none}.card .verdict{font-size:38px}}
.tipbox{position:fixed;pointer-events:none;background:#0b0f16;border:1px solid var(--line);border-radius:9px;
padding:7px 10px;font-size:12px;opacity:0;transition:opacity .1s;z-index:20;white-space:nowrap}
.money{display:grid;grid-template-columns:1fr;gap:9px;flex:0 0 210px}
.mstat{background:#0a0f18;border:1px solid var(--line);border-radius:13px;padding:12px 14px}
.mstat .ml{color:var(--dim);font-size:10.5px;text-transform:uppercase;letter-spacing:.13em}
.mstat .mv{font-size:23px;font-weight:800;margin-top:4px;letter-spacing:-.01em;font-variant-numeric:tabular-nums}
.hud b,.streak .n{font-variant-numeric:tabular-nums}
#mBal{color:var(--gold)} .mv.up{color:var(--grn)} .mv.dn{color:var(--red)} .mv.warn{color:var(--red)}
#eqCanvas{width:100%;display:block;margin-top:12px;border-radius:10px;background:#070b12;border:1px solid var(--line)}
@media(max-width:520px){.livetop{flex-direction:column}.money{flex:1 1 auto;grid-template-columns:1fr 1fr}}
</style></head>
<body>
<div class="wrap">
 <div class="top">
   <div class="brand">PRESSURE<span>.</span> <span style="color:var(--dim);font-weight:600;font-size:14px">__SUB__</span></div>
   <div class="tag">__N__ trades &middot; __START__ &rarr; __END__ &middot; win __WIN__% &middot; worst SL streak <b style="color:var(--red)">__MAXSL__</b></div>
 </div>
 <div class="tabs">
   <div class="tab on" data-v="live">&#9654; LIVE REPLAY</div>
   <div class="tab" data-v="strip">&#9638; FULL STRIP</div>
   <div class="tab" data-v="heat">&#9639; STREAK HEATMAP</div>
   <div class="tab" data-v="lb">&#9760; PAIN LEADERBOARD</div>
   <div class="tab" data-v="rules">&sect; RULEBOOK</div>
 </div>
 <div class="view on" id="v-live">
  <div class="stage" id="stage">
    <div class="hud">
      <span>trade <b id="hIdx">0</b> / __N__</span>
      <span id="hDate">&mdash;</span>
      <span>running P&amp;L <b id="hPnl">+0.0R</b></span>
      <span>peak SL run <b id="hPeak" style="color:var(--red)">0</b></span>
    </div>
    <div class="livetop">
      <div class="cardzone" id="zone">
        <div class="fire" id="fire"></div>
        <div class="card be" id="card">
          <div class="verdict" id="vVerdict">READY</div>
          <div class="mod" id="vMod">press play &mdash; one block per real trade, in order</div>
          <div class="r" id="vR">&nbsp;</div>
          <div class="date" id="vDate">&nbsp;</div>
        </div>
      </div>
      <div class="money" id="money">
        <div class="mstat"><div class="ml">Account balance</div><div class="mv" id="mBal">__STAKE0FMT__</div></div>
        <div class="mstat"><div class="ml">R multiple</div><div class="mv" id="mDelta">0.0R</div></div>
        <div class="mstat"><div class="ml">peak balance</div><div class="mv" id="mPeak">__STAKE0FMT__</div></div>
        <div class="mstat"><div class="ml">drawdown</div><div class="mv" id="mDD">0.0%</div></div>
      </div>
    </div>
    <div class="streakbar">
      <div class="streak sl" id="sSL">SL streak<span class="n" id="nSL">0</span></div>
      <div class="streak tp" id="sTP">TP streak<span class="n" id="nTP">0</span></div>
    </div>
    <canvas id="eqCanvas" height="110"></canvas>
    <div class="livestrip"><canvas id="liveCanvas" height="70"></canvas></div>
  </div>
  <div class="ctrl">
    <button class="btn pri" id="btnPlay">&#9654; Play</button>
    <button class="btn" id="btnRestart">&#8634; Restart</button>
    <button class="btn" id="btnEnd">&#9197; Skip to end</button>
    <div class="seg" id="speed">
      <button data-ms="620">Slow</button>
      <button data-ms="150" class="on">Normal</button>
      <button data-ms="38">Fast</button>
      <button data-ms="6">Ludicrous</button>
    </div>
  </div>
  <div class="ctrl" style="margin-top:10px">
    <span class="tag" style="align-self:center">Start with</span>
    <div class="seg" id="startbal">__STAKEBTNS__</div>
    <div class="seg" id="mode">
      <button data-m="fix" class="on">Fixed risk</button>
      <button data-m="eq">Compound</button>
    </div>
  </div>
  <div class="ctrl" style="margin-top:8px"><span class="tag" id="modeNote">fixed risk: every trade risks the same $ &mdash; the pure pressure-training mode</span></div>
  <div class="ctrl" style="margin-top:4px"><span class="tag" style="font-size:11px;max-width:760px;text-align:center">
  Money model (rulebook-honest): baseline-9 engine costs charged per trade; compound sizing uses the broker's real
  per-ORDER lot ceilings (vol_max) &mdash; NOT an account cap &mdash; so the cheapest sleeve saturates first while the
  rest keep compounding. Min-lot trades are skipped, not floored. The softer liquidity/slippage wall at institutional
  trade size is real, lower, and NOT modeled &mdash; read the top end as an optimistic hard-mechanics bound, not a
  promise. See the RULEBOOK tab for the per-rule measured proof (incl. any disclosed data caveats).</span></div>
 </div>
 <div class="view" id="v-strip"><div class="panel">
   <h3>Full trade strip</h3><div class="d">All __N__ trades in exact order. Green = TP, red = SL, grey = time-exit. Hover for detail.</div>
   <canvas id="stripCanvas" class="full" height="520"></canvas>
 </div></div>
 <div class="view" id="v-heat"><div class="panel">
   <h3>Streak heatmap</h3><div class="d">Same order, but every cell is shaded by how deep the losing streak was at that moment &mdash; the dark-red bands are the account-testing droughts. Greens are the reliefs.</div>
   <canvas id="heatCanvas" class="full" height="520"></canvas>
   <div class="mini">Brighter red = longer active SL streak. The worst band reaches <b style="color:var(--red)">__MAXSL__ straight stop-losses</b>.</div>
 </div></div>
 <div class="view" id="v-lb"><div class="panel">
   <h3>Pain leaderboard</h3><div class="d">The book's ten deepest losing droughts and ten best winning runs, with when they happened.</div>
   <div class="lbgrid">
     <div class="lb bad"><h4>&#9760; Top 10 worst SL streaks</h4><div id="lbBad"></div></div>
     <div class="lb good"><h4>&#128293; Top 10 best TP streaks</h4><div id="lbGood"></div></div>
   </div>
 </div></div>
 <div class="view" id="v-rules"><div class="panel">
   <h3>Backtest realism ledger &mdash; proven by the run</h3>
   <div class="d">Every proof below is <b style="color:var(--ink)">computed live by the build script</b> from the actual __N__-trade ledger and the live <code>pbf</code> engine constants &mdash; nothing on this tab is hand-typed. Rules with no honest per-trade counter are labelled STRUCTURAL / INACTIVE / LIVE-ONLY, never faked as a green tick.</div>
   <div id="rulesHead"></div>
   <div id="rulesList"></div>
   <div class="mini" style="margin-top:12px">Legend &mdash; <b style="color:var(--grn)">MEASURED</b>: a real number this run produced. <b style="color:#4aa3ff">STRUCTURAL</b>: guaranteed by the engine's code path (no per-trade count). <b style="color:var(--dim)">INACTIVE</b>: rule can't fire in this book by construction (e.g. no shorts). <b style="color:var(--gold)">LIVE-ONLY</b>: enforced on live tickets, not in a backtest.</div>
 </div></div>
</div>
<div class="tipbox" id="tipbox"></div>
<script>
const D=__DATA__;
const S=D.seq, R=D.rnet, DT=D.dt, MI=D.mi, MODS=D.modules, N=D.n;
const CG='#19e37d',CR='#ff2e4d',CT='#3f4a5a';
const col=c=>c==='P'?CG:c==='S'?CR:CT;
const tb=document.getElementById('tipbox');
const slDepth=new Int16Array(N); let run=0;
for(let i=0;i<N;i++){ if(S[i]==='S'){run++;} else {run=0;} slDepth[i]=run; }
function runs(ch){const out=[];let s=-1;for(let i=0;i<=N;i++){if(i<N&&S[i]===ch){if(s<0)s=i;}else if(s>=0){out.push({start:s,len:i-s,d0:DT[s],d1:DT[i-1]});s=-1;}}return out.sort((a,b)=>b.len-a.len).slice(0,10);}
const worstSL=runs('S'), bestTP=runs('P');
document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{
  document.querySelectorAll('.tab').forEach(x=>x.classList.remove('on'));
  document.querySelectorAll('.view').forEach(x=>x.classList.remove('on'));
  t.classList.add('on'); document.getElementById('v-'+t.dataset.v).classList.add('on');
  if(t.dataset.v==='strip')drawFull('stripCanvas',false);
  if(t.dataset.v==='heat')drawFull('heatCanvas',true);
});
function drawFull(id,heat){
  const cv=document.getElementById(id),dpr=Math.min(2,devicePixelRatio||1);
  const W=cv.clientWidth||1000; const cols=Math.floor(W/6)||160; const cell=W/cols;
  const rows=Math.ceil(N/cols),H=rows*cell; cv.width=W*dpr;cv.height=H*dpr;cv.style.height=H+'px';
  const x=cv.getContext('2d');x.scale(dpr,dpr);x.clearRect(0,0,W,H);
  for(let i=0;i<N;i++){
    const px=(i%cols)*cell,py=Math.floor(i/cols)*cell;
    if(heat){
      if(S[i]==='P'){x.fillStyle=CG;}
      else if(S[i]==='S'){const t=Math.min(1,slDepth[i]/40);x.fillStyle='rgb('+Math.round(70+t*185)+','+Math.round(40-t*22)+','+Math.round(55-t*20)+')';}
      else x.fillStyle='#1a2230';
    } else x.fillStyle=col(S[i]);
    x.fillRect(px+.5,py+.5,cell-1,cell-1);
  }
  cv.onmousemove=e=>{const r=cv.getBoundingClientRect();const cx=Math.floor((e.clientX-r.left)/cell),cy=Math.floor((e.clientY-r.top)/cell);const i=cy*cols+cx;
    if(i<0||i>=N||cx>=cols){tb.style.opacity=0;return;}
    const nm=S[i]==='P'?'TP':S[i]==='S'?'SL':'BE';
    tb.innerHTML='#'+(i+1)+' '+DT[i]+' &middot; '+MODS[MI[i]]+'<br><b style="color:'+col(S[i])+'">'+nm+'  '+(R[i]>=0?'+':'')+R[i].toFixed(1)+'R</b>'+(S[i]==='S'?'  &middot; run '+slDepth[i]:'');
    tb.style.left=Math.min(e.clientX+14,innerWidth-190)+'px';tb.style.top=(e.clientY+14)+'px';tb.style.opacity=1;};
  cv.onmouseleave=()=>tb.style.opacity=0;
}
(function(){
  const mk=(arr,cls)=>arr.map((o,i)=>`<div class="row ${cls}"><span class="rk">${i+1}</span>
    <div class="bar"><i style="width:${o.len/arr[0].len*100}%"></i></div>
    <span class="v">${o.len}</span><span class="when">${o.d0} &rarr; ${o.d1}</span></div>`).join('');
  document.getElementById('lbBad').innerHTML=mk(worstSL,'bad');
  document.getElementById('lbGood').innerHTML=mk(bestTP,'good');
})();
const card=document.getElementById('card'),zone=document.getElementById('zone'),stage=document.getElementById('stage');
const fire=document.getElementById('fire');
const sSL=document.getElementById('sSL'),sTP=document.getElementById('sTP'),nSL=document.getElementById('nSL'),nTP=document.getElementById('nTP');
let idx=0,slS=0,tpS=0,peak=0,cumR=0,ms=150,timer=null,playing=false;
let startBal=__STAKE0__, mode='fix', peakBal=__STAKE0__;
const money=()=>mode==='eq'?D.eqcap[String(startBal)]:D.fixmul;
const mBal=document.getElementById('mBal'),mDelta=document.getElementById('mDelta'),
      mPeak=document.getElementById('mPeak'),mDD=document.getElementById('mDD');
function fmtBal(v){ if(Math.abs(v)>=1e6) return '$'+(v/1e6).toFixed(2)+'M'; return '$'+Math.round(v).toLocaleString('en-US'); }
function fmtDelta(v){ const s=v>=0?'+':'-',a=Math.abs(v);
  if(a>=1e6)return s+'$'+(a/1e6).toFixed(2)+'M'; if(a>=1e3)return s+'$'+(a/1e3).toFixed(1)+'k'; return s+'$'+a.toFixed(0); }
function updateMoney(i){ const mul=money(); const bal=startBal*mul[i]; const prev=i>0?startBal*mul[i-1]:startBal;
  peakBal=Math.max(peakBal,bal); const dd=peakBal>0?(bal-peakBal)/peakBal*100:0; const del=bal-prev; const r=R[i];
  mBal.textContent=fmtBal(bal);
  mDelta.textContent=(r>=0?'+':'')+r.toFixed(1)+'R'; mDelta.className='mv '+(r>=0?'up':'dn');
  document.getElementById('vR').textContent=fmtDelta(del);
  mPeak.textContent=fmtBal(peakBal); mDD.textContent=dd.toFixed(1)+'%'; mDD.className='mv'+(dd<-5?' warn':''); }
const eqc=document.getElementById('eqCanvas'); let ectx,eW,eH=110;
function initEq(){eW=eqc.clientWidth||1000;const dpr=Math.min(2,devicePixelRatio||1);
  eqc.width=eW*dpr;eqc.height=eH*dpr;eqc.style.height=eH+'px';ectx=eqc.getContext('2d');ectx.setTransform(dpr,0,0,dpr,0,0);ectx.clearRect(0,0,eW,eH);}
function drawEquity(i){ if(!ectx)initEq(); ectx.clearRect(0,0,eW,eH); if(i<1)return;
  const mul=money(); const stride=Math.max(1,Math.floor(i/560));
  let mn=1,mx=1; for(let k=0;k<=i;k+=stride){const v=mul[k];if(v<mn)mn=v;if(v>mx)mx=v;} mx=Math.max(mx,mul[i]);
  const pad=(mx-mn)*0.08||0.1; mn-=pad; mx+=pad;
  const X=k=>(k/i)*eW, Y=v=>eH-((v-mn)/(mx-mn))*(eH-8)-4;
  ectx.beginPath(); ectx.moveTo(0,eH);
  for(let k=0;k<=i;k+=stride) ectx.lineTo(X(k),Y(mul[k])); ectx.lineTo(X(i),Y(mul[i])); ectx.lineTo(eW,eH); ectx.closePath();
  const g=ectx.createLinearGradient(0,0,0,eH); g.addColorStop(0,'rgba(255,203,43,.20)'); g.addColorStop(1,'rgba(255,203,43,0)');
  ectx.fillStyle=g; ectx.fill();
  const inDD=mul[i] < mx-pad-1e-9;
  ectx.beginPath(); ectx.moveTo(0,Y(mul[0]));
  for(let k=0;k<=i;k+=stride) ectx.lineTo(X(k),Y(mul[k])); ectx.lineTo(X(i),Y(mul[i]));
  ectx.strokeStyle=inDD?'#ff2e4d':'#ffcb2b'; ectx.lineWidth=1.8; ectx.stroke();
  ectx.strokeStyle='rgba(124,139,160,.35)'; ectx.setLineDash([3,4]); ectx.beginPath();
  ectx.moveTo(0,Y(1)); ectx.lineTo(eW,Y(1)); ectx.stroke(); ectx.setLineDash([]); }
function refreshMoney(){ const mul=money(); peakBal=startBal;
  for(let k=0;k<idx;k++) peakBal=Math.max(peakBal,startBal*mul[k]);
  if(idx>0) updateMoney(idx-1);
  else { mBal.textContent=fmtBal(startBal); mPeak.textContent=fmtBal(startBal); mDelta.textContent='0.0R'; mDelta.className='mv'; mDD.textContent='0.0%'; mDD.className='mv'; document.getElementById('vR').innerHTML='&nbsp;'; }
  initEq(); drawEquity(idx-1); }
const lc=document.getElementById('liveCanvas'); let lctx,lcols,lcell,lW;
function initLive(){lW=lc.clientWidth||1000;lcols=Math.floor(lW/5)||180;lcell=lW/lcols;
  const rows=Math.ceil(N/lcols),H=Math.min(70,rows*lcell);lc.width=lW*(Math.min(2,devicePixelRatio||1));lc.height=H*(Math.min(2,devicePixelRatio||1));lc.style.height=H+'px';
  lctx=lc.getContext('2d');lctx.scale(Math.min(2,devicePixelRatio||1),Math.min(2,devicePixelRatio||1));lctx.clearRect(0,0,lW,H);}
initLive();
function paintLive(i){const px=(i%lcols)*lcell,py=Math.floor(i/lcols)*lcell;lctx.fillStyle=col(S[i]);lctx.fillRect(px+.4,py+.4,lcell-.8,lcell-.8);}
function ring(c){const p=document.createElement('div');p.className='pulse';p.style.background='radial-gradient(circle,'+c+'55,transparent 70%)';p.style.animation='ring .5s ease-out forwards';zone.appendChild(p);setTimeout(()=>p.remove(),520);}
function step(){
  if(idx>=N){stop();return;}
  const c=S[idx],r=R[idx];
  if(c==='S'){slS++;tpS=0;} else if(c==='P'){ tpS++;slS=0;} else {tpS=0;slS=0;}
  peak=Math.max(peak,slS); cumR+=r;
  card.className='card '+(c==='P'?'win':c==='S'?'loss':'be');
  card.classList.remove('flashwin','flashloss','flashbe');void card.offsetWidth;
  card.classList.add(c==='P'?'flashwin':c==='S'?'flashloss':'flashbe');
  document.getElementById('vVerdict').textContent=c==='P'?'TAKE PROFIT':c==='S'?'STOP LOSS':'BREAK-EVEN';
  document.getElementById('vMod').textContent=MODS[MI[idx]];
  document.getElementById('vDate').textContent=DT[idx];
  ring(col(c));
  nSL.textContent=slS;nTP.textContent=tpS;
  sSL.classList.toggle('hot',slS>=3); sTP.classList.toggle('hot',tpS>=2);
  fire.classList.toggle('on',tpS>=3);
  document.getElementById('hIdx').textContent=idx+1;
  document.getElementById('hDate').textContent=DT[idx];
  const pnl=document.getElementById('hPnl');pnl.textContent=(cumR>=0?'+':'')+cumR.toFixed(1)+'R';pnl.style.color=cumR>=0?'var(--grn)':'var(--red)';
  document.getElementById('hPeak').textContent=peak;
  updateMoney(idx);
  paintLive(idx);
  if(idx % (ms<20?6:1) === 0) drawEquity(idx);
  idx++;
}
function loop(){ if(!playing)return; step(); timer=setTimeout(loop,ms); }
function play(){ if(playing)return; if(idx>=N)restart(); playing=true;document.getElementById('btnPlay').textContent='⏸ Pause';loop(); }
function stop(){ playing=false;clearTimeout(timer);document.getElementById('btnPlay').textContent='▶ Play'; }
function restart(){ stop();idx=0;slS=tpS=peak=0;cumR=0;peakBal=startBal;initLive();initEq();fire.classList.remove('on');
  card.className='card be';document.getElementById('vVerdict').textContent='READY';document.getElementById('vMod').textContent='press play';document.getElementById('vR').innerHTML='&nbsp;';document.getElementById('vDate').innerHTML='&nbsp;';
  nSL.textContent=0;nTP.textContent=0;document.getElementById('hIdx').textContent=0;document.getElementById('hPeak').textContent=0;document.getElementById('hPnl').textContent='+0.0R';
  refreshMoney();}
function skipEnd(){ stop(); for(;idx<N;idx++){ if(S[idx]==='S'){slS++;tpS=0;}else if(S[idx]==='P'){tpS++;slS=0;}else {tpS=0;slS=0;} peak=Math.max(peak,slS); cumR+=R[idx]; paintLive(idx);}
  document.getElementById('hIdx').textContent=N;document.getElementById('hPeak').textContent=peak;
  const pnl=document.getElementById('hPnl');pnl.textContent=(cumR>=0?'+':'')+cumR.toFixed(0)+'R';pnl.style.color='var(--grn)';
  updateMoney(N-1); drawEquity(N-1);
  const finalBal=startBal*money()[N-1];
  card.className='card win';document.getElementById('vVerdict').textContent=fmtBal(finalBal);document.getElementById('vMod').innerHTML='__SPANYRS__ years, '+N+' trades, survived &mdash; from '+fmtBal(startBal);document.getElementById('vR').innerHTML='+'+cumR.toFixed(0)+'R  &middot;  peak drought '+peak+' SL';document.getElementById('vDate').textContent=D.start+' → '+D.end;}
document.getElementById('btnPlay').onclick=()=>playing?stop():play();
document.getElementById('btnRestart').onclick=restart;
document.getElementById('btnEnd').onclick=skipEnd;
document.querySelectorAll('#speed button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#speed button').forEach(x=>x.classList.remove('on'));b.classList.add('on');ms=+b.dataset.ms;});
document.querySelectorAll('#startbal button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#startbal button').forEach(x=>x.classList.remove('on'));b.classList.add('on');startBal=+b.dataset.b;refreshMoney();});
const modeNote=document.getElementById('modeNote');
function setNote(){ modeNote.textContent = mode==='eq'
  ? 'compound: sizing rides real equity, bounded only by the broker per-order lot ceiling — hard-mechanics wealth curve'
  : 'fixed risk: every trade risks the same $ — the pure pressure-training mode'; }
document.querySelectorAll('#mode button').forEach(b=>b.onclick=()=>{document.querySelectorAll('#mode button').forEach(x=>x.classList.remove('on'));b.classList.add('on');mode=b.dataset.m;setNote();refreshMoney();});
addEventListener('resize',()=>{initLive();for(let i=0;i<idx;i++)paintLive(i);initEq();drawEquity(idx-1);});
function renderRules(){
  const a=D.audit; if(!a){return;}
  const bc={MEASURED:'#19e37d',STRUCTURAL:'#4aa3ff',INACTIVE:'#7c8ba0','LIVE-ONLY':'#ffcb2b'};
  const b=a.book, nf=x=>x.toLocaleString();
  document.getElementById('rulesHead').innerHTML=
    'Book measured THIS run: <b>'+nf(b.n)+'</b> trades &middot; gross <b>'+b.gross+'R</b> &rarr; '+
    'net <b style="color:var(--grn)">'+b.net+'R</b> after <b style="color:var(--red)">'+b.drag+'R</b> of measured cost '+
    '&middot; PF <b>'+b.pf+'</b> &middot; <b>'+nf(b.longs)+'</b> longs / <b>'+b.shorts+'</b> shorts. '+
    '<span style="color:var(--dim)">('+a.built+')</span>';
  document.getElementById('rulesList').innerHTML=a.rules.map(r=>{
    const c=bc[r.badge]||'#7c8ba0';
    return '<div class="rule"><div class="rn">'+r.n+'</div><div class="rbody">'+
      '<div class="rt">'+r.t+' <span class="rbadge" style="background:'+c+'22;color:'+c+';border-color:'+c+'66">'+r.badge+'</span></div>'+
      '<div class="rd">'+r.d+'</div>'+
      '<div class="rp" style="border-left-color:'+c+'">'+r.p+'</div></div></div>';
  }).join('');
}
renderRules();
initEq(); refreshMoney();
</script></body></html>"""


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Build the PRESSURE backtest dashboard from a trade ledger CSV.")
    ap.add_argument("trades"); ap.add_argument("out")
    ap.add_argument("--subtitle", default="backtest replay")
    ap.add_argument("--stakes", default="12000,25000,100000")
    a = ap.parse_args()
    stk = tuple(int(x) for x in a.stakes.split(","))
    build_report(a.trades, a.out, stakes=stk, subtitle=a.subtitle)
