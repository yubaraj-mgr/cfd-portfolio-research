"""Rebuild STRATEGY_ENCYCLOPEDIA.html + docs/STRATEGY_ENCYCLOPEDIA.md from the
saved strategy_data.json — NO agent re-extraction needed, ever.
The JSON was extracted 2026-07-04 by a 5-agent workflow and verified by a
3-agent pass (accuracy PASS after 2 completeness fixes). To UPDATE a strategy,
edit strategy_data.json and re-run this.

Run: PYTHONUTF8=1 python research/strategy_encyclopedia/build.py
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def short_status(st):
    u = st.upper()
    if "IN MINI" in u: return "IN MINI (FINAL)"
    if "VALID" in u: return "VALIDATED-NOT-DEPLOYED"
    if "PARK" in u: return "PARKED"
    if ("KILLED" in u or "CUT" in u) and "LIVE" in u: return "MIXED — see card"
    if "KILLED" in u: return "KILLED"
    if u.startswith("CUT") or " CUT" in u: return "CUT"
    if "NULL" in u: return "NULL"
    if "REJECT" in u: return "REJECTED"
    if "LIVE" in u: return "LIVE"
    return "REJECTED"


d = json.load(open(HERE / "strategy_data.json", encoding="utf-8"))
out = json.loads(json.dumps(d))
for k in ["mini", "brute", "structure"]:
    for s in out[k]:
        full = s["status"]
        s["status"] = short_status(full)
        if len(full) > 30 and full != s["status"]:
            s["verdict_why"] = "STATUS DETAIL: " + full + " — " + s["verdict_why"]

# ---- HTML ----
payload = json.dumps(out, separators=(",", ":"))
tpl = open(HERE / "template.html", encoding="utf-8").read()
html_dest = ROOT / "STRATEGY_ENCYCLOPEDIA.html"
html_dest.write_text(tpl.replace("__DATA__", payload), encoding="utf-8")
print(f"html: {html_dest} ({html_dest.stat().st_size/1e3:.0f} KB)")

# ---- Markdown ----
SEC = {"mini": ("V5 MINI — the frozen final book (FINAL by user order 2026-07-04)",),
       "brute": ("BRUTE FORCE — the systematic hunts",),
       "structure": ("MARKET STRUCTURE — the ICT/structure map",)}
L = []
L.append("# STRATEGY ENCYCLOPEDIA — every strategy this desk has built & tested")
L.append("")
L.append(f"Generated {d['generated']} from a 5-agent source extraction, verified by a 3-agent")
L.append("pass (accuracy PASS; 2 completeness gaps fixed). Data: research/strategy_encyclopedia/")
L.append("strategy_data.json (edit + re-run build.py to regenerate this file and the HTML —")
L.append("do NOT re-run the extraction agents). Interactive version: STRATEGY_ENCYCLOPEDIA.html.")
L.append("")
n = sum(len(out[k]) for k in SEC)
L.append(f"**{n} strategies.** 'unclear from source' = the sources genuinely don't say; nothing was guessed.")
for k, (title,) in SEC.items():
    L.append("")
    L.append(f"## {title}  ({len(out[k])} strategies)")
    L.append("")
    L.append("| Strategy | Status | PF | Win | Net R | Max DD |")
    L.append("|---|---|---|---|---|---|")
    for s in out[k]:
        r = s["results"]
        L.append(f"| {s['name']} | {s['status']} | {r['pf']} | {r['win_rate']} | {r['net_r']} | {r['maxdd']} |")
    for s in out[k]:
        r = s["results"]
        L.append("")
        L.append(f"### {s['name']}  `[{s['status']}]`")
        L.append("")
        L.append(f"**Purpose:** {s['purpose']}")
        L.append("")
        L.append(f"- **Entry:** {s['entry_rules']}")
        L.append(f"- **Exit:** {s['exit_rules']}")
        L.append(f"- **Stop-loss:** {s['stop_logic']}")
        L.append(f"- **Take-profit:** {s['tp_logic']}")
        L.append(f"- **Long side:** {s['long_rules']}")
        L.append(f"- **Short side:** {s['short_rules']}")
        L.append(f"- **Filters:** {s['filters']}")
        L.append(f"- **Indicators:** {s['indicators']}")
        L.append(f"- **Timeframe:** {s['timeframe']} | **Markets:** {s['symbols']}")
        L.append(f"- **Params tested:** {s['params_tested']}")
        L.append(f"- **Params final:** {s['params_final']}")
        extra = f" | {r['extra']}" if r.get("extra") else ""
        L.append(f"- **Results:** PF {r['pf']} | win {r['win_rate']} | net {r['net_r']} | maxDD {r['maxdd']}{extra}")
        L.append(f"- **Strengths:** {s['strengths']}")
        L.append(f"- **Weaknesses:** {s['weaknesses']}")
        L.append(f"- **Why kept/rejected:** {s['verdict_why']}")
        L.append(f"- **Rebuild notes:** {s['rebuild_notes']}")
md_dest = ROOT / "docs" / "STRATEGY_ENCYCLOPEDIA.md"
md_dest.write_text("\n".join(L), encoding="utf-8")
print(f"md:   {md_dest} ({md_dest.stat().st_size/1e3:.0f} KB)")
