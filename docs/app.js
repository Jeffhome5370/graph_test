"use strict";
const $ = id => document.getElementById(id);
const {examples,means,methods} = window.STUDY;
const designs = Object.keys(examples).filter(n=>examples[n].role==="test");
const fmt = n=>n.toLocaleString("en-US");
const pct = n=>n.toFixed(4)+"%";
const label = m=>methods[m].label;
const GREEN="#1a8917", INK="#191919", GREY="#c9c9c9";

// Tooltip shared by both kinds of chart.
function tip(event,text){
  const el=$("tip");
  el.textContent=text;
  const x=Math.min(event.clientX+14,innerWidth-el.offsetWidth-10);
  el.style.cssText=`left:${x}px;top:${event.clientY-50}px;opacity:1`;
}
const hideTip = ()=>{$("tip").style.opacity=0};

// ---- 01 demo ----
const icons = {
  gates:'<path d="M12 8h14a18 18 0 0 1 0 36H12zM2 18h10M2 34h10M44 26h7"/>',
  goal:'<circle cx="26" cy="26" r="21"/><circle cx="26" cy="26" r="11"/><circle cx="26" cy="26" r="2"/>',
  path:'<circle cx="7" cy="42" r="5"/><circle cx="26" cy="26" r="5"/><circle cx="45" cy="10" r="5"/><path d="M11 38l11-9M30 23l11-9"/>'
};
function plot(id,method,b){
  const d=examples[$("design").value], all=d.choices[method];
  const best=Math.min(...all.slice(0,b).map(r=>r[1])), first=all.findIndex(r=>r[1]===best);
  // Both sides share one scale per circuit, so heights compare directly.
  const shown=["leftMethod","rightMethod"].flatMap(k=>d.choices[$(k).value].map(r=>r[1]));
  const max=Math.max(1,...shown.map(y=>y-d.optimum)), base=310;
  const Y=y=>base-250*(y-d.optimum)/max, w=440/20, top=Y(best), diff=best-d.optimum;
  let svg=all.slice(0,b).map(([,y],i)=>{
    const h=Math.max(base-Y(y),3);
    return `<rect data-i="${i}" x="${i*w+2}" y="${base-h}" width="${w-4}" height="${h}" rx="3" fill="${i===first?GREEN:GREY}"/>`;
  }).join("");
  svg+=`<path d="M0 ${base}H440" stroke="${INK}" stroke-width="2"/>
    <path d="M0 ${top}H440" stroke="${GREEN}" stroke-width="3" ${diff?"":'opacity="0"'}/>
    <text x="0" y="${base+28}" font-size="19" fill="${INK}">最佳值 ${fmt(d.optimum)}</text>
    <text x="440" y="${base+28}" font-size="19" fill="${GREEN}" font-weight="700" text-anchor="end">${diff?"↕ 多 "+fmt(diff)+" 閘":"✓ 找到最佳值"}</text>`;
  $(id).innerHTML=`<svg viewBox="0 0 440 345" role="img" aria-label="${label(method)}，試 ${b} 條，最少 ${best} 個 AND 閘，比最佳值多 ${diff} 個">${svg}</svg>`;
  $(id).querySelectorAll("rect").forEach(el=>{
    const i=+el.dataset.i, [recipe,y]=all[i];
    el.onmousemove=el.onclick=e=>tip(e,`第 ${i+1} 條　流程 #${recipe}　${fmt(y)} 閘`);
    el.onmouseleave=hideTip;
  });
  $(id+"Score").innerHTML=`<b>${fmt(best)}</b><strong>${diff?"+"+(100*diff/d.optimum).toFixed(3)+"%":"0%"}</strong>`;
}
function replay(){
  const d=examples[$("design").value], b=+$("budget").value;
  $("b").textContent=b;
  $("facts").innerHTML=[["gates","原始 AND 閘數",fmt(d.gates)],["goal","最佳值",fmt(d.optimum)],["path","最長路徑",d.depth+" 條邊"]]
    .map(([icon,name,value])=>`<div><svg viewBox="0 0 52 52" aria-hidden="true">${icons[icon]}</svg><span>${name}</span><b>${value}</b></div>`).join("");
  plot("left",$("leftMethod").value,b);
  plot("right",$("rightMethod").value,b);
}
designs.forEach(n=>$("design").append(new Option(n,n)));
for(const id of ["leftMethod","rightMethod"]){
  Object.keys(methods).filter(m=>["full","remove","baseline"].includes(methods[m].group)&&m!=="random")
    .forEach(m=>$(id).append(new Option(label(m),m)));
}
$("design").value="jpeg";
$("leftMethod").value="full";
$("rightMethod").value="no_graph";
let timer;
function stop(){clearInterval(timer);timer=null;$("play").textContent="▶ 播放"}
$("play").onclick=()=>{
  if(timer)return stop();
  const end=10;
  $("budget").value=1;
  replay();
  $("play").textContent="❚❚ 暫停";
  timer=setInterval(()=>{$("budget").stepUp();replay();if(+$("budget").value>=end)stop()},700);
};
["design","leftMethod","rightMethod","budget"].forEach(id=>$(id).oninput=()=>{stop();replay()});

// ---- Illustrations ----
// 150 dots stand for the 1,500 recipes. Ten are picked.
{
  const picked=new Set([8,21,37,52,66,79,94,108,121,139]);
  $("dots").innerHTML=Array.from({length:150},(_,i)=>{
    const on=picked.has(i);
    return `<circle cx="${368+(i%15)*16}" cy="${48+Math.floor(i/15)*16}" r="${on?7:4}" fill="${on?GREEN:GREY}"/>`;
  }).join("");
  const rows=["023434","023104"];
  $("icon2").innerHTML=rows.map((r,y)=>[...r].map((c,i)=>{
    const same=c===rows[1-y][i];
    return `<rect x="${12+i*30}" y="${22+y*48}" width="26" height="38" rx="3" fill="${same?GREEN:"#fff"}" stroke="${same?GREEN:GREY}" stroke-width="3"/>`;
  }).join("")).join("");
}
// The real subgraph of jpeg around its longest path: each source is drawn once.
{
  const nodes=new Map(), edges=[];
  (function walk([id,,depth,,children]){
    if(nodes.has(id))return;
    nodes.set(id,{depth});
    children.forEach(([inv,child])=>{edges.push([child[0],id,inv]);walk(child)});
  })(examples.jpeg.cone);
  const depths=[...new Set([...nodes.values()].map(n=>n.depth))].sort((a,b)=>a-b);
  depths.forEach((depth,x)=>{
    const column=[...nodes.values()].filter(n=>n.depth===depth);
    column.forEach((n,i)=>{n.x=45+x*(670/(depths.length-1));n.y=column.length>1?60+i*180:[190,110,190,110,60,190,150,150][x]??150});
  });
  const longest=new Set();
  let at=examples.jpeg.cone[0];
  for(let from;(from=edges.filter(e=>e[1]===at).sort((a,b)=>nodes.get(b[0]).depth-nodes.get(a[0]).depth)[0]);at=from[0])longest.add(from);
  $("cone").innerHTML=`<svg viewBox="0 0 760 300" role="img" aria-label="jpeg 的局部電路圖，數字為深度，綠線為最長路徑">
    ${edges.map(e=>{const a=nodes.get(e[0]),z=nodes.get(e[1]),on=longest.has(e);
      return `<path d="M${a.x} ${a.y}L${z.x} ${z.y}" stroke="${on?GREEN:GREY}" stroke-width="${on?6:3}"/>`}).join("")}
    ${[...nodes].map(([id,n])=>{const on=[...longest].some(e=>e[0]===id||e[1]===id);
      return `<circle cx="${n.x}" cy="${n.y}" r="25" fill="${on?GREEN:"#fff"}" stroke="${on?GREEN:INK}" stroke-width="3"/><text x="${n.x}" y="${n.y+7}" font-size="20" font-weight="700" text-anchor="middle" fill="${on?"#fff":INK}">${n.depth}</text>`}).join("")}<text x="20" y="285" font-size="20" fill="#555">訊號方向 →</text></svg>`;
}

// ---- 03 results ----
const lines = [["random","#8a8a8a","7 7"],["rank","#2a78d6",""],["size_rank","#eb6834",""],
               ["graph_rank","#4a3aa7",""],["unsigned_rank","#eda100","3 6"],["full",GREEN,""]];
{
  const X=i=>62+900*i/19, Y=v=>390-300*v;
  let svg=[0,.4,.8,1.2].map(v=>`<path d="M62 ${Y(v)}H962" stroke="#e3e3e3"/><text x="50" y="${Y(v)+7}" text-anchor="end">${v}%</text>`).join("");
  svg+=[1,5,10,15,20].map(b=>`<text x="${X(b-1)}" y="424" text-anchor="middle">${b}</text>`).join("")+'<text x="512" y="460" text-anchor="middle">試幾條流程</text>';
  svg+='<path id="cross" stroke="#191919" opacity="0"/>';
  for(const [m,color,dash] of lines){
    svg+=`<polyline points="${means.test[m].map((v,i)=>X(i)+","+Y(v)).join(" ")}" fill="none" stroke="${color}" stroke-width="${m==="full"?6:3}" stroke-dasharray="${dash}" stroke-linejoin="round"/>`;
  }
  $("legend").innerHTML=lines.slice().reverse().map(([m,color,dash])=>`<span><svg viewBox="0 0 34 10"><path d="M0 5H34" stroke="${color}" stroke-width="${m==="full"?6:3}" stroke-dasharray="${dash}"/></svg>${m==="full"?`<b>${label(m)}</b>`:label(m)}</span>`).join("");
  $("chart").innerHTML=`<svg viewBox="0 0 980 470" font-size="19" fill="#555" role="img" aria-label="九個測試電路的平均距離最佳解百分比，隨試的流程數下降">${svg}</svg>`;
  const el=$("chart").firstChild;
  el.onmousemove=e=>{
    const box=el.getBoundingClientRect(), i=Math.max(0,Math.min(19,Math.round(((e.clientX-box.left)*980/box.width-62)*19/900)));
    $("cross").setAttribute("d",`M${X(i)} 30V390`);
    $("cross").setAttribute("opacity",.4);
    tip(e,"");
    $("tip").innerHTML=`<b>試 ${i+1} 條</b><br>`+lines.slice().reverse().map(([m])=>`${label(m)}　${pct(means.test[m][i])}`).join("<br>");
    $("tip").style.left=Math.min(e.clientX+18,innerWidth-$("tip").offsetWidth-10)+"px";
  };
  el.onmouseleave=()=>{hideTip();$("cross").setAttribute("opacity",0)};
}
function table(id,head,keys,cells){
  const at=(s,m)=>means[s][m][9], low=s=>Math.min(...keys.map(m=>at(s,m)));
  const num=(s,m)=>`<td class="num ${at(s,m)===low(s)?"best":""}">${pct(at(s,m))}</td>`;
  $(id).innerHTML=`<thead><tr>${head}<th class="num">驗證</th><th class="num">測試</th></tr></thead><tbody>`+
    keys.map(m=>`<tr class="${m==="full"?"ours":""}">${cells(m)}${num("val",m)}${num("test",m)}</tr>`).join("")+"</tbody>";
}
const parts=[["no_graph","電路<br>加權"],["no_emphasis","前段<br>強調"],["no_neighbor","流程<br>近鄰"],["no_cover","互補<br>選擇"]];
table("ablation",parts.map(p=>`<th>${p[1]}</th>`).join(""),["no_graph","no_emphasis","no_neighbor","no_cover","full"],
  m=>parts.map(([key,name])=>key===m?`<td class="no" aria-label="沒有${name.replace("<br>","")}">✗</td>`:'<td class="yes" aria-label="有">✓</td>').join(""));
table("baseline","<th>方法</th>",["random","rank","size_rank","graph_rank","unsigned_rank","full"],m=>`<td>${label(m)}</td>`);

// ---- 04 failures: how many more gates than the optimum ----
{
  const over=(n,m)=>Math.min(...examples[n].choices[m].slice(0,10).map(r=>r[1]))-examples[n].optimum;
  const bars=(n,other)=>{
    const values=[["full",over(n,"full")],[other,over(n,other)]], max=Math.max(...values.map(v=>v[1]));
    return `<svg viewBox="0 0 440 130" role="img" aria-label="${values.map(([m,v])=>label(m)+"多 "+v+" 閘").join("，")}">`+values.map(([m,v],i)=>
      `<text x="0" y="${22+i*66}" font-size="19" fill="#555">${label(m)}</text><rect x="0" y="${32+i*66}" width="${Math.max(300*v/max,4)}" height="22" rx="3" fill="${i?GREEN:INK}"/><text x="${Math.max(300*v/max,4)+12}" y="${50+i*66}" font-size="21" font-weight="700" fill="${INK}">${v?"多 "+v+" 閘":"命中最佳值"}</text>`).join("")+"</svg>";
  };
  $("cases").innerHTML=[["aes_secworks","no_graph","最佳流程排在第 13 條，十條內沒試到。"],["tinyRocket","rank","最佳流程平均名次第一，卻沒有被挑中。"]]
    .map(([n,m,text])=>`<div><h3>${n}</h3>${bars(n,m)}<p>${text}</p></div>`).join("");
}
replay();
