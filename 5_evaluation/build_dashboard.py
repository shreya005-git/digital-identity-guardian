"""
Person 5 - Dashboard for the demo (Digital Identity Guardian).

Reads a decisions file in Person 4's format (one row per event, with
risk_hybrid / level_hybrid / trust_hybrid / decision_hybrid, ml_risk, rule_risk, fired_rules)
and writes ONE self-contained HTML page (no internet needed) that steps through
the demo sessions event by event, showing trust, risk, why the risk changed, and the decision.

Run:  python build_dashboard.py decisions_test.csv dashboard.html
Open dashboard.html in any browser. Keys: right/left arrow = next/previous event, space = play/pause.
"""
import json
import sys

import pandas as pd

DEMO = [  # (session_id, tab title, one-line story)
    ("S00058", "1. Normal work", "A normal working session: risk stays LOW and every action, including a download, is allowed."),
    ("S00869", "2. New device", "The user logs in from a new laptop in a new location. Risk rises to MEDIUM and the download asks for a quick verification, which the real user passes."),
    ("S00078", "3. Request burst", "A burst of fast requests from a new location raises risk to MEDIUM. The verification fails, so the session goes to HIGH and further downloads need re-authentication."),
    ("S00153", "4. Attacker denied", "Three failed settings changes trigger the hard rule: the session goes straight to HIGH. The attacker fails re-authentication and the download is denied."),
]
SYSTEM = "hybrid"
ACTION = {"login": "Login", "view_document": "View document", "download_sensitive": "Download",
          "change_settings": "Change settings", "export_sensitive": "Export"}


def build(decisions_path, out_path):
    d = pd.read_csv(decisions_path)
    d["fired_rules"] = d.fired_rules.fillna("")
    sessions = []
    for sid, title, story in DEMO:
        x = d[d.session_id == sid].sort_values("seq")
        if x.empty:
            raise SystemExit(f"session {sid} not found in {decisions_path}")
        events, failed_before, passed_before = [], False, False
        for r in x.itertuples():
            dec = getattr(r, f"decision_{SYSTEM}")
            level_after = getattr(r, f"level_{SYSTEM}")
            level_at = {"verify_pass": "MEDIUM", "verify_fail": "MEDIUM",
                        "reauth_pass": "HIGH", "reauth_fail": "HIGH"}.get(dec, level_after)
            rules = [p.strip() for p in r.fired_rules.split("|") if p.strip()]
            risk, base = float(getattr(r, f"risk_{SYSTEM}")), 0.65 * float(r.ml_risk) + 0.35 * float(r.rule_risk)
            note = ""
            if abs(risk - base) >= 0.1:
                if r.hard_rule == 1 and base < 70 <= risk:
                    note = f"Raised to {risk:.1f}: the hard rule sets a floor of 70" + (" and failed checks push it higher" if risk > 70.05 and failed_before else "")
                elif risk > base and failed_before:
                    note = f"Raised to {risk:.1f} by earlier failed checks in this session"
                elif risk < base and passed_before:
                    note = f"Lowered to {risk:.1f} after a passed check"
                else:
                    note = f"Adjusted to {risk:.1f} by the risk engine"
            events.append(dict(seq=int(r.seq), action=ACTION.get(r.action, r.action),
                               risk=round(float(getattr(r, f"risk_{SYSTEM}")), 1),
                               trust=round(float(getattr(r, f"trust_{SYSTEM}")), 1),
                               level_at=level_at, level_after=level_after, decision=dec,
                               ml=round(float(r.ml_risk), 1), rule=round(float(r.rule_risk), 1),
                               rules=rules, hard=int(r.hard_rule), note=note))
            failed_before |= dec.endswith("_fail")
            passed_before |= dec.endswith("_pass")
        sessions.append(dict(id=sid, user=str(x.user_id.iloc[0]), title=title, story=story, events=events))
    html = TEMPLATE.replace("__DATA__", json.dumps(sessions))
    open(out_path, "w", encoding="utf8").write(html)
    print(f"Wrote {out_path} with {len(sessions)} demo sessions")


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Digital Identity Guardian Dashboard</title>
<style>
:root{color-scheme:light;--bg:#f4f5f2;--surface:#fcfcfb;--line:#e1e1dc;--grid:#ecece7;--t1:#0b0b0b;--t2:#52514e;--t3:#7b7a75;
--risk:#2a78d6;--trust:#eb6834;--good:#0ca30c;--warning:#fab219;--serious:#ec835a;--critical:#d03b3b;--accent:#14375e;--chip:#eef1f6}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;--bg:#121211;--surface:#1a1a19;--line:#33332f;--grid:#262624;
--t1:#f0efec;--t2:#c3c2b7;--t3:#8f8e86;--risk:#3987e5;--trust:#d95926;--accent:#9fb8d9;--chip:#24272d}}
:root[data-theme="dark"]{color-scheme:dark;--bg:#121211;--surface:#1a1a19;--line:#33332f;--grid:#262624;--t1:#f0efec;--t2:#c3c2b7;--t3:#8f8e86;
--risk:#3987e5;--trust:#d95926;--accent:#9fb8d9;--chip:#24272d}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--t1);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:20px 16px 32px}
header{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap}
h1{font-size:22px;margin:0;color:var(--accent)} .sub{color:var(--t2);font-size:13px}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 8px}
.tab{border:1px solid var(--line);background:var(--surface);color:var(--t1);padding:8px 14px;border-radius:8px;cursor:pointer;font:inherit;font-size:14px}
.tab[aria-selected="true"]{background:var(--accent);color:var(--surface);border-color:var(--accent)}
.story{color:var(--t2);margin:6px 0 14px;min-height:22px}
.controls{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:14px}
.btn{border:1px solid var(--line);background:var(--surface);color:var(--t1);padding:7px 12px;border-radius:8px;cursor:pointer;font:inherit;font-size:14px}
.btn:hover,.tab:hover{border-color:var(--t3)} input[type=range]{flex:1;min-width:160px;accent-color:var(--accent)}
.pos{color:var(--t2);font-size:13px;min-width:120px;text-align:right}
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin-bottom:12px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.label{font-size:12px;color:var(--t2);text-transform:uppercase;letter-spacing:.04em}
.big{font-size:34px;font-weight:650;line-height:1.1;margin-top:4px;font-variant-numeric:tabular-nums}
.small{font-size:13px;color:var(--t2);margin-top:4px}
.badge{display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:600;padding:3px 9px;border-radius:999px;border:1.5px solid;margin-top:6px}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block}
.decision{font-size:20px;font-weight:650;margin-top:6px;display:flex;align-items:center;gap:8px}
.ico{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;color:#fff;font-size:15px;font-weight:700;flex:none}
.grid2{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:12px}
.chart-head{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
.legend{display:flex;gap:14px;font-size:13px;color:var(--t2)} .legend span{display:inline-flex;align-items:center;gap:6px}
.sw{width:16px;height:2px;display:inline-block}
svg text{font:12px system-ui,sans-serif;fill:var(--t2)}
.why ul{list-style:none;margin:8px 0 0;padding:0} .why li{display:flex;justify-content:space-between;padding:5px 0;border-bottom:1px solid var(--grid);font-size:14px}
.why li:last-child{border-bottom:0} .pts{font-variant-numeric:tabular-nums;color:var(--t2)}
.formula{font-size:13px;color:var(--t2);margin-top:10px;background:var(--chip);padding:8px 10px;border-radius:8px;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}
th{text-align:left;color:var(--t2);font-weight:600;border-bottom:1px solid var(--line);padding:6px 6px}
td{padding:6px;border-bottom:1px solid var(--grid)} tr.cur td{background:var(--chip);font-weight:600}
.tip{position:fixed;pointer-events:none;background:var(--surface);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:13px;
box-shadow:0 4px 14px rgba(0,0,0,.12);display:none;z-index:5;max-width:240px}
.foot{color:var(--t3);font-size:12px;margin-top:14px}
@media (max-width:860px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.grid2{grid-template-columns:1fr}.big{font-size:28px}}
</style></head><body>
<div class="wrap">
<header><div><h1>Digital Identity Guardian</h1><div class="sub">Live session monitor &middot; hybrid system &middot; every event is scored before it runs</div></div>
<button class="btn" id="theme" aria-label="Toggle dark mode">Light / Dark</button></header>
<div class="tabs" role="tablist" id="tabs"></div>
<div class="story" id="story"></div>
<div class="controls">
 <button class="btn" id="reset" aria-label="Back to login">&#8676; Start</button>
 <button class="btn" id="prev" aria-label="Previous event">&#9664; Prev</button>
 <button class="btn" id="play" aria-label="Play or pause">&#9654; Play</button>
 <button class="btn" id="next" aria-label="Next event">Next &#9654;</button>
 <button class="btn" id="jump" aria-label="Jump to next decision">Next sensitive action &#8677;</button>
 <input type="range" id="slider" min="0" value="0" aria-label="Event">
 <div class="pos" id="pos"></div>
</div>
<div class="tiles">
 <div class="card"><div class="label">Event</div><div class="big" id="ev"></div><div class="small" id="act"></div></div>
 <div class="card"><div class="label">Risk (0&ndash;100)</div><div class="big" id="risk"></div><div id="lvl"></div></div>
 <div class="card"><div class="label">Trust (0&ndash;100)</div><div class="big" id="trust"></div><div class="small" id="trustnote"></div></div>
 <div class="card"><div class="label">Decision</div><div class="decision" id="dec"></div><div class="small" id="decnote"></div></div>
</div>
<div class="grid2">
 <div class="card"><div class="chart-head"><div class="label">Risk and trust over the session</div>
  <div class="legend"><span><i class="sw" style="background:var(--risk)"></i>Risk</span><span><i class="sw" style="background:var(--trust)"></i>Trust</span></div></div>
  <svg id="chart" viewBox="0 0 640 260" width="100%" role="img" aria-label="Risk and trust per event"></svg></div>
 <div class="card why"><div class="label">Why the risk is at this level</div><ul id="why"></ul><div class="formula" id="formula"></div></div>
</div>
<div class="card" style="margin-top:12px"><div class="label" style="margin-bottom:6px">Recent events (audit log)</div>
 <table><thead><tr><th>#</th><th>Action</th><th>Risk</th><th>Level</th><th>Trust</th><th>Decision</th></tr></thead><tbody id="log"></tbody></table></div>
<div class="foot">Risk levels: MEDIUM at 40, HIGH at 70 (or immediately after a failed check or the hard rule). Viewing is always allowed; sensitive actions need verification at MEDIUM and re-authentication at HIGH, and are denied only if the check fails.</div>
</div>
<div class="tip" id="tip"></div>
<script>
const S = __DATA__;
const RULE = {new_device:"New device",new_location:"New location",odd_hour:"Odd hour",rate_high:"High request rate",
 resource_dev:"Unusual resources",sensitive_high:"Many sensitive actions",privileged_high:"Many privileged actions",failed_any:"Failed action"};
const LV = {LOW:["Low","var(--good)"],MEDIUM:["Medium","var(--warning)"],HIGH:["High","var(--critical)"]};
const DEC = {allow:["Allowed","&#10003;","var(--good)",""],verify_pass:["Verified &rarr; allowed","&#10003;","var(--good)","Quick verification passed"],
 verify_fail:["Verification failed &rarr; denied","&#10005;","var(--critical)","Session moves to HIGH"],
 reauth_pass:["Re-authenticated &rarr; allowed","&#10003;","var(--good)","Re-authentication passed"],
 reauth_fail:["Re-authentication failed &rarr; denied","&#10005;","var(--critical)","Action denied and logged"]};
let si=0, ei=0, timer=null; const $=id=>document.getElementById(id);
function badge(l){const [t,c]=LV[l];return `<span class="badge" style="border-color:${c}"><i class="dot" style="background:${c}"></i>${t}</span>`}
function decHTML(d,level){const [t,i,c]=DEC[d];
 const label = d==="allow" && level==="HIGH" ? "Allowed (view only)" : t;
 return `<span class="ico" style="background:${c}">${i}</span><span>${label}</span>`}
function ruleLabel(r){if(r.startsWith("HARD:"))return ["Hard rule: 3+ failed privileged actions","floor 70"];
 const m=r.match(/^(\w+)\+(\d+)$/);return m?[RULE[m[1]]||m[1],"+"+m[2]]:[r,""]}
function tabs(){$("tabs").innerHTML=S.map((s,i)=>`<button class="tab" role="tab" aria-selected="${i===si}" data-i="${i}">${s.title}</button>`).join("");
 document.querySelectorAll(".tab").forEach(b=>b.onclick=()=>{si=+b.dataset.i;ei=0;stop();render()})}
function render(){const s=S[si],E=s.events,e=E[ei];tabs();
 $("story").textContent=s.story+"  (session "+s.id+", user "+s.user+")";
 $("slider").max=E.length-1;$("slider").value=ei;$("pos").textContent=`event ${ei} of ${E.length-1}`;
 $("ev").textContent="#"+e.seq;$("act").textContent=e.action;
 $("risk").textContent=e.risk.toFixed(1);
 $("lvl").innerHTML=badge(e.level_at)+(e.level_after!==e.level_at?` <span class="small">&rarr;</span> `+badge(e.level_after):"");
 $("trust").textContent=e.trust.toFixed(1);
 $("trustnote").textContent=e.trust<50?"Below 50: level cannot drop below MEDIUM":"Slows recovery; never decides alone";
 $("dec").innerHTML=decHTML(e.decision,e.level_at);$("decnote").textContent=DEC[e.decision][3]||(e.action==="Login"?"Password + MFA passed (simulated)":"");
 const rules=e.rules.map(ruleLabel);
 $("why").innerHTML=(rules.length?rules.map(([a,b])=>`<li><span>${a}</span><span class="pts">${b}</span></li>`).join(""):`<li><span>No rule fired</span><span class="pts">0</span></li>`)
  +`<li><span>ML anomaly score (Isolation Forest)</span><span class="pts">${e.ml.toFixed(1)}</span></li>`;
 const base=0.65*e.ml+0.35*e.rule;
 $("formula").innerHTML=`Hybrid = 0.65 &times; ML ${e.ml.toFixed(1)} + 0.35 &times; Rules ${e.rule.toFixed(0)} = <b>${base.toFixed(1)}</b>`+(e.note?`<br>${e.note}`:"");
 const start=Math.max(0,ei-7);
 $("log").innerHTML=E.slice(start,ei+1).reverse().map(x=>`<tr class="${x===e?"cur":""}"><td>${x.seq}</td><td>${x.action}</td><td>${x.risk.toFixed(1)}</td><td>${LV[x.level_after][0]}</td><td>${x.trust.toFixed(0)}</td><td>${DEC[x.decision][0]}</td></tr>`).join("");
 chart(E)}
function chart(E){const W=640,H=260,L=34,R=14,T=12,B=30,n=E.length,svg=$("chart");
 const X=i=>L+(n>1?i*(W-L-R)/(n-1):0),Y=v=>T+(100-v)*(H-T-B)/100;let g="";
 for(const v of [0,25,50,75,100])g+=`<line x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--grid)"/><text x="${L-6}" y="${Y(v)+4}" text-anchor="end">${v}</text>`;
 for(const [v,t] of [[40,"MEDIUM 40"],[70,"HIGH 70"]])g+=`<line x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--t3)" stroke-dasharray="4 4"/><text x="${W-R}" y="${Y(v)-4}" text-anchor="end">${t}</text>`;
 const step=Math.max(1,Math.ceil(n/12));for(let i=0;i<n;i+=step)g+=`<text x="${X(i)}" y="${H-10}" text-anchor="middle">${E[i].seq}</text>`;
 g+=`<rect x="${X(ei)}" y="${T}" width="${Math.max(0,W-R-X(ei))}" height="${H-T-B}" fill="var(--surface)" opacity=".55"/>`;
 const path=k=>E.slice(0,ei+1).map((e,i)=>(i?"L":"M")+X(i).toFixed(1)+","+Y(e[k]).toFixed(1)).join("");
 g+=`<path d="${path("trust")}" fill="none" stroke="var(--trust)" stroke-width="2" stroke-linejoin="round"/>`;
 g+=`<path d="${path("risk")}" fill="none" stroke="var(--risk)" stroke-width="2" stroke-linejoin="round"/>`;
 E.slice(0,ei+1).forEach((e,i)=>{if(e.decision!=="allow"||/Download|Export|Change/.test(e.action)){const c=DEC[e.decision][2];
  g+=`<circle cx="${X(i)}" cy="${Y(e.risk)}" r="5" fill="${c}" stroke="var(--surface)" stroke-width="2"/>`}});
 g+=`<line x1="${X(ei)}" x2="${X(ei)}" y1="${T}" y2="${H-B}" stroke="var(--t2)"/>`;
 E.forEach((e,i)=>{const w=(W-L-R)/Math.max(1,n-1);g+=`<rect class="hit" data-i="${i}" x="${X(i)-w/2}" y="${T}" width="${w}" height="${H-T-B}" fill="transparent"/>`});
 svg.innerHTML=g;
 svg.querySelectorAll(".hit").forEach(r=>{r.onmousemove=ev=>{const e=E[+r.dataset.i],t=$("tip");
  t.innerHTML=`<b>#${e.seq} ${e.action}</b><br>Risk ${e.risk.toFixed(1)} &middot; ${LV[e.level_after][0]}<br>Trust ${e.trust.toFixed(1)}<br>${DEC[e.decision][0]}`;
  t.style.display="block";t.style.left=Math.min(ev.clientX+14,innerWidth-250)+"px";t.style.top=(ev.clientY+14)+"px"};
  r.onmouseleave=()=>$("tip").style.display="none";r.onclick=()=>{ei=+r.dataset.i;stop();render()}})}
function stop(){clearInterval(timer);timer=null;$("play").innerHTML="&#9654; Play"}
function go(d){const n=S[si].events.length;ei=Math.max(0,Math.min(n-1,ei+d));render()}
$("next").onclick=()=>{stop();go(1)};$("prev").onclick=()=>{stop();go(-1)};$("reset").onclick=()=>{stop();ei=0;render()};
$("jump").onclick=()=>{stop();const E=S[si].events;for(let i=ei+1;i<E.length;i++){if(/Download|Export|Change/.test(E[i].action)||E[i].decision!=="allow"){ei=i;break}}render()};
$("slider").oninput=e=>{stop();ei=+e.target.value;render()};
$("play").onclick=()=>{if(timer){stop();return}$("play").innerHTML="&#10074;&#10074; Pause";
 timer=setInterval(()=>{if(ei>=S[si].events.length-1){stop();return}go(1)},900)};
document.addEventListener("keydown",e=>{if(e.key==="ArrowRight"){stop();go(1)}else if(e.key==="ArrowLeft"){stop();go(-1)}else if(e.key===" "){e.preventDefault();$("play").click()}});
$("theme").onclick=()=>{const r=document.documentElement,dark=r.dataset.theme?r.dataset.theme==="dark":matchMedia("(prefers-color-scheme: dark)").matches;r.dataset.theme=dark?"light":"dark"};
render();
</script></body></html>
"""

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
