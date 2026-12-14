// Optional cross-language check, no npm dependencies. Run: node tests/check_site.cjs
const fs = require("node:fs");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const path = require("node:path");
const read = file => fs.readFileSync(path.join(__dirname,"../docs",file),"utf8");
const ctx = vm.createContext({window:{}});
for (const file of ["study/data.js","ranking.js"]) vm.runInContext(read(file),ctx);
const {halfRanks,examples,weights,curves} = ctx.window.STUDY;
const rows = read("study/trials.csv").trim().split(/\r?\n/).slice(1).map(line => line.split(","));
const outcomes = new Map(rows.map(row=>[row.slice(1,4).join("/"),row]));
let count=0;
for(const [name,d] of Object.entries(examples)){
  for(const [method,records] of Object.entries(d.choices)){
    const ref = weights.filter(([n,m])=>n===name && m===method);
    const list = ctx.rankRecipes(halfRanks,ref,method.endsWith("cover"));
    assert.equal(list.length,20);
    for(const [i,step] of list.entries()){
      const key=[name,method,i+1].join("/");
      assert.equal(step.id,records[i][0],key);
      assert.equal(step.id,Number(outcomes.get(key)[4]),key);
      assert.equal(records[i][1],Number(outcomes.get(key)[5]),key);
      assert.equal(records[i][2].length,20);
      count++;
    }
  }
}
for(const [method,curve] of Object.entries(curves)){
  curve.forEach((value,i)=>{
    const part=rows.filter(r=>r[0]==="test"&&r[2]===method&&+r[3]===i+1);
    assert.equal(part.length,9);
    assert.ok(Math.abs(value-part.reduce((s,r)=>s+Number(r[8]),0)/9)<1e-10);
  });
}
console.log(count+" selection steps and 140 test means match the CSV records.");
