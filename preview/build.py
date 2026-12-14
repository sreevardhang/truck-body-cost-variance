"""Build the offline report from the SQL mart, without external packages.

Run python preview/build.py after refreshing data/mart.csv. The browser filters
the resulting extract at the month / plant / product / stage grain. Work orders
are counted once per slice, even though each has six operations.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
MART = HERE.parent / "data" / "mart.csv"
TARGET = HERE / "index.html"
STAGES = ["Cutting", "Forming", "Welding", "Paint", "Assembly", "Inspection"]
FIELDS = [
    "quoted_material", "actual_material", "quoted_labor", "actual_labor",
    "planned_hours", "actual_hours", "rework_hours",
]


def extract(path: Path) -> list:
    """Keep cents and ten-thousandths of hours exact through aggregation."""
    totals = defaultdict(lambda: [[0] * len(FIELDS) for _ in STAGES])
    orders = {}
    counts = defaultdict(int)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            group = row["month"], row["plant"], row["product"]
            order, stage = row["work_order"], row["stage"]
            if order not in orders:
                orders[order] = group, set()
                counts[group] += 1
            key, seen = orders[order]
            if key != group or stage in seen or stage not in STAGES:
                raise ValueError(f"Invalid order or stage grain for {order}, {stage}")
            seen.add(stage)
            cells = totals[group][STAGES.index(stage)]
            for index, name in enumerate(FIELDS):
                value = Decimal(row[name]) * (100 if index < 4 else 10000)
                if value != int(value):
                    raise ValueError(f"Unexpected precision for {name} on {order}")
                cells[index] += int(value)
    if not orders or any(len(stages) != len(STAGES) for _, stages in orders.values()):
        raise ValueError("Expected a nonempty mart with every stage on each order")
    return [[*key, counts[key], totals[key]] for key in sorted(totals)]


def build() -> None:
    data = {"stages": STAGES, "groups": extract(MART)}
    json_text = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    TARGET.write_bytes(PAGE.replace("__REPORT_DATA__", json_text).encode("utf-8"))
    print(f"Built {TARGET.name} from {sum(g[3] for g in data['groups']):,} orders.")


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Truck body cost variance</title>
<style>
:root{--ink:#112d3a;--teal:#007c78;--hot:#c55732;--green:#006863;--light:#f2f6f6;
 --line:#d5e1e2;--muted:#506772;--accent:#7ce1ce;--white:#fff;--blue:#254759}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:var(--light);font-family:"Segoe UI",Calibri,Arial,sans-serif;font-size:15px;font-variant-numeric:tabular-nums}
h1,h2,p{margin:0}
button,select{font:inherit;color:inherit;cursor:pointer}
button{border:0;background:none}
button:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #0056a6;outline-offset:3px;z-index:2}
button:disabled{cursor:default}
.wrap{width:min(1230px,92%);margin:auto}
header{color:var(--white);background:var(--ink)}
header .wrap{display:flex;align-items:center;justify-content:space-between;gap:24px;min-height:116px;padding:20px 0}
.eyebrow,.kicker,.smallcaps{font-weight:700;letter-spacing:.13em;text-transform:uppercase;font-size:11px}
.eyebrow{display:flex;align-items:center;gap:13px;color:var(--accent)}
.eyebrow i{height:1px;width:28px;background:#57868c}
h1{font-size:clamp(27px,3vw,38px);line-height:1.15;letter-spacing:-.04em;font-weight:650;margin-top:9px}
.truck{width:228px;height:80px;margin-left:auto;margin-right:25px;flex:none}
.disclosure{padding-left:25px;border-left:1px solid #41626e;font-size:13px;line-height:1.65;color:#d2e3e8;white-space:nowrap}
.disclosure strong{color:white;font-weight:600;display:block;font-size:15px}
.controls{background:white;border-bottom:1px solid var(--line)}
.filters{display:flex;align-items:center;gap:clamp(18px,2.6vw,42px);padding:15px 0}
.filters label,.switch{display:flex;align-items:center;gap:10px;color:var(--muted);font-weight:600;font-size:13px}
select,.segments{border:1px solid #c5d4d6;border-radius:5px;font-size:14px;color:var(--ink);background:white}
select{padding:6px 10px;min-width:140px;height:36px}
.segments{display:flex;gap:2px;padding:2px}
.segments button{padding:0 14px;min-height:30px;border-radius:3px;flex:1;font-size:13px;white-space:nowrap;font-weight:600}
.segments button:hover{background:var(--light)}
.segments button[aria-pressed=true]{color:white;background:var(--ink)}
#quarter button[aria-pressed=true]{background:var(--teal)}
#reset{margin-left:auto;display:flex;align-items:center;gap:7px;font-weight:600;color:var(--green);padding:8px 0;font-size:13px;white-space:nowrap}
#reset:disabled{color:#6e838b}
#reset svg{width:16px;height:16px}
.metrics{padding:26px 0 25px;display:grid;grid-template-columns:1.08fr 1.12fr 1fr 1fr}
.metric{padding:0 clamp(10px,2.6vw,38px);border-left:1px solid #c8d9da}
.metric:first-child{padding-left:0;border:0}
.metric:last-child{padding-right:0}
.kicker{color:var(--muted);letter-spacing:.085em}
.value{font-size:clamp(24px,2.65vw,36px);line-height:1.19;font-weight:640;letter-spacing:-.035em;margin:6px 0 4px;white-space:nowrap}
.note{color:var(--muted);font-size:13px;line-height:1.4}
.over{color:#ae411f}.under{color:var(--green)}
.report{border:1px solid var(--line);background:white;border-radius:8px;overflow:hidden}
.report-head{display:flex;gap:20px;align-items:center;justify-content:space-between;padding:18px 24px;border-bottom:1px solid var(--line)}
.report-head p{font-size:14px;color:var(--muted);line-height:1.55}
.report-head strong{color:var(--ink)}
.report-head .segments{flex-shrink:0}
.charts{display:grid;grid-template-columns:1fr 1fr}
.graph{padding:22px 24px 20px;min-width:0}
.graph+.graph{border-left:1px solid var(--line)}
h2{font-size:21px;letter-spacing:-.035em;line-height:1.2;font-weight:650}
.legend{display:flex;align-items:center;gap:16px;font-size:12px;color:var(--muted);margin:10px 0 6px}
.legend span{display:flex;align-items:center;gap:7px}
.legend span:before{content:"";display:block;width:11px;height:9px;border-radius:2px;background:var(--key)}
.chart{position:relative;height:250px}
.chart svg{display:block;width:100%;height:100%;overflow:visible}
.chart svg text{font-family:inherit;font-size:12px;fill:var(--muted)}
.chart svg text.row,.chart svg text.total{font-size:12px;fill:var(--ink);font-weight:600}
.chart svg .tick{stroke:#d7e2e3;stroke-dasharray:3 3}
.chart svg .zero{stroke:#879da3;stroke-width:1}
.chart button{position:absolute;border-radius:3px;padding:0}
.chart button:hover{background:#112d3a08}
.chart button[aria-pressed=true]{background:#007c780b;box-shadow:inset 0 0 0 1px #007c7829}
.chart button:focus-visible{outline-offset:0}
.detail{border-top:1px solid var(--line);display:flex;align-items:baseline;justify-content:space-between;gap:5px 15px;padding-top:13px;flex-wrap:wrap;line-height:1.45}
.detail strong{font-size:14px;font-weight:650}
.detail span{font-size:13px;color:var(--muted)}
.focus{padding:17px 24px;background:#e6f2f0;border-top:1px solid #d1e4e1;display:flex;align-items:center;gap:18px;font-size:14px;line-height:1.5}
.focus .smallcaps{color:var(--green);flex:none}
.focus b{font-weight:650}
details{margin-top:16px;background:#fff;border:1px solid var(--line);border-radius:6px}
summary{font-size:14px;font-weight:600;padding:14px 22px;cursor:pointer}
summary::marker{color:var(--teal)}
table{border-collapse:collapse;white-space:nowrap;width:100%;font-size:13px}
.scroll{overflow:auto}
td,th{text-align:right;border-bottom:1px solid #e4ebec;padding:9px 13px}
thead{background:#f2f6f6}
tr>*:nth-child(-n+2){text-align:left}
tbody tr:hover{background:#edf7f7}
.foot{display:flex;align-items:baseline;justify-content:space-between;gap:12px;line-height:1.55;padding:12px 1px 22px;font-size:12px;color:var(--muted)}
#csv{flex:none;cursor:pointer;color:var(--green);font-size:13px;font-weight:650}
#csv:hover{text-decoration:underline}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
@media(max-width:1080px){
.filters{gap:15px}.filters label,.switch{flex-direction:column;align-items:start;gap:6px}
#reset{align-self:end}.truck{margin-right:0;width:190px}
.graph{padding:18px}.detail{display:block}.detail span{display:block;margin-top:4px}
}
@media(max-width:870px){
.truck{display:none}.disclosure{padding-left:18px}
.metrics{grid-template-columns:1fr 1fr;gap:20px 0}.metric:nth-child(3){padding-left:0;border:0}.value{font-size:30px}
.charts{grid-template-columns:1fr}.graph+.graph{border:0;border-top:1px solid var(--line)}
.filters{display:grid;grid-template-columns:1fr 1fr 1.8fr}.filters label select,.segments{width:100%}
#reset{grid-column:3;grid-row:1;align-self:start;justify-self:end;padding:0;z-index:1}
.switch{grid-column:3;grid-row:1}.report-head .segments{width:auto}.detail{display:flex}
}
@media(max-width:680px){
header .wrap{flex-wrap:wrap;gap:9px}.disclosure{padding:0;border:0;font-size:12px;display:flex;gap:9px;white-space:normal}
.disclosure strong{font-size:12px}.filters{grid-template-columns:1fr 1fr;gap:13px}
.switch{grid-column:1/-1;grid-row:2}#reset{grid-column:2;grid-row:2}select{min-width:0}
.metrics{padding:18px 0;gap:16px 0}.metric{padding-right:6px;padding-left:12px}
.value{font-size:clamp(19px,5vw,26px)}.note{font-size:12px}.kicker{font-size:10px}
.report-head,.focus,.foot{flex-direction:column;align-items:start;gap:8px}
.report-head,.focus,.graph{padding:17px 14px}.report-head p,.focus{font-size:13px}
.chart{height:228px}.legend{gap:10px}.detail{display:block}.foot{padding-bottom:26px}
}
@media print{
body{background:white;-webkit-print-color-adjust:exact;print-color-adjust:exact}.wrap{width:98%}
#reset,#csv,details{display:none}.graph,.report-head,.focus{break-inside:avoid}
}
</style>
</head>
<body>
<header>
  <div class="wrap">
    <div><div class="eyebrow">Manufacturing analytics <i></i> 2025</div>
      <h1>Truck body cost variance</h1></div>
    <svg class="truck" viewBox="0 0 244 84" fill="none" stroke="#87ccca" stroke-width="1.4" stroke-linejoin="round" aria-hidden="true">
      <path d="M6 70h235M24 63h-9V14h145v49h-12m-24 0H56m-4 0H49m111-42h34l20 24 11 4v14h-14m-21 0h-30M15 54h145M171 26h20l14 17h-34zM165 22v32h18l6 5M174 48h7M213 54h12"/>
      <path opacity=".45" d="M15 5v7m0-4h145m0-3v7M9 14H2m3 0v40m-3 0h7M33 16v36m18-36v36m18-36v36m18-36v36m18-36v36m18-36v36m18-36v36M17 58h141"/>
      <g fill="#112d3a"><circle cx="38" cy="60" r="10"/><circle cx="133" cy="60" r="10"/><circle cx="200" cy="60" r="10"/></g>
      <g stroke-width="1.1"><circle cx="38" cy="60" r="4"/><circle cx="133" cy="60" r="4"/><circle cx="200" cy="60" r="4"/></g>
      <path opacity=".6" d="M38 73v7m0-3h162m0-4v7M35 80l6-6m156 6 6-6"/>
    </svg>
    <div class="disclosure"><strong>Synthetic data</strong>Two plants · US dollars</div>
  </div>
</header>
<main>
  <div class="controls"><div class="wrap filters">
    <label>Plant<select id="plant"><option value="">All plants</option></select></label>
    <label>Product<select id="product"><option value="">All products</option></select></label>
    <div class="switch"><span>Period</span>
      <div class="segments" id="quarter" role="group" aria-label="Period">
        <button data-q="0" aria-pressed="true">Full year</button>
        <button data-q="1" aria-pressed="false">Q1</button><button data-q="2" aria-pressed="false">Q2</button>
        <button data-q="3" aria-pressed="false">Q3</button><button data-q="4" aria-pressed="false">Q4</button>
      </div>
    </div>
    <button id="reset" disabled><svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.65" aria-hidden="true"><path d="M3 4v6h6M3 10a7 7 0 1 1 2 5"/></svg>Reset filters</button>
  </div></div>
  <noscript>Enable JavaScript to explore the report. All data is stored in this file.</noscript>
  <div class="wrap">
    <section class="metrics" id="metrics" aria-label="Key measures" aria-live="polite"></section>
    <section class="report" aria-label="Cost variance analysis">
      <div class="report-head">
        <p id="definition"></p>
        <div class="segments" role="group" aria-label="Chart measure" id="mode">
          <button aria-pressed="true" data-mode="usd">Dollars</button><button aria-pressed="false" data-mode="rate">% of quote</button>
        </div>
      </div>
      <div class="charts">
        <section class="graph">
          <h2>Monthly variance</h2>
          <div class="legend"><span style="--key:var(--hot)">Over quote</span><span style="--key:var(--teal)">Under quote</span></div>
          <div id="months" class="chart" role="group" aria-label="Monthly variance. Use arrow keys to inspect a month."></div>
          <p class="detail" id="monthDetail"></p>
        </section>
        <section class="graph">
          <h2>Variance by production stage</h2>
          <div class="legend"><span style="--key:var(--blue)">Materials</span><span style="--key:var(--teal)">Labor</span></div>
          <div id="stages" class="chart" role="group" aria-label="Stage variances. Use arrow keys to inspect a stage."></div>
          <p class="detail" id="stageDetail"></p>
        </section>
      </div>
      <div class="focus"><span class="smallcaps">Cost review</span><p id="focus"></p></div>
    </section>
    <details><summary>Monthly breakdown by stage</summary>
      <div class="scroll" tabindex="0" aria-label="Scrollable cost breakdown">
        <table><caption class="sr">Work orders appear in each stage. Do not sum counts across stages.</caption>
          <thead><tr><th>Month</th><th>Stage</th><th>Orders</th><th>Quote</th><th>Actual</th><th>Materials Δ</th><th>Labor Δ</th><th>Net Δ</th><th>Net Δ %</th><th>Rework hrs</th></tr></thead>
          <tbody id="body"></tbody>
        </table>
      </div>
    </details>
    <div class="foot"><span>Choose a month or stage to inspect its figures. Orders repeat across stages and count once in the totals.</span>
      <button id="csv">Download filtered CSV ↓</button></div>
  </div>
</main>
<script id="extract" type="application/json">__REPORT_DATA__</script>
<script>
"use strict";
const $ = id => document.getElementById(id);
const {stages,groups} = JSON.parse($('extract').textContent);
const months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const usd = new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0});
const count = x => Math.round(x).toLocaleString('en-US');
const sign = x => x > 0 ? '+' : x < 0 ? '−' : '';
const dollars = x => sign(x) + usd.format(Math.abs(x));
const pct = x => sign(x) + Math.abs(x).toFixed(1) + '%';
const tone = x => x > 0 ? 'over' : x < 0 ? 'under' : '';
const escapeHTML = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const labels = i => [...new Set(groups.map(g=>g[i]))].sort();
const dateLabel = key => months[Number(key.slice(5))-1];
const quarters = [...document.querySelectorAll('#quarter button')];
const modes = [...document.querySelectorAll('#mode button')];
let quarter=0, mode='usd', report, selectMonth, selectStage;

// Add in integer units first. The variance rate always uses the selected quote.
function sum(rows,stage) {
  const a = Array(7).fill(0);
  let orders = 0;
  for (const row of rows) {
    orders += row[3];
    const costs = stage === undefined ? row[4] : [row[4][stage]];
    for (const block of costs) block.forEach((x,i)=>a[i]+=x);
  }
  const [qm,am,ql,al,planned,actual,rework]=a;
  const quote=qm+ql, cost=am+al, net=cost-quote;
  const ratio=quote ? 100/quote : 0;
  return {orders, quote:quote/100, actual:cost/100, net:net/100, rate:net*ratio,
    materials:(am-qm)/100, labor:(al-ql)/100, mr:(am-qm)*ratio, lr:(al-ql)*ratio,
    rework:rework/10000, hours:actual/10000, planned:planned/10000};
}
function aggregate(plant,product,q) {
  const rows=groups.filter(([date,p,t])=>(!plant||p===plant)&&(!product||t===product)&&(!q||Math.ceil(Number(date.slice(5))/3)===q));
  const byMonth=[],breakdown=[];
  for(const date of [...new Set(rows.map(g=>g[0]))].sort()){
    const slice=rows.filter(g=>g[0]===date);
    byMonth.push({...sum(slice),label:dateLabel(date)});
    stages.forEach((name,i)=>breakdown.push({...sum(slice,i),label:name,date}));
  }
  const byStage=stages.map((label,i)=>({...sum(rows,i),label}));
  return {total:sum(rows),byStage,byMonth,breakdown};
}
function metric(label,value,note,style='') {
  return '<div class="metric"><div class="kicker">'+label+'</div><div class="value '+style+'">'+value+'</div><div class="note">'+note+'</div></div>';
}
function drawSummary(){
  const {total:t,breakdown}=report;
  const direction=t.net>0?'above quote':t.net<0?'below quote':'at quote';
  $('metrics').innerHTML=metric('Net variance',dollars(t.net),Math.abs(t.rate).toFixed(2)+'% '+direction,tone(t.net))+
    metric('Actual cost',usd.format(t.actual),usd.format(t.quote)+' quoted')+
    metric('Work orders',count(t.orders),dollars(t.net/t.orders)+' per order')+
    metric('Rework hours',count(t.rework),(100*t.rework/t.hours).toFixed(2)+'% of labor hours');
  const high=breakdown.reduce((a,b)=>a.net>b.net?a:b);
  const low=breakdown.reduce((a,b)=>a.net<b.net?a:b);
  const h=high.net>0?high:low;
  const driver=Math.abs(h.materials)>Math.abs(h.labor)?'materials':'labor';
  $('focus').innerHTML='<b>'+escapeHTML(h.label)+' in '+dateLabel(h.date)+'</b> had the largest monthly stage '+(h.net>0?'overrun':'saving')+
    ' at <b>'+dollars(h.net)+'</b>. The larger component was '+driver+' at '+dollars(h[driver])+'.';
  $('body').innerHTML=breakdown.map(r=>'<tr><td>'+r.date+'</td><td>'+escapeHTML(r.label)+'</td><td>'+r.orders+'</td><td>'+usd.format(r.quote)+
    '</td><td>'+usd.format(r.actual)+'</td><td>'+dollars(r.materials)+'</td><td>'+dollars(r.labor)+'</td><td class="'+tone(r.net)+'">'+dollars(r.net)+
    '</td><td>'+pct(r.rate)+'</td><td>'+r.rework.toFixed(1)+'</td></tr>').join('');
}
function val(row){return mode==='usd'?row.net:row.rate}
function display(x){return mode==='usd'?dollars(x):pct(x)}
function peak(rows){return rows.reduce((best,row,i)=>Math.abs(val(row))>Math.abs(val(rows[best]))?i:best,0)}
function scale(values,n){
  const low=Math.min(0,...values),high=Math.max(0,...values);
  const raw=(high-low||1)/n, p=Math.pow(10,Math.floor(Math.log10(raw)));
  const step=[1,2,2.5,5,10].find(v=>p*v>=raw)*p;
  const a=Math.floor(low/step),b=Math.ceil(high/step)||1;
  return {ticks:Array.from({length:b-a+1},(_,i)=>(a+i)*step),f:v=>(v/step-a)/(b-a)};
}
function tick(v){
  const unit=mode==='usd'?(Math.abs(v)>=1000?1000:1):1;
  return (v<0?'−':'')+(mode==='usd'?'$':'')+Number((Math.abs(v)/unit).toFixed(2))+(unit===1000?'k':mode==='rate'?'%':'');
}
function line(x,y,x2,y2,zero){
  return '<line x1="'+x+'" y1="'+y+'" x2="'+x2+'" y2="'+y2+'" class="'+(zero?'zero':'tick')+'"/>';
}
function text(x,y,t,anchor='middle',cls=''){
  return '<text class="'+cls+'" x="'+x+'" y="'+y+'" text-anchor="'+anchor+'">'+escapeHTML(t)+'</text>';
}
function rect(x,y,w,h,color){
  return '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="1.6" fill="var(--'+color+')"/>';
}
function install(id,rows,markup,areas,chosen,show){
  const host=$(id);
  host.innerHTML='<svg aria-hidden="true">'+markup+'</svg>'+areas.map((box,i)=>
    '<button style="left:'+box[0]+'px;top:'+box[1]+'px;width:'+box[2]+'px;height:'+box[3]+'px" aria-label="'+
    escapeHTML(rows[i].label+' '+dollars(rows[i].net)+' variance, '+pct(rows[i].rate))+'"></button>').join('');
  const btns=Array.from(host.querySelectorAll('button'));
  function activate(index){
    btns.forEach((b,i)=>{b.setAttribute('aria-pressed',String(i===index));b.tabIndex=i===index?0:-1});
    show(index);
  }
  btns.forEach((b,i)=>{
    b.onclick=()=>activate(i);
    b.onmouseenter=()=>show(i,false);
    b.onmouseleave=()=>show(btns.findIndex(key=>key.tabIndex===0),false);
    b.onkeydown=e=>{
      const p={ArrowLeft:i-1,ArrowUp:i-1,ArrowDown:i+1,ArrowRight:i+1,Home:0,End:rows.length-1}[e.key];
      if(p===undefined)return;
      e.preventDefault();
      const next=(p+rows.length)%rows.length;
      activate(next);btns[next].focus();
    };
  });
  activate(chosen);
}
function drawMonths(){
  const rows=report.byMonth, host=$('months');
  const w=host.clientWidth,h=host.clientHeight,x=48;
  const dx=(w-x)/rows.length,bw=Math.min(52,dx*.62);
  const axis=scale(rows.map(val),4), y=v=>15+(h-46)*(1-axis.f(v));
  let svg='',areas=[];
  for(const t of axis.ticks)svg+=line(x,y(t),w,y(t),!t)+text(x-7,y(t)+4,tick(t),'end');
  rows.forEach((r,i)=>{
    const center=x+(i+.5)*dx,v=val(r);
    svg+=rect(center-bw/2,Math.min(y(v),y(0)),bw,Math.max(1,Math.abs(y(v)-y(0))),v>=0?'hot':'teal');
    svg+=text(center,h-9,dx<25?r.label.slice(0,1):r.label);
    areas.push([x+i*dx+1,5,Math.max(dx-2,1),h-8]);
  });
  install('months',rows,svg,areas,selectMonth,(i,keep=true)=>{
    if(keep)selectMonth=i;
    const r=rows[i];
    $('monthDetail').innerHTML='<strong>'+r.label+' 2025 &nbsp; '+dollars(r.net)+'</strong><span>'+pct(r.rate)+' of quote · '+r.orders+' orders</span>';
  });
}
function drawStages(){
  const host=$('stages'),w=host.clientWidth,h=host.clientHeight;
  const rows=report.byStage,l=79,r=w-72,dy=(h-30)/rows.length;
  const parts=a=>mode==='usd'?[a.materials,a.labor]:[a.mr,a.lr];
  const axis=scale(rows.flatMap(parts),w<380?2:4), x=v=>l+(r-l)*axis.f(v);
  let svg='',areas=[];
  for(const t of axis.ticks)svg+=line(x(t),2,x(t),h-29,!t)+text(x(t),h-9,tick(t));
  rows.forEach((row,i)=>{
    const y=(i+.5)*dy;
    svg+=text(0,y+4,row.label,'start','row')+text(w-1,y+4,display(val(row)),'end','total');
    parts(row).forEach((v,j)=>svg+=rect(Math.min(x(0),x(v)),y+(j?1:-9),Math.max(.5,Math.abs(x(v)-x(0))),8,j?'teal':'blue'));
    areas.push([-3,i*dy+1,w+6,dy-2]);
  });
  install('stages',rows,svg,areas,selectStage,(i,keep=true)=>{
    if(keep)selectStage=i;
    const r=rows[i], p=parts(r);
    $('stageDetail').innerHTML='<strong>'+escapeHTML(r.label)+' &nbsp; '+display(val(r))+'</strong><span>Materials '+display(p[0])+' · Labor '+display(p[1])+'</span>';
  });
}
function drawCharts(){
  $('definition').innerHTML=mode==='usd'?'<strong>Variance</strong> = actual cost − quoted cost. Positive values are over budget.':
    '<strong>Variance rate</strong> = variance ÷ quote. Both stage components use the total stage quote.';
  drawMonths();drawStages();
}
function refresh(){
  report=aggregate($('plant').value,$('product').value,quarter);
  $('reset').disabled=!quarter&&!$('plant').value&&!$('product').value;
  quarters.forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.q===quarter)));
  modes.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===mode)));
  selectMonth=peak(report.byMonth);selectStage=peak(report.byStage);
  drawSummary();drawCharts();
}
function download(){
  const rows=[['month','plant_filter','product_filter','stage','distinct_orders','quoted_usd','actual_usd','materials_variance_usd','labor_variance_usd','net_variance_usd','variance_pct','planned_hours','actual_hours','rework_hours']];
  for(const r of report.breakdown)rows.push([r.date,$('plant').value||'All',$('product').value||'All',r.label,r.orders,
    ...[r.quote,r.actual,r.materials,r.labor,r.net].map(n=>n.toFixed(2)),...[r.rate,r.planned,r.hours,r.rework].map(n=>n.toFixed(4))]);
  const enc=v=>'"'+String(v).replace(/"/g,'""')+'"';
  const url=URL.createObjectURL(new Blob([rows.map(r=>r.map(enc).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
  const link=document.createElement('a');link.href=url;link.download='variance-by-month-and-stage.csv';
  document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
for(const [id,key] of [['plant',1],['product',2]]){
  labels(key).forEach(name=>$(id).add(new Option(name,name)));$(id).onchange=refresh;
}
quarters.forEach(b=>b.onclick=()=>{quarter=+b.dataset.q;refresh()});
modes.forEach(b=>b.onclick=()=>{mode=b.dataset.mode;refresh()});
$('reset').onclick=()=>{$('plant').value='';$('product').value='';quarter=0;refresh()};
$('csv').onclick=download;
refresh();
let resizeFrame;
window.addEventListener('resize',()=>{cancelAnimationFrame(resizeFrame);resizeFrame=requestAnimationFrame(drawCharts)});
</script>
</body>
</html>
"""

if __name__ == "__main__":
    build()

