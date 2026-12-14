"use strict";
const $ = id => document.getElementById(id);
const {examples,weights,curves,random} = window.STUDY;
const names = {cover:"圖加權互補",plain_cover:"等權互補",graph:"圖加權排序",global:"等權排序",
               size:"僅規模排序",unsigned:"無反相排序",random:"隨機期望"};
const designs = Object.keys(examples).filter(n=>examples[n].role==="test");
const fmt = n=>n.toLocaleString("en-US");
const pct = n=>n.toFixed(4)+"%";
const best = (d,m,b)=>Math.min(...d.choices[m].slice(0,b).map(r=>r[1]));
const gap = (d,m,b)=>100*(best(d,m,b)-d.optimum)/d.optimum;
const options = (id,list)=>list.forEach(key=>$(id).add(new Option(names[key]||key,key)));
options("design",designs);
options("methodChoice",Object.keys(names).filter(k=>k!=="random"));
options("compare",["plain_cover","graph","global","size","unsigned"]);
options("limit",Array.from({length:20},(_,i)=>i+1));
$("limit").value=10;

// A real three-hop cone, unfolded so that shared sources retain their original ID.
function schematic(name,root){
  let paths="",nodes="";
  function draw([id,type,depth,out,children],level,y){
    const x=505-150*level;
    children.forEach(([inv,child],i)=>{
      const cy=y+(i?1:-1)*96/(2**level), stop=y+(i?1:-1)*9;
      const color=inv?"#ffc082":"#92edc0";
      paths+=`<path d="M${x-132} ${cy} H${x-94} Q${x-80} ${cy} ${x-80} ${cy+(i?-14:14)} V${stop+(i?10:-10)} Q${x-80} ${stop} ${x-70} ${stop} H${x-16}" stroke="${color}" fill="none" stroke-width="2"/>`;
      if(inv)paths+=`<circle cx="${x-24}" cy="${stop}" r="5" fill="#102825" stroke="${color}" stroke-width="2"/>`;
      draw(child,level+1,cy);
    });
    const label=`#${id}　${["輸入","輸出","AND"][type]}　深度 ${depth}　扇出 ${out}`;
    nodes+=`<g tabindex="0" role="button" aria-label="${label}" transform="translate(${x} ${y})">
      <circle r="18" fill="${level?"#163b34":"#a6f3c4"}" stroke="#a6f3c4" stroke-width="1.6"/>
      <text y="6" text-anchor="middle" fill="${level?"white":"#102825"}" font-size="18">${type===0?"IN":"∧"}</text>
      <text x="${level===3?-24:23}" text-anchor="${level===3?"end":"start"}" y="${level===3||!level?5:-8}" font-size="13" fill="#d0e9db">${id}</text></g>`;
  }
  draw(root,0,198);
  $("cone").innerHTML=`<svg viewBox="-15 0 600 396" aria-label="訊號從左至右，橘線小圈表示反相">${paths+nodes}</svg>`;
  $("coneName").textContent=name+"　訊號由左至右";
  const all=$("cone").querySelectorAll("g");
  all.forEach(el=>{
    const show=()=>{$("nodeInfo").textContent=el.getAttribute("aria-label")};
    el.onfocus=el.onmouseenter=el.onclick=show;
    el.onkeydown=e=>{if(["Enter"," "].includes(e.key)){e.preventDefault();show()}};
  });
  all[all.length-1].onclick();
}

const cache=new Map();
function explain(step,i){
  const d=step.changes[0];
  const proportion=x=>(100*x).toFixed(3)+"%";
  let message="訓練集加權平均名次比例為 "+proportion(step.score)+"，依比例由低到高排第 "+(i+1)+"。";
  if(step.complementary){
    message="互補增益為 "+step.gain.toFixed(6)+"。";
    if(step.gain>0){
      message+="貢獻最大的是 "+d.name+"（權重 "+proportion(d.w)+"），其最佳名次比例由 "+
        proportion(d.before)+" 降至 "+proportion(d.r)+"。";
      if(i===0)message+="第一步的起始比例設為 100%。";
    }else message+="其餘流程都無法再提升訓練集表現，改以加權平均名次破同分。";
  }
  $("reason").textContent=message+"瀏覽器只用 14 個訓練電路的名次及權重重算，結果與 Python 清單相符。";
}

function replay(){
  const n=$("design").value,m=$("methodChoice").value,b=+$("budget").value;
  const ref=weights.filter(r=>r[0]===n&&r[1]===m);
  const key=n+"/"+m;
  if(!cache.has(key))cache.set(key,rankRecipes(window.STUDY.halfRanks,ref,m.endsWith("cover")));
  const plan=cache.get(key);
  const d=examples[n],f=d.features,rows=d.choices[m].slice(0,b),low=best(d,m,b);
  if(plan.some((step,i)=>step.id!==d.choices[m][i][0])){
    $("reason").textContent="重算結果與紀錄不符，請確認資料版本。";
    throw new Error("Ranking mismatch: "+key);
  }
  $("b").textContent=b+" / 20";
  $("step").disabled=b===20;
  $("score").innerHTML=[["目前最佳 AND",fmt(low)],["全庫最低",fmt(d.optimum)],["相對差距",pct(gap(d,m,b))]]
    .map(([label,value])=>`<div>${label}<span class="value">${value}</span></div>`).join("");
  const max=Math.max(1,...rows.map(r=>r[1]-d.optimum));
  $("steps").innerHTML=rows.map(([id,y],i)=>`<button class="${y===low?"best":""}" title="#${id} · ${fmt(y)} AND" aria-label="第 ${i+1} 次，${y} 個閘"><span style="height:${6+128*(y-d.optimum)/max}px"></span>${i+1}</button>`).join("");
  const buttons=[...$("steps").children];
  buttons.forEach((el,i)=>el.onclick=()=>{
    buttons.forEach(item=>item.setAttribute("aria-pressed",item===el));
    const [id,y,seq]=rows[i];
    explain(plan[i],i);
    $("ops").innerHTML=`第 ${i+1} 次　<strong>#${id}</strong>　${fmt(y)} 個 AND 閘<code>${seq.join(" ")}</code><div class="muted">上列為 20 步操作碼（0 至 6），由左至右執行。</div>`;
  });
  buttons[b-1].onclick();
  $("circuit").textContent=n+" 的初始圖";
  $("features").innerHTML=[["頂點",fmt(f.nodes)],["邊",fmt(f.edges)],["最長路徑",f.depth+" 條邊"],["分支 AND 比例",(100*f.branch_share).toFixed(2)+"%"],["反相邊比例",(100*f.inversion_share).toFixed(2)+"%"]]
      .map(([k,v])=>`<dt>${k}</dt><dd>${v}</dd>`).join("");
  ref.sort((a,b)=>b[3]-a[3]);
  $("weights").innerHTML=ref[0][3]===ref.at(-1)[3]?"14 個訓練電路各占 1/14":ref.slice(0,3).map(r=>`<div class="weight" style="--w:${100*r[3]/ref[0][3]}%"><span>${r[2]}</span>${(100*r[3]).toFixed(2)}%</div>`).join("");
  schematic(n,d.cone);
}
function choose(n,b){
  $("design").value=n;
  $("budget").value=b;
  $("methodChoice").value="cover";
  replay();
}
["design","methodChoice","budget"].forEach(id=>$(id).oninput=replay);
$("step").onclick=()=>{$("budget").stepUp();replay()};
document.querySelectorAll("[data-case]").forEach(el=>el.onclick=()=>{
  choose(el.dataset.case,el.dataset.case==="aes_xcrypt"?8:10);
  location.hash="demo";
  $("demo").scrollIntoView();
});

function chart(){
  const colors={random:"#687875",graph:"#bc5227",plain_cover:"#6551ae",cover:"#00735a"};
  const X=i=>60+520*i/19,Y=v=>292-212*v;
  let svg="";
  for(const v of [0,.3,.6,.9,1.2]){
    svg+=`<path d="M60 ${Y(v)}H580" stroke="#ccd8d1"/><text x="50" y="${Y(v)+5}" text-anchor="end">${v}%</text>`;
  }
  for(const b of [1,5,10,15,20]){
    svg+=`<text x="${X(b-1)}" y="318" text-anchor="middle">${b}</text>`;
  }
  svg+='<text x="320" y="349" text-anchor="middle">查詢次數</text>';
  for(const [m,c] of Object.entries(colors)){
    svg+=`<polyline points="${curves[m].map((v,i)=>X(i)+","+Y(v)).join(" ")}" fill="none" stroke="${c}" stroke-width="3.5" stroke-dasharray="${m==="random"?"7 6":"none"}"/>`;
    svg+=curves[m].map((v,i)=>`<circle cx="${X(i)}" cy="${Y(v)}" r="3" fill="${c}"><title>${names[m]}，${i+1} 次，${pct(v)}</title></circle>`).join("");
    $("legend").innerHTML+=`<span><i style="background:${c}"></i>${names[m]}</span>`;
  }
  $("chart").innerHTML=`<svg role="img" aria-label="各方法隨查詢次數增加的平均差距，完整數值見指標彙總 CSV" viewBox="0 0 610 365" fill="#314d46">${svg}</svg>`;
  const val=Object.keys(examples).filter(n=>examples[n].role==="val");
  $("summary").innerHTML=Object.keys(names).map(m=>{
    const mean=val.reduce((s,n)=>s+(m==="random"?random[n][9]:gap(examples[n],m,10)),0)/val.length;
    return `<tr class="${m==="cover"?"highlight":""}"><td>${names[m]}</td><td>${pct(mean)}</td><td>${pct(curves[m][9])}</td></tr>`;
  }).join("");
}
function compare(){
  const m=$("compare").value,b=+$("limit").value;
  $("base").textContent=names[m];
  let wins=0,losses=0;
  $("byDesign").innerHTML=designs.map(n=>{
    const d=examples[n],a=best(d,m,b),z=best(d,"cover",b),delta=z-a;
    wins+=delta<0;losses+=delta>0;
    return `<tr><td><button class="inline">${n}</button></td><td>${fmt(d.optimum)}</td><td>${fmt(a)}</td><td>${fmt(z)}</td><td class="${delta<0?"good":delta>0?"bad":""}">${delta>0?"+":""}${delta}</td><td>${pct(gap(d,"cover",b))}</td></tr>`;
  }).join("");
  $("byDesign").querySelectorAll("button").forEach(btn=>btn.onclick=()=>{choose(btn.textContent,b);location.hash="demo"});
  $("tally").textContent=`圖加權互補法在 ${b} 次查詢下，對${names[m]}為 ${wins} 勝、${designs.length-wins-losses} 平、${losses} 負。`;
}
$("compare").onchange=$("limit").onchange=compare;
choose("aes_xcrypt",10);
chart();
compare();
