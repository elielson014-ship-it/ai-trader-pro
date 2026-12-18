/* Pure data reconciliation: never synthesize a candle or overwrite a newer
   live sample with an older snapshot. Confirmed provider bars win. */
(function (root) {
  const same = (a,b) => !!a && !!b && ["time","open","high","low","close"].every(k=>a[k]===b[k]);
  const valid = b => !!b && Number.isFinite(b.time) && ["open","high","low","close"].every(k=>Number.isFinite(b[k])&&b[k]>0) &&
    b.high>=Math.max(b.open,b.close) && b.low<=Math.min(b.open,b.close);
  function mergeBars(server, previous, browser, confirmed, partialAt) {
    const out = new Map();
    // Previous samples still waiting for an official closed bar remain visible.
    for(const b of previous) if(valid(b)&&b.time>confirmed) out.set(b.time,b);
    for(const b of server) if(valid(b)) out.set(b.time,b);
    for(const [t,entry] of browser) {
      const b=entry.bar;
      if(t<=confirmed || !valid(b)) continue;
      const seed=out.get(t);
      if(!seed) {out.set(t,b);continue;}
      const serverHasBar=server.some(x=>x.time===t);
      const close=serverHasBar && partialAt>entry.at ? seed.close:b.close;
      out.set(t,{time:t,open:seed.open,high:Math.max(seed.high,b.high),low:Math.min(seed.low,b.low),close});
    }
    return [...out.values()].sort((a,b)=>a.time-b.time).slice(-500);
  }
  function planUpdate(oldBars,newBars) {
    if(oldBars.length===newBars.length && oldBars.every((b,i)=>same(b,newBars[i]))) return {kind:"none",bars:[]};
    if(oldBars.length && newBars.length>=oldBars.length &&
       oldBars.slice(0,-1).every((b,i)=>same(b,newBars[i])) &&
       oldBars[oldBars.length-1].time===newBars[oldBars.length-1].time) {
      const start=same(oldBars[oldBars.length-1],newBars[oldBars.length-1])?oldBars.length:oldBars.length-1;
      return {kind:"incremental",bars:newBars.slice(start)};
    }
    return {kind:"replace",bars:newBars};
  }
  function restoreRange(range,oldBars,newBars) {
    if(!range||!oldBars.length||!newBars.length)return null;
    // Keep the latest bar visible for a user already following it. Otherwise
    // anchor the same historical candle and maintain the existing zoom span.
    const follow=range.to>=oldBars.length-2;
    if(follow){
      const shift=newBars.length-oldBars.length;
      return {from:range.from+shift,to:range.to+shift};
    }
    const idx=Math.max(0,Math.min(oldBars.length-1,Math.floor(range.from)));
    const time=oldBars[idx].time;
    const target=newBars.findIndex(b=>b.time>=time);
    const shift=(target<0?newBars.length-1:target)-idx;
    return {from:range.from+shift,to:range.to+shift};
  }
  const api={valid,same,mergeBars,planUpdate,restoreRange};
  if(typeof module!=="undefined"&&module.exports) module.exports=api;
  else root.VeraChartCore=api;
})(typeof globalThis!=="undefined"?globalThis:this);
