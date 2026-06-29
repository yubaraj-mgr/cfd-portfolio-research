"""Parse the headless reports for the REBUILT-this-session EAs and reconcile vs Python.

MT5: terminal64 /config headless, Dukascopy feed, 2018.01.01-2026.06.19, M1-OHLC.
Python: portfolio_trades.csv (IC .a) for the core modules; WTI from the curve (Dukascopy crude).
N / Win% / PF are sizing-independent -> valid cross-broker parity metrics.
"""
import re, os
import pandas as pd

REPO = r"C:\Users\yubar\Documents\Codex\2026-06-20\files-mentioned-by-the-user-new"
DATA = r"C:\Users\yubar\AppData\Roaming\MetaQuotes\Terminal\F762D69EEEA9B4430D7F17C82167C844"
OUT  = os.path.join(REPO, "reports", "mt5_headless")

# label | report basename | python modules (csv) OR ("__lit__", N, Win) | note
TESTS = [
    ("EURUSD_MR_DipFade_Long",     "mt5_EURUSD_MR_DipFade_Long_EA",      ["EURUSD_MR_DipFade_Long"], "rebuilt"),
    ("USDCHF_MR_StretchFade_Short","mt5_USDCHF_MR_StretchFade_Short_EA",  ["USDCHF_MR_StretchFade_Short"], "rebuilt"),
    ("USTEC_Reclaim+NR7",          "mt5_USTEC_Reclaim_NR7_EA",            ["USTEC_D1EMA50_Reclaim", "USTEC_NR7_Short"], "rebuilt 2-module, USATECH.IDX proxy"),
    ("WTI_Donchian55_Short",       "mt5_WTI_Donchian55_Short_EA",         ("__lit__", 633, 35.5), "new sleeve, LIGHT.CMD vs curve WTI_H1"),
]

def num(s): return float(s.replace("\xa0", "").replace(" ", "").replace(",", ""))
def read_text(path):
    b = open(path, "rb").read()
    if b[:2] == b"\xff\xfe": return b.decode("utf-16-le", errors="ignore")
    if b[:3] == b"\xef\xbb\xbf": return b.decode("utf-8-sig", errors="ignore")
    return b.decode("utf-8", errors="ignore")

def parse_html(path):
    txt = re.sub(r"<[^>]+>", " ", read_text(path)).replace("&nbsp;", "\xa0")
    txt = re.sub(r"[ \t]+", " ", txt)
    def grab(pat, cast=num, default=None):
        m = re.search(pat, txt); return cast(m.group(1)) if m else default
    return {
        "MT5_N":   grab(r"Total Trades:\s*([\d \xa0]+)", lambda s: int(num(s))),
        "MT5_Win": grab(r"Profit Trades \(% of total\):\s*[\d \xa0]+\(([\d.]+)%\)", float),
        "MT5_PF":  grab(r"Profit Factor:\s*([\d.]+)", float),
        "MT5_Qual":grab(r"History Quality:\s*([\d]+)%", float),
    }

def py_from_csv(trades, mods):
    d = trades[trades["module"].isin(mods)]
    d = d[(pd.to_datetime(d["entry_dt"]) >= "2018-01-01") & (pd.to_datetime(d["entry_dt"]) < "2026-06-19")]
    n = len(d)
    if n == 0: return dict(Py_N=0, Py_Win=None)
    return dict(Py_N=n, Py_Win=round(100 * (d["r_net"] > 0).mean(), 1))

def verdict(r):
    if r.get("MT5_N") is None: return "PENDING/NO-REPORT"
    if r["MT5_N"] == 0:        return "EA-NO-FIRE"
    dn, dw = r.get("dN"), r.get("dWin")
    if dn is None: return "PARTIAL"
    q = r.get("MT5_Qual") or 0
    tag = "" if q >= 85 else f" (DATA {int(q)}%)"
    if abs(dn) <= 8 and (dw is None or abs(dw) <= 5):  return "MATCH" + tag
    if abs(dn) <= 15 and (dw is None or abs(dw) <= 8): return "CLOSE" + tag
    return "DIVERGE" + tag

def main():
    trades = pd.read_csv(os.path.join(REPO, "portfolio_trades.csv"))
    rows = []
    for label, report, py, note in TESTS:
        if isinstance(py, tuple) and py[0] == "__lit__":
            pyd = dict(Py_N=py[1], Py_Win=py[2])
        else:
            pyd = py_from_csv(trades, py)
        r = dict(label=label, note=note, **pyd)
        htm = os.path.join(DATA, report + ".htm")
        if os.path.exists(htm):
            r.update(parse_html(htm))
            if r.get("MT5_N") and pyd["Py_N"]:
                r["dN"] = round(100 * (r["MT5_N"] - pyd["Py_N"]) / pyd["Py_N"], 1)
            if r.get("MT5_Win") is not None and pyd.get("Py_Win") is not None:
                r["dWin"] = round(r["MT5_Win"] - pyd["Py_Win"], 1)
        r["verdict"] = verdict(r)
        rows.append(r)
    cols = ["label", "verdict", "MT5_N", "Py_N", "dN", "MT5_Win", "Py_Win", "dWin", "MT5_PF", "MT5_Qual", "note"]
    df = pd.DataFrame(rows)
    for c in cols:
        if c not in df.columns: df[c] = None
    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(df[cols].to_string(index=False))
    df[cols].to_csv(os.path.join(OUT, "reconcile_rebuilt.csv"), index=False)
    print("\nwrote reconcile_rebuilt.csv")

if __name__ == "__main__":
    main()
