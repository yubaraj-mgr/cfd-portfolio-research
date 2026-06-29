"""
new_portfolio_dollar_curve.py — the MAIN PORTFOLIO dollar curve.

Combines every trade-discrete sleeve into ONE $ equity curve via the pbf per-trade method
(fixed lot at entry, broker max-lot realism), on Dukascopy deep history (2000-2026):
    deep momentum/MR book + crude short + Friday-long + RV(USTEC-US500) + RV(XAU-WTI).
RV spreads are entry-z normalized (r_risk = r_std / (StopZ - |entry_z|)) so their spread-std
returns become real risk-R before they join the curve. Carry is a monthly-return overlay
(~0.30% notional, not trade-discrete) — reported in COMBINED_PORTFOLIO_REPORT.md, not here.

Run:  PYTHONUTF8=1 python research/new_portfolio_dollar_curve.py [initial_capital]
"""
import importlib.util, pathlib, sys, warnings, json, webbrowser
warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from src.strategy.module_meta import MODULE_RISK_PCT


def _imp(name, rel):
    s = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


pbf = _imp("pbf", "portfolio_backtest_full.py")
H = _imp("dh", "research/dukascopy/drought_hunt_helpers.py")
CMD = ROOT / "research/diversifier/commodity_deep_data"
COLS = ["symbol", "module", "entry_dt", "exit_dt", "r_net", "stop_dist", "risk_pct"]
INITIAL = float(sys.argv[1]) if len(sys.argv) > 1 else 12000.0
# CUT 2026-06-29 by leave-one-out analysis: removing each one improved (or didn't dent) the equity
# curve. GBPJPY_Long was outright drag (+$25M & -6.7pp maxDD on removal); the other 3 were neutral.
# WTI_Donchian55_Short is KEPT — removing it deepens the drought DD by 10.6pp (it's the drought hedge).
DROP = {"GBPJPY_Long", "USDJPY_MR_DipFade_Long", "BTC_PDL_Sweep_Long", "BTC_EMA50_Long"}


def bdaily(sym):
    return H.load_h1(sym).set_index("dt")["close"].resample("1D").last().dropna()


def cdaily(name):
    df = pd.read_csv(CMD / f"{name}_Daily.csv"); df.columns = [c.strip("<>").lower() for c in df.columns]
    df["dt"] = pd.to_datetime(df["date"] + " " + df["time"], errors="coerce")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df.dropna(subset=["dt", "close"]).set_index("dt")["close"].sort_index()


def deep_book():
    b = pd.read_csv(ROOT / "research/dukascopy/output/portfolio_trades.csv", parse_dates=["entry_dt", "exit_dt"])
    b = b[~b["module"].isin(DROP)]                       # drop the cut laggards (leave-one-out)
    b["risk_pct"] = b["module"].map(MODULE_RISK_PCT).fillna(1.0)
    return b[COLS]


def crude():
    w = pd.read_csv(CMD / "WTI_H1.csv"); w.columns = [c.strip("<>").lower() for c in w.columns]
    w["dt"] = pd.to_datetime(w["date"] + " " + w["time"], errors="coerce")
    for c in ["open", "high", "low", "close"]:
        w[c] = pd.to_numeric(w[c], errors="coerce")
    w = w.dropna(subset=["dt", "close"]).sort_values("dt").reset_index(drop=True)
    pc = w["close"].shift(1)
    w["tr"] = pd.concat([(w.high - w.low).abs(), (w.high - pc).abs(), (w.low - pc).abs()], axis=1).max(axis=1)
    w["atr14"] = w["tr"].rolling(14, min_periods=14).mean(); w["dlo55"] = w["low"].rolling(55).min().shift(1)
    cr = pd.DataFrame(H.fast_sim(w.open.values, w.high.values, w.low.values, w.close.values, w.atr14.values,
                                 (w["close"] < w["dlo55"]).fillna(False).values, w.dt.values, -1, 2.0, 2.0, 0, "WTI", "S"))
    cr["entry_dt"] = pd.to_datetime(cr["entry_dt"]); cr["exit_dt"] = pd.to_datetime(cr["exit_dt"])
    cr["r_net"] = cr["r"] - 0.10 / cr["stop_dist"]; cr["risk_pct"] = 0.50
    cr["symbol"] = "WTI"; cr["module"] = "WTI_Donchian55_Short"
    return cr[COLS]


def friday():
    def fri(sym, spr):
        d = H.load_h1(sym).set_index("dt")
        dd = pd.DataFrame({"close": d["close"].resample("1D").last(), "atr": d["atr14"].resample("1D").last()}).dropna()
        dd["ret"] = dd["close"].diff().shift(-1); dd = dd[dd.index.dayofweek == 4].dropna(subset=["ret", "atr"])
        return pd.DataFrame({"symbol": sym, "module": "EQ_Friday_Long", "entry_dt": dd.index,
                             "exit_dt": dd.index + pd.Timedelta(days=3),
                             "r_net": dd["ret"].values / dd["atr"].values - spr / dd["atr"].values,
                             "stop_dist": np.nan, "risk_pct": 0.50})   # RISK-TUNE 2026-06-29: 0.25 -> 0.50
    return pd.concat([fri("US500.a", 0.5), fri("USTEC.a", 1.5)])[COLS]


def rv_trades(a, b, win, entry, stop, hold, cost, risk, mod, sym):
    df = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    beta = df["a"].rolling(win).cov(df["b"]) / df["b"].rolling(win).var()
    sp = (df["a"] - beta * df["b"]); z = ((sp - sp.rolling(win).mean()) / sp.rolling(win).std())
    sd = sp.rolling(win).std(); idx = df.index
    spv, zv, sdv = sp.values, z.values, sd.values
    out = []; i = win + 1; n = len(spv); pos = None
    while i < n:
        if pos is None:
            if zv[i] >= entry: pos = (-1, i)
            elif zv[i] <= -entry: pos = (+1, i)
        else:
            side, ei = pos; zi = zv[i]; held = i - ei
            if (side == 1 and zi >= 0) or (side == -1 and zi <= 0) or abs(zi) >= stop or (hold > 0 and held >= hold):
                r_std = (spv[i] - spv[ei]) * side / max(sdv[ei], 1e-9) - cost / max(sdv[ei], 1e-9)
                gap = max(stop - abs(zv[ei]), 0.25)        # entry-z risk normalization (clamped)
                out.append((sym, mod, idx[ei], idx[i], r_std / gap, np.nan, risk)); pos = None
        i += 1
    return pd.DataFrame(out, columns=COLS)


def stats(eq, initial):
    e = eq["equity"].values; pk = np.maximum.accumulate(e); dd = ((e - pk) / pk).min()
    yrs = (eq["exit_dt"].iloc[-1] - eq["exit_dt"].iloc[0]).days / 365.25
    m = (eq["exit_dt"] >= "2013-01-01") & (eq["exit_dt"] < "2018-01-01"); ed = eq.loc[m, "equity"].values
    ddq = ((ed - np.maximum.accumulate(ed)) / np.maximum.accumulate(ed)).min() if len(ed) > 2 else 0.0
    return e[-1], (e[-1] / initial) ** (1 / yrs) - 1, dd, ddq, yrs


def report(trades, initial, label):
    td = trades.dropna(subset=["entry_dt", "exit_dt"]).sort_values("exit_dt").reset_index(drop=True)
    fant = pbf.portfolio_equity(td, initial, 1.0); real = pbf.realistic_capped_equity(td, initial, 1.0)
    pf = td.r_net.clip(lower=0).sum() / abs(td.r_net.clip(upper=0).sum())
    print(f"\n=== {label} | ${initial:,.0f} start ===")
    print(f"  trades {len(td):,} | win {(td.r_net > 0).mean() * 100:.1f}% | PF {pf:.2f} | sumR {td.r_net.sum():+,.0f}R")
    ff, fc, fd, fdq, yrs = stats(fant, initial)
    print(f"  FANTASY  : ${ff:,.0f}  CAGR {fc * 100:.1f}%  maxDD {fd * 100:.1f}%  droughtDD {fdq * 100:.1f}%")
    if real is not None:
        rf, rc, rd, rdq, _ = stats(real, initial)
        print(f"  REALISTIC: ${rf:,.0f}  CAGR {rc * 100:.1f}%  maxDD {rd * 100:.1f}%  droughtDD {rdq * 100:.1f}%  <-- honest")
    print(f"  period {fant['exit_dt'].iloc[0].date()} -> {fant['exit_dt'].iloc[-1].date()} ({yrs:.1f} yrs)")


def per_module(trades, initial):
    """One row per STRATEGY — standalone result if you traded ONLY that module at its own risk%.
    NOTE: $/CAGR aren't comparable across strategies (different risk% + spans); compare on win%/PF/sumR."""
    rows = []
    for mod, g in trades.dropna(subset=["entry_dt", "exit_dt"]).groupby("module"):
        g = g.sort_values("exit_dt")
        eq = pbf.realistic_capped_equity(g, initial, 1.0)
        if eq is None:
            eq = pbf.portfolio_equity(g, initial, 1.0)
        e = eq["equity"].values; pk = np.maximum.accumulate(e); dd = ((e - pk) / pk).min()
        yrs = max((eq["exit_dt"].iloc[-1] - eq["exit_dt"].iloc[0]).days / 365.25, 0.01)
        pf = g.r_net.clip(lower=0).sum() / max(abs(g.r_net.clip(upper=0).sum()), 1e-9)
        rows.append((mod, len(g), (g.r_net > 0).mean() * 100, pf, g.r_net.sum(),
                     g.risk_pct.iloc[0], e[-1], (e[-1] / initial) ** (1 / yrs) - 1, dd))
    df = pd.DataFrame(rows, columns=["strategy", "trades", "win%", "PF", "sumR", "risk%", "final$", "CAGR", "maxDD"]).sort_values("sumR", ascending=False)
    print(f"\n=== EACH STRATEGY SEPARATELY  (${initial:,.0f} start, traded standalone at its own risk%) ===")
    for _, r in df.iterrows():
        print(f"  {r['strategy']:26s} n={int(r['trades']):5d}  win={r['win%']:4.1f}%  PF={r['PF']:.2f}  "
              f"sumR={r['sumR']:+7.0f}  risk={r['risk%']:.3g}%  ${r['final$']:>14,.0f}  CAGR={r['CAGR']*100:6.1f}%  maxDD={r['maxDD']*100:6.1f}%")
    print(f"\n  {len(df)} strategies. Fair comparison = win% / PF / sumR (the $/CAGR depend on each module's risk% + history length).")


_HTML = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Main Portfolio — Strategy Dashboard</title>
<style>
:root{--bg:#05060e;--card:rgba(255,255,255,.045);--line:rgba(255,255,255,.09);--cyan:#27d0ff;--mag:#ff4fd8;--green:#23f0a6;--gold:#ffd86b;--red:#ff5470;--blue:#8aa0ff;--txt:#eaf0ff;--dim:#8893b8}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--bg);color:var(--txt);font-family:'Segoe UI',system-ui,-apple-system,sans-serif;overflow-x:hidden}
#bg{position:fixed;inset:0;z-index:-2}
body::before{content:'';position:fixed;inset:0;z-index:-1;background:
 radial-gradient(1200px 800px at 12% -10%,rgba(39,208,255,.13),transparent 60%),
 radial-gradient(1000px 700px at 112% 8%,rgba(255,79,216,.11),transparent 60%),
 radial-gradient(1000px 1000px at 50% 125%,rgba(35,240,166,.10),transparent 60%)}
.wrap{max-width:1440px;margin:0 auto;padding:46px 26px 90px}
.hero{text-align:center;padding:34px 0 20px}
.eyebrow{letter-spacing:.5em;font-size:12px;color:var(--cyan);text-transform:uppercase;opacity:0;animation:fade 1s .15s forwards}
h1{font-size:clamp(40px,7.5vw,88px);font-weight:800;line-height:1;margin:12px 0 8px;background:linear-gradient(100deg,#fff,var(--cyan) 38%,var(--mag) 72%,var(--gold));-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;filter:drop-shadow(0 10px 46px rgba(39,208,255,.28));opacity:0;animation:rise 1.1s .3s forwards}
.sub{color:var(--dim);font-size:15px;opacity:0;animation:fade 1s .6s forwards}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin:36px 0 6px}
.tile{position:relative;background:var(--card);border:1px solid var(--line);border-radius:18px;padding:22px 20px;backdrop-filter:blur(12px);overflow:hidden;opacity:0;transform:translateY(22px);animation:rise .85s forwards}
.tile .k{font-size:11px;color:var(--dim);letter-spacing:.14em;text-transform:uppercase}
.tile .v{font-size:clamp(26px,3.3vw,38px);font-weight:800;margin-top:6px;font-variant-numeric:tabular-nums}
.tile.hl .v{background:linear-gradient(100deg,var(--cyan),var(--green));-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}
.tile.bad .v{color:var(--red)}
.sect{font-size:13px;letter-spacing:.32em;text-transform:uppercase;color:var(--dim);margin:46px 0 18px;display:flex;align-items:center;gap:14px}
.sect::after{content:'';flex:1;height:1px;background:var(--line)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:18px;perspective:1500px}
.card{position:relative;background:var(--card);border:1px solid var(--line);border-radius:20px;padding:22px;backdrop-filter:blur(14px);transform-style:preserve-3d;transition:transform .14s ease,box-shadow .4s,border-color .4s;opacity:0;animation:cardin .7s forwards}
.card:hover{box-shadow:0 34px 90px -34px var(--ac),0 0 60px -30px var(--ac);border-color:var(--ac)}
.card .rk{position:absolute;top:15px;right:17px;font-size:12px;font-weight:800;color:var(--dim)}
.card .nm{font-weight:700;font-size:15.5px;padding-right:34px;letter-spacing:.01em}
.card .big{font-size:42px;font-weight:800;margin:12px 0 0;color:var(--ac);font-variant-numeric:tabular-nums;text-shadow:0 0 26px var(--ac)}
.card .bl{font-size:10px;color:var(--dim);letter-spacing:.2em;text-transform:uppercase}
.bar{height:6px;border-radius:6px;background:rgba(255,255,255,.06);margin:15px 0 16px;overflow:hidden}
.bar>i{display:block;height:100%;width:0;border-radius:6px;background:linear-gradient(90deg,var(--ac),#ffffff55);transition:width 1.5s cubic-bezier(.2,.85,.2,1)}
.mt{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px 8px}
.mt .mk{font-size:10px;color:var(--dim);letter-spacing:.1em;text-transform:uppercase}
.mt .mv{font-size:15px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:2px}
.panel{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:24px 26px;backdrop-filter:blur(12px)}
.foot{margin-top:54px;color:var(--dim);font-size:13px;text-align:center;line-height:1.8}
.foot b{color:var(--gold)} .foot .red{color:var(--red)}
@keyframes fade{to{opacity:1}}@keyframes rise{to{opacity:1;transform:none}}
@keyframes cardin{from{opacity:0;transform:translateY(28px) rotateX(9deg)}to{opacity:1;transform:none}}
</style></head><body><canvas id="bg"></canvas><div class="wrap">
<div class="hero"><div class="eyebrow">CFD Quant Portfolio · 2000 — 2026</div><h1>MAIN PORTFOLIO</h1>
<div class="sub">__N__ strategies · 6 edge families · $__INIT__ start · Dukascopy deep history</div></div>
<div class="tiles" id="tiles"></div>
<div class="sect">Every strategy, standalone</div><div class="grid" id="grid"></div>
<div class="sect">Win-rate vs Profit-factor · bubble = trades · colour = edge quality</div>
<div class="panel"><svg id="sc" viewBox="0 0 1000 470" style="width:100%;height:auto"></svg></div>
<div class="foot">Honest anchors: <b>__CAGR__% CAGR</b> · <span class="red">__MAXDD__% max drawdown</span> · profit factor __PF__.<br>
Backtest on Dukascopy deep history (incl. the 2002-05 crash + 2013-17 drought). Live will differ — size for the −72% and start small.</div>
</div><script>
const D=__DATA__, H=__HEAD__;
const ac=p=>p>=2.5?'#ffd86b':p>=1.8?'#23f0a6':p>=1.35?'#27d0ff':p>=1.08?'#8aa0ff':p>=1?'#b0b8d8':'#ff5470';
const usd=v=>v>=1e9?'$'+(v/1e9).toFixed(2)+'B':v>=1e6?'$'+(v/1e6).toFixed(1)+'M':v>=1e3?'$'+(v/1e3).toFixed(0)+'K':'$'+Math.round(v);
function cu(el,to,fmt,dur){dur=dur||1700;const s=performance.now();(function t(n){let p=Math.min((n-s)/dur,1);p=1-Math.pow(1-p,3);el.textContent=fmt(to*p);if(p<1)requestAnimationFrame(t)})(performance.now())}
// stat tiles
const tiles=[['Final equity',usd(H.final),'hl'],['CAGR',H.cagr.toFixed(1)+'%','hl'],['Max drawdown',H.maxdd.toFixed(1)+'%','bad'],['Total trades',H.trades.toLocaleString(),''],['Profit factor',H.pf.toFixed(2),'']];
const tw=document.getElementById('tiles');
tiles.forEach((t,i)=>{const d=document.createElement('div');d.className='tile '+t[2];d.style.animationDelay=(.15+i*.08)+'s';
 d.innerHTML='<div class="k">'+t[0]+'</div><div class="v" data-v="'+t[1]+'">'+t[1]+'</div>';tw.appendChild(d);});
// animate number tiles
setTimeout(()=>{const fv=document.querySelector('.tile.hl .v');cu(fv,H.final,usd,1900);
 const cv=document.querySelectorAll('.tile.hl .v')[1];cu(cv,H.cagr,v=>v.toFixed(1)+'%',1700);
 cu(document.querySelector('.tile.bad .v'),H.maxdd,v=>v.toFixed(1)+'%',1700);
 cu(document.querySelectorAll('.tile')[3].querySelector('.v'),H.trades,v=>Math.round(v).toLocaleString(),1700);
 cu(document.querySelectorAll('.tile')[4].querySelector('.v'),H.pf,v=>v.toFixed(2),1700);},420);
// strategy cards
const maxR=Math.max(...D.map(d=>Math.abs(d.sumR)))||1;const g=document.getElementById('grid');
D.forEach((d,i)=>{const c=ac(d.pf);const el=document.createElement('div');el.className='card';el.style.setProperty('--ac',c);el.style.animationDelay=(.5+i*.05)+'s';
 el.innerHTML='<div class="rk">#'+(i+1)+'</div><div class="nm">'+d.name+'</div>'+
 '<div class="big">'+(d.sumR>=0?'+':'')+Math.round(d.sumR).toLocaleString()+'</div><div class="bl">Sum R (net edge)</div>'+
 '<div class="bar"><i></i></div>'+
 '<div class="mt"><div><div class="mk">PF</div><div class="mv" style="color:'+c+'">'+d.pf.toFixed(2)+'</div></div>'+
 '<div><div class="mk">Win</div><div class="mv">'+d.win.toFixed(1)+'%</div></div>'+
 '<div><div class="mk">Trades</div><div class="mv">'+d.n.toLocaleString()+'</div></div>'+
 '<div><div class="mk">Risk</div><div class="mv">'+(+d.risk).toPrecision(2)+'%</div></div>'+
 '<div><div class="mk">CAGR</div><div class="mv">'+d.cagr.toFixed(1)+'%</div></div>'+
 '<div><div class="mk">Max DD</div><div class="mv" style="color:var(--red)">'+d.maxdd.toFixed(1)+'%</div></div></div>';
 g.appendChild(el);
 setTimeout(()=>{el.querySelector('.bar>i').style.width=Math.max(3,Math.abs(d.sumR)/maxR*100)+'%';},700+i*55);
 // 3D tilt
 el.addEventListener('mousemove',e=>{const r=el.getBoundingClientRect();const x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;el.style.transform='rotateY('+(x*9)+'deg) rotateX('+(-y*9)+'deg) translateZ(14px)';});
 el.addEventListener('mouseleave',()=>el.style.transform='');
});
// bubble scatter (win% x, PF y)
const sc=document.getElementById('sc');const W=1000,Hh=470,pad=58;
const xs=v=>pad+ (v/90)*(W-pad-20), ys=v=>Hh-pad-((v-0.9)/(3.2-0.9))*(Hh-pad-24);
let svg='';
for(let gx=0;gx<=90;gx+=15){const X=xs(gx);svg+='<line x1='+X+' y1='+(Hh-pad)+' x2='+X+' y2=24 stroke="rgba(255,255,255,.05)"/><text x='+X+' y='+(Hh-pad+22)+' fill="#8893b8" font-size="12" text-anchor="middle">'+gx+'%</text>';}
for(let gy=1;gy<=3;gy+=0.5){const Y=ys(gy);svg+='<line x1='+pad+' y1='+Y+' x2='+(W-20)+' y2='+Y+' stroke="rgba(255,255,255,.05)"/><text x='+(pad-10)+' y='+(Y+4)+' fill="#8893b8" font-size="12" text-anchor="end">'+gy.toFixed(1)+'</text>';}
svg+='<line x1='+pad+' y1='+ys(1)+' x2='+(W-20)+' y2='+ys(1)+' stroke="#ff547066" stroke-dasharray="5 5"/>';
svg+='<text x='+(W/2)+' y='+(Hh-8)+' fill="#8893b8" font-size="12" text-anchor="middle">WIN RATE →</text>';
svg+='<text x="16" y="'+(Hh/2)+'" fill="#8893b8" font-size="12" text-anchor="middle" transform="rotate(-90 16 '+(Hh/2)+')">PROFIT FACTOR →</text>';
sc.innerHTML=svg;
D.forEach((d,i)=>{const c=ac(d.pf);const r=Math.max(7,Math.sqrt(d.n)/2.4);const cx=xs(d.win),cy=ys(Math.min(d.pf,3.2));
 const ns='http://www.w3.org/2000/svg';const ci=document.createElementNS(ns,'circle');
 ci.setAttribute('cx',cx);ci.setAttribute('cy',cy);ci.setAttribute('r',0);ci.setAttribute('fill',c+'33');ci.setAttribute('stroke',c);ci.setAttribute('stroke-width',1.6);
 ci.style.filter='drop-shadow(0 0 8px '+c+')';
 const tt=document.createElementNS(ns,'title');tt.textContent=d.name+' — PF '+d.pf.toFixed(2)+', win '+d.win.toFixed(1)+'%, '+d.n+' trades';ci.appendChild(tt);
 sc.appendChild(ci);setTimeout(()=>{ci.style.transition='r 1s cubic-bezier(.2,.85,.2,1)';ci.setAttribute('r',r);},900+i*40);});
// particle background
const cv=document.getElementById('bg'),ctx=cv.getContext('2d');let P=[];
function rz(){cv.width=innerWidth;cv.height=innerHeight;P=[];const n=Math.min(90,Math.floor(innerWidth/16));
 for(let i=0;i<n;i++)P.push({x:Math.random()*cv.width,y:Math.random()*cv.height,vx:(Math.random()-.5)*.25,vy:(Math.random()-.5)*.25,r:Math.random()*1.6+.4});}
rz();addEventListener('resize',rz);
(function loop(){ctx.clearRect(0,0,cv.width,cv.height);
 for(const p of P){p.x+=p.vx;p.y+=p.vy;if(p.x<0||p.x>cv.width)p.vx*=-1;if(p.y<0||p.y>cv.height)p.vy*=-1;
  ctx.beginPath();ctx.arc(p.x,p.y,p.r,0,7);ctx.fillStyle='rgba(140,170,255,.5)';ctx.fill();}
 for(let i=0;i<P.length;i++)for(let j=i+1;j<P.length;j++){const a=P[i],b=P[j],dx=a.x-b.x,dy=a.y-b.y,d=Math.hypot(dx,dy);
  if(d<130){ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.strokeStyle='rgba(39,208,255,'+(.12*(1-d/130))+')';ctx.stroke();}}
 requestAnimationFrame(loop);})();
</script></body></html>"""


def write_html(trades, initial, path):
    t = trades.dropna(subset=["entry_dt", "exit_dt"])
    rows = []
    for mod, g in t.groupby("module"):
        g = g.sort_values("exit_dt")
        eq = pbf.realistic_capped_equity(g, initial, 1.0)
        if eq is None:
            eq = pbf.portfolio_equity(g, initial, 1.0)
        e = eq["equity"].values; pk = np.maximum.accumulate(e); dd = ((e - pk) / pk).min()
        yrs = max((eq["exit_dt"].iloc[-1] - eq["exit_dt"].iloc[0]).days / 365.25, 0.01)
        pf = g.r_net.clip(lower=0).sum() / max(abs(g.r_net.clip(upper=0).sum()), 1e-9)
        rows.append(dict(name=mod, n=int(len(g)), win=round(float((g.r_net > 0).mean() * 100), 1),
                         pf=round(float(pf), 2), sumR=round(float(g.r_net.sum())), risk=float(g.risk_pct.iloc[0]),
                         final=round(float(e[-1])), cagr=round(float((e[-1] / initial) ** (1 / yrs) - 1) * 100, 1),
                         maxdd=round(float(dd) * 100, 1)))
    rows.sort(key=lambda r: r["sumR"], reverse=True)
    allt = t.sort_values("exit_dt")
    eqf = pbf.realistic_capped_equity(allt, initial, 1.0)
    if eqf is None:
        eqf = pbf.portfolio_equity(allt, initial, 1.0)
    e = eqf["equity"].values; pk = np.maximum.accumulate(e); mdd = ((e - pk) / pk).min()
    yrs = (eqf["exit_dt"].iloc[-1] - eqf["exit_dt"].iloc[0]).days / 365.25
    head = dict(final=float(e[-1]), cagr=round(float((e[-1] / initial) ** (1 / yrs) - 1) * 100, 1),
                maxdd=round(float(mdd) * 100, 1), trades=int(len(allt)),
                pf=round(float(allt.r_net.clip(lower=0).sum() / abs(allt.r_net.clip(upper=0).sum())), 2),
                win=round(float((allt.r_net > 0).mean() * 100), 1))
    html = (_HTML.replace("__DATA__", json.dumps(rows)).replace("__HEAD__", json.dumps(head))
            .replace("__N__", str(len(rows))).replace("__INIT__", f"{initial:,.0f}")
            .replace("__CAGR__", f"{head['cagr']:.1f}").replace("__MAXDD__", f"{head['maxdd']:.1f}")
            .replace("__PF__", f"{head['pf']:.2f}"))
    path.write_text(html, encoding="utf-8")
    print(f"\n  Dashboard written -> {path}")
    try:
        webbrowser.open(path.resolve().as_uri())
    except Exception:
        pass


if __name__ == "__main__":
    FILTER = sys.argv[2].lower() if len(sys.argv) > 2 else None     # 2nd arg: 'each' or a name substring
    book = deep_book()                       # core book is still needed to build the full portfolio
    new = pd.concat([book, crude(), friday(),
                     rv_trades(bdaily("USTEC.a"), bdaily("US500.a"), 20, 2.5, 3.5, 40, 2.0, 0.75, "RV_Spread_MR", "USTEC"),
                     rv_trades(bdaily("XAUUSD.a"), cdaily("WTI"), 20, 3.0, 3.5, 40, 0.50, 0.75, "RV_Spread_XAUWTI", "XAUUSD")],
                    ignore_index=True)
    if FILTER is None:
        report(new, INITIAL, "MAIN PORTFOLIO (book + crude + Friday + RV USTEC-US500 + RV XAU-WTI), 2000-2026")
        print("\n  [carry sleeve = monthly-return overlay (~0.30% notional), not trade-discrete -> see COMBINED_PORTFOLIO_REPORT.md]")
    elif FILTER == "each":
        per_module(new, INITIAL)
    elif FILTER == "html":
        write_html(new, INITIAL, ROOT / "strategy_dashboard.html")
    else:
        sub = new[new.module.str.lower().str.contains(FILTER)]
        if sub.empty:
            print(f"no strategy matches '{FILTER}'. Available:\n  " + "\n  ".join(sorted(new.module.unique())))
        else:
            for mod, g in sub.groupby("module"):
                report(g.copy(), INITIAL, f"STRATEGY: {mod}")
