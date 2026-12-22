// Optional check of the demo data, no npm dependencies. Run: node tests/check_site.cjs
const fs = require("node:fs");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const path = require("node:path");
const read = file => fs.readFileSync(path.join(__dirname,"../docs",file),"utf8");
const ctx = vm.createContext({window:{}});
vm.runInContext(read("results/data.js"),ctx);
const {examples,methods,means} = ctx.window.STUDY;
const rows = read("results/trials.csv").trim().split(/\r?\n/).slice(1).map(line => line.split(","));
const outcomes = new Map(rows.map(row=>[row.slice(1,4).join("/"),row]));
let steps=0, averages=0;
for(const [name,d] of Object.entries(examples))for(const [method,list] of Object.entries(d.choices)){
  assert.ok(methods[method]);
  assert.equal(list.length,20);
  list.forEach(([id,gates],i)=>{
    const row=outcomes.get([name,method,i+1].join("/"));
    assert.equal(id,Number(row[4]));
    assert.equal(gates,Number(row[5]));
    assert.equal(d.optimum,Number(row[7]));
    assert.ok(d.gates>=gates);
    steps++;
  });
}
for(const [split,designs] of [["val",4],["test",9]]){
  for(const [method,curve] of Object.entries(means[split]))curve.forEach((value,i)=>{
    const part=rows.filter(r=>r[0]===split&&r[2]===method&&+r[3]===i+1);
    assert.equal(part.length,designs);
    assert.ok(Math.abs(value-part.reduce((s,r)=>s+Number(r[8]),0)/designs)<1e-10);
    averages++;
  });
}
console.log(steps+" selections and "+averages+" means match the CSV records.");
