/* Streamlit v1 component: a stable DOM and chart instance, updated by
   component arguments rather than replacing an HTML iframe on every quote. */
(function(){
"use strict";
const core=window.VeraChartCore;
const send=(type,extra={})=>window.parent.postMessage({isStreamlitMessage:true,type,...extra},"*");
let active=null;
function mount(args){
  if(!Array.isArray(args.data)||!args.data.length)return null;
  document.getElementById("instrument").textContent=args.label;
  document.getElementById("feed-label").textContent=args.auto?"Velas reais recebidas":"Atualização manual";
  if(!window.LightweightCharts||!core){
    document.getElementById("clock").textContent="Biblioteca do gráfico indisponível.";
    return null;
  }
  const period=args.minutes*60;
  const root=document.getElementById("chart");
  const chart=LightweightCharts.createChart(root,{width:root.clientWidth,height:root.clientHeight,
    layout:{background:{type:"solid",color:"#0c0914"},textColor:"#a8b8cb"},
    grid:{vertLines:{color:"#291b39"},horzLines:{color:"#142236"}},
    rightPriceScale:{borderColor:"#253449",scaleMargins:{top:0.12,bottom:0.12}},
    timeScale:{borderColor:"#253449",timeVisible:true,secondsVisible:false,rightOffset:5},
    crosshair:{mode:LightweightCharts.CrosshairMode.Normal},
    handleScroll:{mouseWheel:true,pressedMouseMove:true},handleScale:{mouseWheel:true,pinch:true}});
  const candles=chart.addCandlestickSeries({upColor:"#22c55e",downColor:"#ef4444",borderUpColor:"#22c55e",borderDownColor:"#ef4444",wickUpColor:"#22c55e",wickDownColor:"#ef4444",priceLineVisible:true});
  const indicators=new Map(),browser=new Map();
  let displayed=[],confirmed=-Infinity,markerJSON="",last=null;
  function draw(next){
    if(!next.length)return;
    const plan=core.planUpdate(displayed,next);
    if(plan.kind==="none")return;
    if(plan.kind==="incremental"){
      for(const b of plan.bars)candles.update(b);
    }else{
      const range=displayed.length?chart.timeScale().getVisibleLogicalRange():null;
      const restored=core.restoreRange(range,displayed,next);
      candles.setData(next);
      if(restored)chart.timeScale().setVisibleLogicalRange(restored);
      else chart.timeScale().setVisibleLogicalRange({from:Math.max(0,next.length-48),to:next.length+4});
    }
    displayed=next;
    last=next[next.length-1];
    document.getElementById("price").textContent=last.close.toLocaleString("en-US",{maximumFractionDigits:8});
  }
  function acceptBrowser(bar){
    if(!core.valid(bar)||bar.time<=confirmed||!last||bar.time<last.time)return false;
    browser.set(bar.time,{bar,at:Date.now()});
    const next=displayed.slice();
    if(bar.time===last.time)next[next.length-1]=bar;else next.push(bar);
    draw(next.slice(-500));
    return true;
  }
  function apply(nextArgs){
    if(!Array.isArray(nextArgs.data)||!nextArgs.data.length)return;
    // A subsequent stale response cannot roll back confirmed history.
    if(!Number.isFinite(nextArgs.confirmed)||nextArgs.confirmed<confirmed)return;
    confirmed=nextArgs.confirmed;
    for(const t of browser.keys())if(t<=confirmed)browser.delete(t);
    draw(core.mergeBars(nextArgs.data,displayed,browser,confirmed,nextArgs.partial_at||0));
    const wanted=new Set();
    for(const line of nextArgs.indicators||[]){
      wanted.add(line.name);
      let entry=indicators.get(line.name);
      if(!entry){
        entry={series:chart.addLineSeries({color:line.color,lineWidth:1,priceLineVisible:false,lastValueVisible:false,title:line.name,crosshairMarkerVisible:false}),json:""};
        indicators.set(line.name,entry);
      }
      const json=JSON.stringify(line.data);
      if(entry.json!==json){entry.series.setData(line.data);entry.json=json;}
    }
    for(const [name,entry] of indicators)if(!wanted.has(name)){chart.removeSeries(entry.series);indicators.delete(name);}
    const times=new Set(displayed.map(b=>b.time));
    const marks=(nextArgs.markers||[]).filter(m=>times.has(m.time));
    const json=JSON.stringify(marks);
    if(json!==markerJSON){candles.setMarkers(marks);markerJSON=json;}
  }
  apply(args);
  if(!last)return null;
  document.getElementById("zoomIn").onclick=()=>chart.timeScale().applyOptions({barSpacing:Math.min(55,chart.timeScale().options().barSpacing*1.3)});
  document.getElementById("zoomOut").onclick=()=>chart.timeScale().applyOptions({barSpacing:Math.max(3,chart.timeScale().options().barSpacing/1.3)});
  document.getElementById("reset").onclick=()=>chart.timeScale().scrollToRealTime();
  const crosshairButton=document.getElementById("crosshair");
  let crosshairVisible=true;
  crosshairButton.onclick=()=>{
    crosshairVisible=!crosshairVisible;
    chart.applyOptions({crosshair:{vertLine:{visible:crosshairVisible,labelVisible:crosshairVisible},horzLine:{visible:crosshairVisible,labelVisible:crosshairVisible}}});
    crosshairButton.setAttribute("aria-pressed",String(crosshairVisible));
  };
  function clockTick(){
    const now=new Date(),sec=Math.max(0,last.time+period-Math.floor(now.getTime()/1000));
    const fmt=n=>String(n).padStart(2,"0");
    const rem=fmt(Math.floor(sec/60))+":"+fmt(sec%60);
    document.getElementById("remaining").textContent=rem;
    document.getElementById("clock").textContent=!args.auto?"Pausado · atualização manual":sec>0?"Tempo da vela · "+rem:"Aguardando nova vela";
    document.getElementById("time").textContent=new Intl.DateTimeFormat("pt-BR",{timeZone:"America/Sao_Paulo",hour:"2-digit",minute:"2-digit",second:"2-digit",hour12:false}).format(now);
  }
  clockTick(); const clockTimer=args.auto?setInterval(clockTick,1000):null;
 if(args.biquote){
   const status=document.createElement('span');
   status.style.cssText='font-size:11px;color:#f0c77a';
   document.getElementById('top').appendChild(status);
   let connection=null,disposed=false,lastTickAt=0,lastStreamTickAt=0,retryTimer=null,retryMs=2000;
   const sym=args.symbol.replace('/','');
   const script=document.createElement('script');
   script.src='https://cdnjs.cloudflare.com/ajax/libs/microsoft-signalr/8.0.7/signalr.min.js';
   script.onload=async()=>{
     if(disposed||!window.signalR)return;
     connection=new signalR.HubConnectionBuilder().withUrl('https://biquote.io/hubs/tick').withAutomaticReconnect().build();
     connection.on('ReceiveTick',tick=>{
       if(!tick||String(tick.symbol).toUpperCase()!==sym)return;
       const price=Number(tick.mid);
       const ts=Date.parse(tick.timestamp);
       if(!Number.isFinite(price)||price<=0||!Number.isFinite(ts)||ts>Date.now()+30000||Date.now()-ts>15000)return;
       const t=Math.floor(ts/1000/period)*period;
       if(t<last.time)return;
       const bar=t===last.time?{time:t,open:last.open,high:Math.max(last.high,price),low:Math.min(last.low,price),close:price}:{time:t,open:price,high:price,low:price,close:price};
       try{if(!acceptBrowser(bar))return;lastTickAt=Date.now();lastStreamTickAt=lastTickAt;retryMs=2000;document.getElementById('price').textContent=price.toLocaleString('en-US',{maximumFractionDigits:8});status.textContent='● biquote ao vivo';status.style.color='#26c998'}catch(e){}
     });
     function scheduleReconnect(){
       if(disposed||retryTimer!==null)return;
       retryTimer=setTimeout(()=>{retryTimer=null;startConnection()},retryMs);
       retryMs=Math.min(30000,retryMs*2);
     }
     async function startConnection(){
       if(disposed||connection.state!=='Disconnected')return;
       try{
         await connection.start();
         if(disposed){await connection.stop();return;}
         await connection.invoke('Subscribe',[sym]);
         if(Date.now()-lastTickAt>15000)status.textContent='Conectado · aguardando preços';
       }catch(e){
         if(connection.state!=='Disconnected')await connection.stop().catch(()=>{});
         scheduleReconnect();
       }
     }
     connection.onreconnecting(()=>{if(Date.now()-lastTickAt>6000){status.textContent='Reconectando biquote…';status.style.color='#f0c77a'}});
     connection.onreconnected(async()=>{try{await connection.invoke('Subscribe',[sym])}catch(e){await connection.stop().catch(()=>{});scheduleReconnect()}});
     connection.onclose(()=>scheduleReconnect());
     await startConnection();
   };
   script.onerror=()=>{status.textContent='SignalR indisponível · consultando REST'};
   document.head.appendChild(script);
   // Independent REST fallback when SignalR negotiation is blocked by the browser.
   // Only render provider-confirmed fresh quotes, never extrapolated candles.
   let restBusy=false;
   async function pollQuote(){
     if(disposed||restBusy||(lastStreamTickAt&&Date.now()-lastStreamTickAt<12000))return;
     restBusy=true;
     const controller=new AbortController();
     const timeout=setTimeout(()=>controller.abort(),4500);
     try{
       const response=await fetch('https://biquote.io/api/'+encodeURIComponent(sym)+'?allowStale=false',{cache:'no-store',signal:controller.signal});
       if(!response.ok)throw Error('HTTP '+response.status);
       const tick=await response.json();
       const price=Number(tick.mid),ts=Date.parse(tick.timestamp);
       const age=Date.now()-ts;
       if(tick.marketState!=='open'||tick.stale===true||!Number.isFinite(ts)||age< -30000||age>15000||!Number.isFinite(price)||price<=0){
         if(!lastTickAt||Date.now()-lastTickAt>20000){status.textContent='Sem cotação recente · mercado fechado ou atrasado';status.style.color='#f0c77a';}
         return;
       }
       const t=Math.floor(ts/1000/period)*period;
       if(t<last.time)return;
       const bar=t===last.time?{time:t,open:last.open,high:Math.max(last.high,price),low:Math.min(last.low,price),close:price}:{time:t,open:price,high:price,low:price,close:price};
       if(!acceptBrowser(bar))return;lastTickAt=Date.now();
       document.getElementById('price').textContent=price.toLocaleString('en-US',{maximumFractionDigits:8});
       status.textContent='● biquote REST · preço recente';status.style.color='#26c998';
     }catch(e){
       if(!lastTickAt||Date.now()-lastTickAt>20000){status.textContent='biquote sem transmissão · '+String(e.message||'falha de rede').slice(0,48);status.style.color='#f0c77a';}
     }finally{clearTimeout(timeout);restBusy=false}
   }
   setInterval(pollQuote,4000);
   setTimeout(pollQuote,100);
   setInterval(()=>{if(!disposed&&lastTickAt&&Date.now()-lastTickAt>20000){status.textContent='Sem preços recentes · aguardando';status.style.color='#f0c77a'}},3000);
   window.addEventListener('pagehide',()=>{disposed=true;if(retryTimer!==null)clearTimeout(retryTimer);if(connection)connection.stop().catch(()=>{})});
 }
 // Kraken public OHLC WebSocket updates candles in-place, without Streamlit reruns.
 if(args.kraken){
   const status=document.createElement('span');
   status.style.cssText='font-size:11px;color:#f0c77a';
   document.getElementById('top').appendChild(status);
   let ws=null, retry=0, disposed=false,lastMessageAt=0,lastQuoteAt=0,reconnectTimer=null;
   function connect(){
     if(disposed)return;
     status.textContent='Conectando Kraken…';
     ws=new WebSocket('wss://ws.kraken.com/v2');
     ws.onopen=()=>{lastMessageAt=Date.now();status.textContent='Conectado · aguardando preços';ws.send(JSON.stringify({method:'subscribe',params:{channel:'ohlc',symbol:[args.symbol],interval:args.minutes,snapshot:true}}));};
     ws.onmessage=event=>{
       lastMessageAt=Date.now();
       let msg;try{msg=JSON.parse(event.data)}catch(e){return}
       if(msg.method==='subscribe'&&msg.success===false){status.textContent='Fluxo indisponível para este período';return}
       if(msg.channel!=='ohlc'||!Array.isArray(msg.data))return;
       for(const row of msg.data){
         if(row.symbol!==args.symbol||Number(row.interval)!==args.minutes)continue;
         const t=Math.floor(Date.parse(row.interval_begin)/1000);
         const o=Number(row.open),h=Number(row.high),l=Number(row.low),c=Number(row.close);
         if(!Number.isFinite(t)||![o,h,l,c].every(v=>Number.isFinite(v)&&v>0)||h<Math.max(o,c)||l>Math.min(o,c))continue;
         const bar={time:t,open:o,high:h,low:l,close:c};
         // Ignore updates older than the most recently rendered candle.
         if(t<last.time)continue;
         try{if(!acceptBrowser(bar))continue;lastQuoteAt=Date.now();retry=0;document.getElementById('price').textContent=c.toLocaleString('en-US',{maximumFractionDigits:8});status.textContent='● Kraken ao vivo';status.style.color='#26c998'}catch(e){}
       }
     };
     ws.onerror=()=>{status.textContent='Conexão instável'};
     ws.onclose=()=>{
       status.textContent='Reconectando Kraken…';
       if(!disposed&&reconnectTimer===null)reconnectTimer=setTimeout(()=>{reconnectTimer=null;connect()},Math.min(30000,2000*2**Math.min(retry++,4)));
     };
   }
   connect();
   setInterval(()=>{
     if(disposed)return;
     if(ws&&ws.readyState===WebSocket.OPEN&&lastMessageAt&&Date.now()-lastMessageAt>40000)ws.close();
     else if(ws&&ws.readyState===WebSocket.OPEN&&lastQuoteAt&&Date.now()-lastQuoteAt>15000){
       status.textContent='Conectado · aguardando nova cotação';status.style.color='#f0c77a';
     }
   },5000);
   // Keep the graph mounted across ordinary Streamlit refresh cycles.
   // Price movements come from the exchange stream; never animate fake candles.
   window.addEventListener('pagehide',()=>{disposed=true;if(reconnectTimer!==null)clearTimeout(reconnectTimer);if(ws)ws.close()});
 }
  const observer=new ResizeObserver(()=>chart.resize(root.clientWidth,root.clientHeight));
  observer.observe(root);
  window.addEventListener("pagehide",()=>{if(clockTimer!==null)clearInterval(clockTimer);observer.disconnect()});
  return {apply};
}
// The persistent chart receives data from a lightweight sibling component.
// That sibling may redraw; this iframe never belongs to a scheduled fragment.
let channel=null,channelName=null,receiver=null,revoked=false;
function applyPayload(args){
  if(!args||revoked)return;
  if(active)active.apply(args);else {active=mount(args);if(active)send("streamlit:setFrameHeight",{height:720});}
}
function receive(args){
  if(typeof args.channel!=="string"||!args.channel)return;
  if(channelName===args.channel&&channel)return;
  if(channel)channel.close();
  channelName=args.channel;
  receiver={symbol:args.symbol,minutes:Number(args.minutes)};
  document.getElementById("instrument").textContent=args.label||args.symbol;
  document.getElementById("clock").textContent="Aguardando velas da fonte…";
  if(typeof BroadcastChannel!=="function"){
    document.getElementById("clock").textContent="Navegador sem atualização protegida do gráfico";
    return;
  }
  channel=new BroadcastChannel("vera-chart-"+channelName);
  channel.onmessage=event=>{
    const msg=event.data;
    if(!msg||msg.kind!=="snapshot"||!msg.payload)return;
    const next=msg.payload;
    if(next.revoked===true){
      revoked=true;
      // Stop the current feed and hide all prior data if the monitor
      // reports revoked access. A new authorized page can mount afresh.
      window.dispatchEvent(new Event("pagehide"));
      document.getElementById("terminal").style.visibility="hidden";
      const warning=document.createElement("div");
      warning.style.cssText="position:absolute;inset:0;display:grid;place-items:center;color:#f5edff;background:#0c0914";
      warning.textContent="Acesso ao monitor indisponível. Reabra a página.";
      document.body.appendChild(warning);
      return;
    }
    if(next.symbol!==receiver.symbol||Number(next.minutes)!==receiver.minutes)return;
    applyPayload(next);
  };
  channel.postMessage({kind:"request"});
}
window.addEventListener("pagehide",()=>{if(channel)channel.close();channel=null});
window.addEventListener("message",event=>{
  if(event.source!==window.parent||event.data?.type!=="streamlit:render")return;
  const args=event.data.args;
  if(!args)return;
  if(args.mode==="receive"){receive(args);return;}
  applyPayload(args);
});
send("streamlit:componentReady",{apiVersion:1});
send("streamlit:setFrameHeight",{height:720});
})();
