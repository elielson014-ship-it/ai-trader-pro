"""Server-side, read-only WebSocket quotes. No credentials in the browser.
Only current observed candles are exposed; never promote partials to history.
"""
import json
import math
import threading
import time
from dataclasses import dataclass

import pandas as pd
from websockets.sync.client import connect

from market import KRAKEN, OHLC

KRAKEN_URL = "wss://ws.kraken.com/v2"
TWELVE_URL = "wss://ws.twelvedata.com/v1/quotes/price"
TWELVE_TRIAL = frozenset({"EUR/USD"})  # verified Forex trial symbol, no paid upgrade
PERIODS = {1, 5, 15, 60}
IDLE_SECONDS = 35
FRESH_SECONDS = 15


def utcnow():
    return pd.Timestamp.now(tz="UTC")


@dataclass(frozen=True)
class LiveBar:
    symbol: str
    minutes: int
    opening: pd.Timestamp
    open: float
    high: float
    low: float
    close: float
    received_at: pd.Timestamp
    event_at: pd.Timestamp | None
    sampled: bool = False

    def frame(self):
        return pd.DataFrame([{"datetime": self.opening,
                              **{name: getattr(self, name) for name in OHLC}}])

    def current(self, now):
        age = (now - self.received_at).total_seconds()
        return (self.opening <= now < self.opening + pd.Timedelta(minutes=self.minutes)
                and 0 <= age <= FRESH_SECONDS
                and (self.event_at is None or 0 <= (now-self.event_at).total_seconds() <= FRESH_SECONDS))


def parse_kraken(message, received):
    """OHLC channel provides actual OHLC of the traded interval."""
    if not isinstance(message, dict) or message.get("channel") != "ohlc":
        return []
    out=[]
    data=message.get("data")
    if not isinstance(data,list): return out
    for row in data:
        try:
            symbol=row["symbol"]
            minutes=int(row["interval"])
            opening=pd.Timestamp(row["interval_begin"])
            if opening.tzinfo is None: continue
            opening=opening.tz_convert("UTC")
            values=[float(row[k]) for k in OHLC]
            o,h,l,c=values
            if symbol not in KRAKEN or minutes not in PERIODS or not all(math.isfinite(v) and v>0 for v in values): continue
            if h < max(o,c) or l > min(o,c) or l>h: continue
            bar=LiveBar(symbol,minutes,opening,o,h,l,c,received,None)
            if bar.current(received): out.append(bar)
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
            continue
    return out


def parse_twelve_tick(message, received):
    if not isinstance(message, dict) or message.get("event")!="price": return None
    try:
        symbol=message["symbol"]
        price=float(message["price"])
        tick=pd.Timestamp(int(message["timestamp"]),unit="s",tz="UTC")
        if symbol not in TWELVE_TRIAL or not math.isfinite(price) or price<=0: return None
        if not 0<=(received-tick).total_seconds()<=FRESH_SECONDS: return None
        return symbol,price,tick
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def observe_tick(previous,symbol,minutes,price,event_at,received_at):
    """Aggregate only received ticks. Opening isn't exchange-certified if
    listening started mid-bar; never pass this OHLC into technical history."""
    opening=event_at.floor(f"{minutes}min")
    if previous is not None:
        if previous.event_at is not None and event_at < previous.event_at:
            return previous
        if previous.opening==opening:
            return LiveBar(symbol,minutes,opening,previous.open,max(previous.high,price),
                           min(previous.low,price),price,received_at,event_at,True)
    return LiveBar(symbol,minutes,opening,price,price,price,price,received_at,event_at,True)


class LiveFeed:
    """One shared connection per source, dynamically subscribed to active
    charts. Demand expires automatically when pages close or auto is off.
    Worker exceptions don't expose keys or cause application failures.
    """
    def __init__(self,source,key=""):
        self.source=source
        self.key=key
        self.lock=threading.RLock()
        self.demand={}
        self.bars={}
        self.rejected=set()
        self.worker=None
        self.state="connecting"
        self.connected=False

    def supported(self,symbol,minutes):
        return minutes in PERIODS and (
            symbol in KRAKEN if self.source=="Kraken" else bool(self.key) and symbol in TWELVE_TRIAL)

    def read(self,symbol,minutes):
        """Return immutable observation and state; never block rendering."""
        if not self.supported(symbol,minutes): return None,"indisponível no plano de teste"
        k=(symbol,minutes)
        with self.lock:
            self.demand[k]=time.monotonic()
            if self.worker is None or not self.worker.is_alive():
                self.state="connecting"
                self.worker=threading.Thread(target=self._run,daemon=True,name=f"vera-{self.source}-stream")
                self.worker.start()
            bar=self.bars.get(k)
            if self.connected and bar is not None and bar.current(utcnow()):
                return bar,"ativo"
            if k in self.rejected: return None,"símbolo não autorizado"
            if self.connected: return None,"aguardando dado recente"
            return None,"conectando" if self.state=="connecting" else "reconectando"

    def _wanted(self):
        now=time.monotonic()
        with self.lock:
            self.demand={k:v for k,v in self.demand.items() if now-v<=IDLE_SECONDS}
            for k in tuple(self.bars):
                if k not in self.demand: self.bars.pop(k,None)
            self.rejected.intersection_update(self.demand)
            return set(self.demand)

    def _send_changes(self,ws,active,wanted):
        if self.source=="Kraken":
            for action,keys in (("unsubscribe",active-wanted),("subscribe",wanted-active)):
                for minutes in PERIODS:
                    symbols=sorted(s for s,m in keys if m==minutes)
                    if symbols:
                        params={"channel":"ohlc","symbol":symbols,"interval":minutes}
                        if action=="subscribe": params["snapshot"]=True
                        ws.send(json.dumps({"method":action,"params":params}))
        else:
            old={s for s,_ in active}; new={s for s,_ in wanted}
            for action,symbols in (("unsubscribe",old-new),("subscribe",new-old)):
                if symbols:
                    ws.send(json.dumps({"action":action,"params":{"symbols":",".join(sorted(symbols))}}))

    def _process(self,raw,wanted):
        try: message=json.loads(raw)
        except (ValueError,TypeError): return
        if not isinstance(message,dict): return
        received=utcnow()
        with self.lock:
            if self.source=="Kraken":
                if message.get("method")=="subscribe" and message.get("success") is False:
                    result=message.get("result") or {}
                    if isinstance(result,dict):
                        k=(result.get("symbol"),result.get("interval"))
                        if k in wanted: self.rejected.add(k)
                for bar in parse_kraken(message,received):
                    k=(bar.symbol,bar.minutes)
                    if k in wanted: self.bars[k]=bar
            else:
                if message.get("event") in ("subscribe-status","error"):
                    if str(message.get("status","")).lower()=="error" and not message.get("success"):
                        self.rejected.update(wanted)
                    failed=message.get("fails") or []
                    for name in failed:
                        symbol=name.get("symbol") if isinstance(name,dict) else name
                        self.rejected.update(k for k in wanted if k[0]==symbol)
                tick=parse_twelve_tick(message,received)
                if tick:
                    symbol,price,timestamp=tick
                    for k in wanted:
                        if k[0]==symbol:
                            self.bars[k]=observe_tick(self.bars.get(k),symbol,k[1],price,timestamp,received)

    def _run(self):
        delay=3
        try:
            while self._wanted():
                try:
                    url=KRAKEN_URL if self.source=="Kraken" else TWELVE_URL
                    kwargs={} if self.source=="Kraken" else {"additional_headers":{"X-TD-APIKEY":self.key}}
                    with connect(url,open_timeout=5,close_timeout=1,ping_interval=20,ping_timeout=10,**kwargs) as ws:
                        with self.lock:
                            self.connected=True
                            self.bars.clear()
                            self.rejected.clear()
                            self.state="connected"
                        active=set()
                        heartbeat=time.monotonic()
                        while (wanted:=self._wanted()):
                            if wanted!=active:
                                self._send_changes(ws,active,wanted)
                                active=wanted
                            if self.source!="Kraken" and time.monotonic()-heartbeat>=10:
                                ws.send('{"action":"heartbeat"}')
                                heartbeat=time.monotonic()
                            try: self._process(ws.recv(timeout=.7), wanted)
                            except TimeoutError: pass
                            else: delay=3
                except Exception:
                    # Never print the URL, payload, or authentication headers.
                    with self.lock:
                        self.connected=False
                        self.state="retry"
                        self.bars.clear()
                    until=time.monotonic()+delay
                    while time.monotonic()<until and self._wanted():
                        time.sleep(.5)
                    delay=min(30,delay*2)
                finally:
                    with self.lock:
                        self.connected=False
                        self.bars.clear()
        finally:
            with self.lock:
                self.worker=None
                self.connected=False
                self.bars.clear()
