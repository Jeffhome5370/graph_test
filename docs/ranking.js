"use strict";
// Reconstruct the decisions using only training ranks and the graph weights.
// Integer half-ranks preserve ties, e.g. ranks 2 and 3 share rank 2.5.
function rankRecipes(halfRanks, references, complementary, limit=20) {
  const ranks=references.map(([, , name])=>halfRanks[name]);
  const count=ranks[0].length;
  const best=Array(references.length).fill(1);
  const mean=new Float64Array(count);
  const gain=new Float64Array(count);
  const order=Array.from({length:count},(_,i)=>i);
  const selected=new Set(), steps=[];
  for(let d=0;d<ranks.length;d++){
    const w=references[d][3];
    for(let i=0;i<count;i++) mean[i]+=w*(ranks[d][i]/(2*count));
  }
  order.sort((a,b)=>mean[a]-mean[b]||a-b);
  while(steps.length<limit){
    let id=order[steps.length];
    if(complementary){
      gain.fill(0);
      for(let d=0;d<ranks.length;d++){
        const w=references[d][3];
        for(let i=0;i<count;i++)gain[i]+=w*Math.max(0,best[d]-ranks[d][i]/(2*count));
      }
      let high=-1;
      for(const i of order)if(!selected.has(i)&&gain[i]>high){
        high=gain[i];
        id=i;
      }
    }
    const changes=references.map(([, , name,w],d)=>{
      const before=best[d], r=ranks[d][id]/(2*count);
      best[d]=Math.min(r,before);
      return {name,w,before,r,delta:w*(before-best[d])};
    }).sort((a,b)=>b.delta-a.delta);
    steps.push({id,score:mean[id],gain:gain[id],changes,complementary});
    selected.add(id);
  }
  return steps;
}
