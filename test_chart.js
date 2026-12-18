"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const core=require("./vera_chart/chart-core.js");
const b=(t,c=10)=>({time:t,open:10,high:Math.max(10,c),low:Math.min(10,c),close:c});

// A repeated snapshot is a no-op. A live candle and new candle use updates,
// while a correction to an older candle triggers a range-preserving replacement.
assert.equal(core.planUpdate([b(1),b(2)],[b(1),b(2)]).kind,"none");
assert.deepEqual(core.planUpdate([b(1),b(2)],[b(1),b(2,11)]),{kind:"incremental",bars:[b(2,11)]});
assert.deepEqual(core.planUpdate([b(1),b(2)],[b(1),b(2),b(3)]),{kind:"incremental",bars:[b(3)]});
assert.equal(core.planUpdate([b(1),b(2)],[b(1,11),b(2)]).kind,"replace");
assert.deepEqual(core.restoreRange({from:0,to:1},[b(1),b(2),b(3),b(4),b(5)],[b(2),b(3),b(4),b(5),b(6)]),{from:0,to:1});
const browser=new Map([[2,{bar:b(2,12),at:2000}]]);
assert.equal(core.mergeBars([b(1),b(2,11)],[],browser,1,1000).at(-1).close,12);
assert.equal(core.mergeBars([b(1),b(2,11)],[],browser,1,3000).at(-1).close,11);
assert.equal(core.mergeBars([b(1),b(2,11)],[],browser,2,1000).at(-1).close,11);
assert.equal(core.mergeBars([b(1)],[b(1),b(2,12)],new Map(),1,0).at(-1).close,12);

// Exercise the actual component script using a deterministic browser/chart
// mock. Repeated Streamlit render events must keep one mounted chart and stream.
const calls={charts:0,sets:0,updates:0,markers:0,range:0,ws:0};
const listeners={},elements=new Map(),messages=[];
let range={from:0,to:0},wsInstance;
const scale={
  setVisibleLogicalRange(r){range={...r};calls.range++},
  getVisibleLogicalRange(){return range},
  options(){return {barSpacing:12}},applyOptions(){},scrollToRealTime(){}
};
const series={setData(){calls.sets++},update(){calls.updates++},setMarkers(){calls.markers++}};
const library={CrosshairMode:{Normal:0},createChart(){
  calls.charts++;
  return {addCandlestickSeries(){return series},addLineSeries(){return {setData(){}}},removeSeries(){},timeScale(){return scale},applyOptions(){},resize(){}};
}};
const doc={
  getElementById(id){
    if(!elements.has(id))elements.set(id,{style:{},textContent:"",clientWidth:1000,clientHeight:720,appendChild(){},setAttribute(){}});
    return elements.get(id);
  },
  createElement(){return {style:{}}},head:{appendChild(){}}
};
const parent={postMessage(m){messages.push(m)}};
const win={parent,VeraChartCore:core,LightweightCharts:library,addEventListener(name,cb){listeners[name]=cb}};
class WS{
  constructor(){calls.ws++;wsInstance=this;this.readyState=0}
  send(){} close(){}
}
WS.OPEN=1;
const context={window:win,document:doc,LightweightCharts:library,WebSocket:WS,
  ResizeObserver:class{observe(){}disconnect(){}},setInterval(){return 1},clearInterval(){},setTimeout(){return 1},clearTimeout(){},
  console,Intl,Date,Map,Set,Number,Math,JSON};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,"vera_chart","chart.js"),"utf8"),context);
assert.equal(messages[0].type,"streamlit:componentReady");
const payload={data:[b(60),b(120)],confirmed:60,partial_at:0,markers:[],indicators:[],auto:true,kraken:true,biquote:false,symbol:"BTC/USD",minutes:1,label:"BTC/USD"};
const render=args=>listeners.message({source:parent,data:{type:"streamlit:render",args}});
render(payload);render(payload);
assert.equal(calls.charts,1);
assert.equal(calls.ws,1);
assert.equal(calls.sets,1);
assert.equal(calls.updates,0);
render({...payload,data:[b(60),b(120,11)]});
assert.equal(calls.updates,1);
assert.equal(calls.sets,1);
render({...payload,data:[b(60),b(120,11)],markers:[{time:120,shape:"arrowUp",position:"belowBar",color:"#22c55e",text:"CALL"}]});
assert.equal(calls.sets,1);
assert.equal(calls.markers,2); // initial [] and new signal
const before=calls.range;
wsInstance.onmessage({data:JSON.stringify({channel:"ohlc",data:[{symbol:"BTC/USD",interval:1,interval_begin:"1970-01-01T00:02:00Z",open:10,high:13,low:10,close:13}]})});
assert.equal(calls.updates,2);
render({...payload,data:[b(60),b(120,11)]});
assert.equal(calls.charts,1);
assert.equal(calls.ws,1);
assert.equal(calls.range,before);
assert.equal(doc.getElementById("price").textContent,"13");
console.log("Chart reconciliation, stable mounting, marker update and stream tests passed.");
