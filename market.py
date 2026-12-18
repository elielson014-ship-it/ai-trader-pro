"""Market data adapters and educational technical analysis."""
import json
import re
import urllib.request
import urllib.parse
import urllib.error
import numpy as np
import pandas as pd
from alerting import MIN_CONFLUENCE, TOTAL_CONFLUENCES

CATALOG = {
    # Reserva para falhas de rede; não representa cobertura confirmada do plano.
    "Forex": [
        "EUR/USD", "GBP/USD", "USD/JPY", "USD/CHF", "AUD/USD", "USD/CAD", "NZD/USD",
        "EUR/GBP", "EUR/JPY", "GBP/JPY", "EUR/CHF", "EUR/AUD", "EUR/CAD", "EUR/NZD",
        "GBP/CHF", "GBP/AUD", "GBP/CAD", "GBP/NZD", "AUD/JPY", "AUD/CHF", "AUD/CAD",
        "AUD/NZD", "CAD/JPY", "CAD/CHF", "CHF/JPY", "NZD/JPY", "NZD/CHF", "NZD/CAD",
        "USD/BRL", "EUR/BRL", "GBP/BRL", "USD/MXN", "EUR/MXN", "USD/CLP", "USD/COP",
        "USD/ARS", "USD/PEN", "USD/ZAR", "EUR/ZAR", "GBP/ZAR", "USD/TRY", "EUR/TRY",
        "GBP/TRY", "USD/SEK", "EUR/SEK", "USD/NOK", "EUR/NOK", "USD/DKK", "EUR/DKK",
        "USD/PLN", "EUR/PLN", "USD/CZK", "EUR/CZK", "USD/HUF", "EUR/HUF", "USD/SGD",
        "EUR/SGD", "GBP/SGD", "USD/HKD", "USD/CNH", "USD/CNY", "USD/INR", "USD/THB",
        "USD/IDR", "USD/KRW", "USD/TWD", "USD/PHP", "USD/MYR", "USD/AED", "USD/SAR",
        "USD/ILS", "USD/EGP", "USD/RON", "EUR/RON", "USD/ISK", "EUR/ISK",
    ],
    "Criptomoedas": ["BTC/USD", "ETH/USD", "SOL/USD", "XRP/USD", "ADA/USD", "DOGE/USD"],
    "Ações (EUA)": ["AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META", "NFLX", "AMD", "JPM"],
    "Ouro": ["XAU/USD"],
    "Petróleo": ["WTI/USD", "XBR/USD"],
}
KRAKEN = {"BTC/USD": "XBTUSD", "ETH/USD": "ETHUSD", "SOL/USD": "SOLUSD", "XRP/USD": "XRPUSD", "ADA/USD": "ADAUSD", "DOGE/USD": "DOGEUSD"}
INTERVALS = {"1 minuto": 1, "5 minutos": 5, "15 minutos": 15, "1 hora": 60}
OHLC = ["open", "high", "low", "close"]

class ProviderRateLimit(ValueError):
    """A provider has rejected a request due to its own quota."""


def get_json(url, params):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"User-Agent": "AI-Trader-Pro/2.0", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise ProviderRateLimit("Limite de consultas atingido; tente novamente mais tarde.") from None
        if exc.code in (401, 403):
            raise ValueError("A fonte recusou o acesso. Confira a chave e as permissões do plano.") from None
        raise ValueError("Fonte indisponível (HTTP " + str(exc.code) + ").") from None
    except Exception:
        raise ValueError("Não foi possível consultar a fonte de cotações.") from None

def parse_forex_catalog(payload):
    """Validate and deduplicate provider records; never invent missing pairs."""
    if isinstance(payload, dict) and str(payload.get("code")) == "429":
        raise ProviderRateLimit("Limite de consultas do catálogo atingido.")
    if not isinstance(payload, dict) or payload.get("status") == "error":
        raise ValueError("Catálogo Forex indisponível na fonte.")
    records = payload.get("data")
    if not isinstance(records, list):
        raise ValueError("Resposta inesperada do catálogo Forex.")
    pairs = {}
    for row in records:
        if not isinstance(row, dict):
            continue
        symbol = str(row.get("symbol", "")).strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{2,8}/[A-Z0-9]{2,8}", symbol):
            continue
        if symbol not in pairs:
            pairs[symbol] = {
                "symbol": symbol,
                "group": str(row.get("currency_group") or "Não informado"),
                "base": str(row.get("currency_base") or ""),
                "quote": str(row.get("currency_quote") or ""),
            }
    if not pairs:
        raise ValueError("O fornecedor não retornou pares Forex válidos.")
    preferred = [p for p in CATALOG["Forex"] if p in pairs]
    order = preferred + sorted(set(pairs) - set(preferred))
    return [pairs[p] for p in order]

def fetch_forex_catalog(api_key):
    # The reference endpoint lists physical currency pairs, independently of
    # entitlement to time-series data for each instrument.
    params = {"format": "JSON"}
    if api_key:
        params["apikey"] = api_key
    return parse_forex_catalog(get_json("https://api.twelvedata.com/forex_pairs", params))

def normalize(raw, require_time=False):
    if not isinstance(raw, pd.DataFrame):
        raise ValueError("Tabela de velas inválida.")
    d = raw.copy()
    d.columns = [str(c).strip().lower() for c in d.columns]
    if d.columns.duplicated().any():
        raise ValueError("Colunas duplicadas no histórico de velas.")
    missing = [c for c in OHLC if c not in d.columns]
    if missing:
        raise ValueError("Colunas ausentes: " + ", ".join(missing))
    for c in OHLC:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.replace([np.inf, -np.inf], np.nan).dropna(subset=OHLC)
    d = d[(d.low <= d[["open", "close"]].min(axis=1)) & (d.high >= d[["open", "close"]].max(axis=1)) & (d.high >= d.low)]
    time_col = next((c for c in ["datetime", "timestamp", "time", "date"] if c in d.columns), None)
    if time_col:
        vals = d[time_col]
        if pd.api.types.is_numeric_dtype(vals):
            unit = "ms" if vals.abs().median() > 1e11 else "s"
            d["datetime"] = pd.to_datetime(vals, unit=unit, utc=True, errors="coerce")
        else:
            d["datetime"] = pd.to_datetime(vals, utc=True, errors="coerce", format="mixed")
        if d["datetime"].notna().all():
            d = d.sort_values("datetime").drop_duplicates("datetime", keep="last")
        else:
            # A supplied but invalid timestamp must not silently become an ordered, undated CSV.
            raise ValueError("Horários inválidos no histórico de velas.")
    elif require_time:
        raise ValueError("A fonte não retornou horários.")
    return d.reset_index(drop=True)

def candles_from_kraken(payload):
    if not isinstance(payload, dict):
        raise ValueError("Resposta inesperada da Kraken.")
    if payload.get("error"):
        raise ValueError("Kraken não retornou o ativo solicitado.")
    result = payload.get("result", {})
    if not isinstance(result, dict):
        raise ValueError("Resposta inesperada da Kraken.")
    data = next((v for k,v in result.items() if k != "last" and isinstance(v, list)), [])
    if not data:
        raise ValueError("Sem velas nesta fonte.")
    if any(not isinstance(row,(list,tuple)) or len(row)!=8 for row in data):
        raise ValueError("Formato de velas inesperado da Kraken.")
    df = pd.DataFrame(data, columns=["timestamp","open","high","low","close","vwap","volume","count"])
    return normalize(df, True)

def candles_from_twelve(payload):
    if not isinstance(payload, dict):
        raise ValueError("Resposta inesperada da Twelve Data.")
    if payload.get("status") == "error" or not payload.get("values"):
        code = payload.get("code")
        if str(code) == "429":
            raise ProviderRateLimit("Limite do plano atingido. Aguarde a renovação da cota.")
        if str(code) in ("401", "403"):
            raise ValueError("Chave inválida ou ativo não incluído no plano contratado.")
        raise ValueError("Ativo indisponível na fonte ou no seu plano.")
    if not isinstance(payload["values"],list) or any(not isinstance(row,dict) for row in payload["values"]):
        raise ValueError("Formato de velas inesperado da Twelve Data.")
    return normalize(pd.DataFrame(payload["values"]), True)

def candles_from_biquote(payload):
    """Parse the provider's newest-first OHLC envelope; no fabricated bars."""
    if not isinstance(payload, dict) or not isinstance(payload.get("bars"), list):
        raise ValueError("Resposta de velas biquote inválida.")
    records=[]
    for bar in payload["bars"]:
        if not isinstance(bar,dict): continue
        try:
            records.append({"datetime":bar["openTime"],
                            **{name:float(bar[name]) for name in OHLC},
                            "is_open":bar.get("isOpen") if isinstance(bar.get("isOpen"),bool) else None})
        except (KeyError,TypeError,ValueError): continue
    if not records: raise ValueError("Sem velas disponíveis na biquote para este ativo.")
    df=pd.DataFrame(records)
    # Keep the current provider candle separate from the closed history.
    flags=df["is_open"]
    opened=set(pd.to_datetime(df.loc[flags==True,"datetime"],utc=True,errors="coerce",format="mixed").dropna())
    confirmed=set(pd.to_datetime(df.loc[flags==False,"datetime"],utc=True,errors="coerce",format="mixed").dropna())
    normalized=normalize(df.drop(columns=["is_open"]),True)
    normalized.attrs["biquote_open_times"]=opened
    normalized.attrs["biquote_closed_times"]=confirmed
    return normalized.tail(150)


def fetch_market(symbol, minutes, source, api_key=""):
    if source == "biquote":
        if not re.fullmatch(r"[A-Z]{3}/[A-Z]{3}",symbol):
            raise ValueError("A fonte biquote neste modo aceita apenas pares Forex.")
        interval={1:"1m",5:"5m",15:"15m",60:"1h"}.get(minutes)
        if not interval: raise ValueError("Período indisponível na biquote.")
        return candles_from_biquote(get_json("https://biquote.io/api/"+symbol.replace("/","")+"/ohlc",{"interval":interval,"limit":150}))
    if source == "Kraken":
        if symbol not in KRAKEN:
            raise ValueError("Kraken disponível somente para os pares de criptomoedas listados.")
        return candles_from_kraken(get_json("https://api.kraken.com/0/public/OHLC", {"pair": KRAKEN[symbol], "interval": minutes})).tail(150)
    if not api_key:
        raise ValueError("Configure TWELVE_DATA_API_KEY nos Secrets do Streamlit.")
    interval = "1h" if minutes == 60 else str(minutes)+"min"
    params = {"symbol": symbol, "interval": interval, "outputsize": 150, "timezone": "UTC", "apikey": api_key}
    return candles_from_twelve(get_json("https://api.twelvedata.com/time_series", params))

def closed_candles(df, minutes, now=None):
    now = pd.Timestamp.now(tz="UTC") if now is None else now
    return df[df.datetime + pd.Timedelta(minutes=minutes) <= now].copy()

def forming_candle(df, minutes, observed_at, now=None):
    """Return only an actual provider bar that was incomplete when observed
    AND still belongs to the current interval. Never promote it to history."""
    now = pd.Timestamp.now(tz="UTC") if now is None else now
    if df is None or df.empty or observed_at is None or observed_at > now:
        return None
    step = pd.Timedelta(minutes=minutes)
    starts = df.datetime
    current = df[(starts <= observed_at) & (observed_at < starts + step)
                 & (starts <= now) & (now < starts + step)]
    return current.tail(1).copy() if not current.empty else None

def market_snapshot(df, minutes, requested_at, last_is_forming=False):
    """Freeze closed bars at request start, retain the forming bar separately."""
    closed_input=df.iloc[:-1] if last_is_forming else df
    forming_input=df
    if "biquote_closed_times" in df.attrs:
        # The provider explicitly identifies closed/open bars. Do not drop a
        # confirmed final candle just because the next candle isn't present yet.
        confirmed=df.attrs["biquote_closed_times"]
        opened=df.attrs["biquote_open_times"]
        # Do not discard the final bar by position: provider flags and the
        # interval end timestamp determine whether it is closed.
        closed_input=df[~df.datetime.isin(opened)]
        forming_input=df[~df.datetime.isin(confirmed)]
    return {"closed": closed_candles(closed_input, minutes, requested_at),
            "forming": forming_candle(forming_input, minutes, requested_at, requested_at),
            "observed_at": requested_at}

def parse_twelve_quote(payload, minutes, observed_at):
    """Validate genuine interval OHLC; don't invent ticks or use daily OHLC."""
    if not isinstance(payload, dict):
        raise ValueError("Resposta de cotação inválida.")
    if str(payload.get("code")) == "429":
        raise ProviderRateLimit("Limite do plano atingido.")
    if payload.get("status") == "error":
        raise ValueError("Cotação atual indisponível na fonte.")
    if payload.get("is_market_open") is False:
        return None
    try:
        opening = pd.Timestamp(int(payload["timestamp"]), unit="s", tz="UTC")
        last_quote = pd.Timestamp(int(payload["last_quote_at"]), unit="s", tz="UTC")
        step = pd.Timedelta(minutes=minutes)
        if not opening <= last_quote <= observed_at < opening + step:
            return None
        row = {"datetime": opening, **{k: float(payload[k]) for k in OHLC}}
        df = normalize(pd.DataFrame([row]), True)
        if df.empty or not (df[OHLC] > 0).all().all():
            return None
        return df
    except (KeyError, TypeError, ValueError, OverflowError):
        return None

def fetch_twelve_quote(symbol, minutes, api_key, observed_at):
    interval = "1h" if minutes == 60 else str(minutes)+"min"
    payload = get_json("https://api.twelvedata.com/quote", {"symbol": symbol, "interval": interval, "timezone": "UTC", "apikey": api_key})
    return parse_twelve_quote(payload, minutes, observed_at)

def freshness(df, minutes, now=None):
    now = pd.Timestamp.now(tz="UTC") if now is None else now
    if df.empty:
        return False, None
    end = df.datetime.iloc[-1] + pd.Timedelta(minutes=minutes)
    age = (now - end).total_seconds()
    return 0 <= age <= max(120, minutes*60+60), max(0, age)

def indicators(df):
    d=normalize(df)
    if len(d)<35:
        raise ValueError("São necessárias pelo menos 35 velas válidas e fechadas.")
    c=d.close
    d["EMA 9"]=c.ewm(span=9,adjust=False).mean()
    d["EMA 21"]=c.ewm(span=21,adjust=False).mean()
    d["EMA 50"]=c.ewm(span=50,adjust=False,min_periods=50).mean()
    delta=c.diff()
    gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100-100/(1+gain/loss.replace(0,np.nan))
    d["RSI 14"]=rsi.mask((loss==0)&(gain>0),100).mask((loss==0)&(gain==0),50).fillna(50)
    d["MACD"]=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    d["Sinal MACD"]=d.MACD.ewm(span=9,adjust=False).mean()
    mid=c.rolling(20).mean()
    sd=c.rolling(20).std(ddof=0)
    d["Banda superior"]=mid+2*sd
    d["Banda inferior"]=mid-2*sd
    return d

BREAKOUT_LOOKBACK = 20
TRIGGER_BREAKOUT = "Rompimento de suporte/resistência"
TRIGGER_CROSS = "Cruzamento EMA 9 × EMA 21"
TRIGGER_REJECTION = "Toque e rejeição de suporte/resistência"
TRIGGER_PULLBACK = "Pullback após rompimento confirmado"


TREND_LOOKBACK = 90
TREND_PIVOT_WIDTH = 3
TREND_MAX_AGE = 30


def trendline_region(d, zone, candidates=None):
    """Mask candles intersecting an active rising support or falling resistance.

    Use only pivots whose three right-hand candles had already closed *before*
    the candidate. A line is invalidated by a previous closing-price breach,
    and is never extended indefinitely. A gap through the zone also counts
    as an intersection. Nothing is added to the visible chart.
    """
    high=d.high.to_numpy(dtype=float)
    low=d.low.to_numpy(dtype=float)
    close=d.close.to_numpy(dtype=float)
    tolerance=np.asarray(zone,dtype=float)
    width=TREND_PIVOT_WIDTH
    eligible=np.ones(len(d),dtype=bool) if candidates is None else np.asarray(candidates,dtype=bool)
    blocked=np.zeros(len(d),dtype=bool)
    pivots_low=[]
    pivots_high=[]
    for i in range(2*width+1,len(d)):
        # i is the signal candle; p+width remains strictly before i.
        p=i-width-1
        if low[p]<=np.min(low[p-width:p]) and low[p]<np.min(low[p+1:p+width+1]):
            pivots_low.append(p)
        if high[p]>=np.max(high[p-width:p]) and high[p]>np.max(high[p+1:p+width+1]):
            pivots_high.append(p)
        if not eligible[i] or not np.isfinite(tolerance[i]):
            continue
        margin=max(0.,tolerance[i])
        for pivots,values,rising in ((pivots_low,low,True),(pivots_high,high,False)):
            if len(pivots)<2:
                continue
            a,b=pivots[-2:]
            if i-a>TREND_LOOKBACK or i-b>TREND_MAX_AGE:
                continue
            slope=(values[b]-values[a])/(b-a)
            if (rising and slope<=0) or (not rising and slope>=0):
                continue
            # A prior close beyond the trendline's tolerance makes it inactive.
            positions=np.arange(b+1,i)
            path=values[b]+slope*(positions-b)
            if rising and np.any(close[positions]<path-margin):
                continue
            if not rising and np.any(close[positions]>path+margin):
                continue
            level=values[b]+slope*(i-b)
            candle_low=min(low[i],close[i-1])
            candle_high=max(high[i],close[i-1])
            if candle_low-margin<=level<=candle_high+margin:
                blocked[i]=True
                break
    return pd.Series(blocked,index=d.index)


def pullback_signals(d, minutes=None, lookback=6):
    """Retest of a previously broken horizontal level, confirmed at candle close.

    Breakout and retest must be separate, real, contiguous closed bars.
    The breakout level is computed from bars preceding the breakout, never
    from the retest or future bars.
    """
    n=len(d)
    result=np.zeros(n,dtype=int)
    high=d.high.to_numpy(dtype=float)
    low=d.low.to_numpy(dtype=float)
    close=d.close.to_numpy(dtype=float)
    opening=d.open.to_numpy(dtype=float)
    times=d.datetime if minutes is not None and "datetime" in d else None
    step=pd.Timedelta(minutes=minutes) if times is not None else None
    for i in range(BREAKOUT_LOOKBACK+2,n):
        for j in range(i-1,max(BREAKOUT_LOOKBACK,i-lookback)-1,-1):
            if times is not None:
                if any(times.iloc[k]-times.iloc[k-1]!=step for k in range(j+1,i+1)):
                    continue
            resistance=np.max(high[j-BREAKOUT_LOOKBACK:j])
            support=np.min(low[j-BREAKOUT_LOOKBACK:j])
            span=np.median(high[j-BREAKOUT_LOOKBACK:j]-low[j-BREAKOUT_LOOKBACK:j])
            if not np.isfinite(span) or span<=0:
                continue
            tolerance=span*0.25
            # Breakout is established on j; the retest occurs on i.
            if close[j]>resistance and close[j]>opening[j]:
                if np.any(close[j+1:i]<resistance-tolerance):
                    continue
                if (low[i]<=resistance+tolerance and close[i]>resistance
                    and close[i]>opening[i] and close[i]>close[i-1]
                    and low[i]>=resistance-2*tolerance):
                    result[i]=1
                    break
            if close[j]<support and close[j]<opening[j]:
                if np.any(close[j+1:i]>support+tolerance):
                    continue
                if (high[i]>=support-tolerance and close[i]<support
                    and close[i]<opening[i] and close[i]<close[i-1]
                    and high[i]<=support+2*tolerance):
                    result[i]=-1
                    break
    return pd.Series(result,index=d.index)


def _confluence_checks(d, minutes=None):
    """Seven signed checks, evaluated only on each closed candle and prior data."""
    def vote(up, down):
        return np.select([up, down], [1, -1], default=0)

    c=d.close
    # The signal candle is excluded from its own support/resistance calculation.
    resistance=d.high.shift(1).rolling(BREAKOUT_LOOKBACK, min_periods=BREAKOUT_LOOKBACK).max()
    support=d.low.shift(1).rolling(BREAKOUT_LOOKBACK, min_periods=BREAKOUT_LOOKBACK).min()
    spread=d["EMA 9"]-d["EMA 21"]
    body=c-d.open
    span=d.high-d.low
    strong=(span>0)&(body.abs()>=span*0.5)
    # A zone is 20% of the median range of the preceding 20 closed bars.
    # The rejection candle must touch the zone, close back inside the range,
    # and leave a directional wick of at least 40% of its own amplitude.
    zone=span.shift(1).rolling(BREAKOUT_LOOKBACK,min_periods=BREAKOUT_LOOKBACK).median()*0.20
    touch_support=d.low<=support+zone
    touch_resistance=d.high>=resistance-zone
    lower_wick=d[["open","close"]].min(axis=1)-d.low
    upper_wick=d.high-d[["open","close"]].max(axis=1)
    inside=(c>support)&(c<resistance)&(span>0)&(resistance-support>2*zone)
    bounce=inside&touch_support&~touch_resistance&(c>support+zone)&(body>0)&(lower_wick>=0.4*span)
    reject=inside&touch_resistance&~touch_support&(c<resistance-zone)&(body<0)&(upper_wick>=0.4*span)
    raw_breakout=pd.Series(vote(c>resistance,c<support),index=d.index)
    blocked=trendline_region(d,zone,candidates=raw_breakout.ne(0))
    pullbacks=pullback_signals(d,minutes)
    checks=pd.DataFrame({
        TRIGGER_PULLBACK:pullbacks.mask(blocked,0),
        TRIGGER_BREAKOUT:raw_breakout.mask(blocked,0),
        TRIGGER_CROSS:vote((spread.shift(1)<=0)&(spread>0),(spread.shift(1)>=0)&(spread<0)),
        TRIGGER_REJECTION:vote(bounce,reject),
        "Preço acima/abaixo das duas EMAs":vote((c>d["EMA 9"])&(c>d["EMA 21"]),(c<d["EMA 9"])&(c<d["EMA 21"])),
        "Corpo da vela (≥ 50% da amplitude)":vote(strong&(body>0),strong&(body<0)),
        "RSI 14 × 50":vote(d["RSI 14"]>50,d["RSI 14"]<50),
        "MACD × linha de sinal":vote(d.MACD>d["Sinal MACD"],d.MACD<d["Sinal MACD"]),
    },index=d.index)
    return checks,blocked


def confluence_votes(d):
    return _confluence_checks(d)[0]


def confluence_scores(votes, blocked=None):
    """Count same-direction evidence; one real trigger is mandatory.

    The score is a signed count, not a probability. Ordinary trend alignment
    without a fresh breakout or crossover cannot qualify.
    """
    assert votes.shape[1] == TOTAL_CONFLUENCES
    up=votes.eq(1).sum(axis=1)
    down=votes.eq(-1).sum(axis=1)
    triggers=votes[[TRIGGER_BREAKOUT,TRIGGER_CROSS,TRIGGER_REJECTION,TRIGGER_PULLBACK]]
    bull=triggers.eq(1).any(axis=1)
    bear=triggers.eq(-1).any(axis=1)
    # If neither trigger fired, show the stronger background count for context,
    # but never issue a signal. Conflicting triggers yield a neutral reading.
    scores=pd.Series(np.select(
        [bull&bear,bull,bear,up>down,down>up],
        [0,up,-down,up,-down],default=0),index=votes.index)
    levels=votes[[TRIGGER_BREAKOUT,TRIGGER_REJECTION,TRIGGER_PULLBACK]]
    level_up=levels.eq(1).any(axis=1)
    level_down=levels.eq(-1).any(axis=1)
    # Confirmed breakout or rejection is sufficient. A crossover by itself
    # still needs four aligned checks; opposing triggers are blocked.
    ready=(bull&~bear&(level_up|(up>=MIN_CONFLUENCE)))|(bear&~bull&(level_down|(down>=MIN_CONFLUENCE)))
    # If a horizontal breakout collided with a live LTA/LTB, a simultaneous
    # crossover must not bypass the filter and issue a signal on that candle.
    if blocked is not None:
        ready &= ~blocked
    return scores,ready


def trigger_description(votes, direction):
    sign=1 if direction=="CALL" else -1 if direction=="PUT" else 0
    if not sign:
        return ""
    names=[]
    if votes.get(TRIGGER_PULLBACK)==sign:
        names.append("Pullback de alta após resistência rompida" if sign>0 else "Pullback de baixa após suporte rompido")
    if votes.get(TRIGGER_BREAKOUT)==sign:
        names.append("Rompimento de resistência" if sign>0 else "Rompimento de suporte")
    if votes.get(TRIGGER_REJECTION)==sign:
        names.append("Toque e rejeição do suporte" if sign>0 else "Toque e rejeição da resistência")
    if votes.get(TRIGGER_CROSS)==sign:
        names.append("Cruzamento de alta EMA 9/21" if sign>0 else "Cruzamento de baixa EMA 9/21")
    return " + ".join(names)


def strong_confluence(votes,direction):
    sign=1 if direction=="CALL" else -1 if direction=="PUT" else 0
    return sign!=0 and (votes.get(TRIGGER_BREAKOUT)==sign or votes.get(TRIGGER_PULLBACK)==sign) and votes.get(TRIGGER_CROSS)==sign


def trend_direction(d):
    """Established EMA21/50 trend, not a trend created by the signal candle.

    The previous closed EMA50 must have moved in the same direction over
    three candles, with at least 50 candles to initialize the slow EMA.
    The candidate must also close on the corresponding side of the slow EMA.
    """
    c=d.close
    slow=d["EMA 50"] if "EMA 50" in d.columns else c.ewm(span=50,adjust=False,min_periods=50).mean()
    mid=d["EMA 21"]
    warm=np.arange(len(d))>=53
    # Require a genuine prior EMA50 slope, without suppressing legitimate
    # early trend continuations for three consecutive extra bars.
    rising=slow.shift(1)>slow.shift(3)
    falling=slow.shift(1)<slow.shift(3)
    up=warm&(mid.shift(1)>slow.shift(1))&rising&(c>slow)
    down=warm&(mid.shift(1)<slow.shift(1))&falling&(c<slow)
    return pd.Series(np.select([up,down],[1,-1],default=0),index=d.index)


def candle_patterns(d, minutes=None):
    """Directional, completed candle patterns, never a forming candle.

    These are explicit heuristics for the monitor, not a model of accuracy.
    Multi-candle patterns require contiguous candles if a timeframe is known.
    """
    o,c,h,l=d.open,d.close,d.high,d.low
    span=h-l
    body=c-o
    absbody=body.abs()
    upper=h-d[["open","close"]].max(axis=1)
    lower=d[["open","close"]].min(axis=1)-l
    valid=(span>0)&(upper>=0)&(lower>=0)
    adjacent=pd.Series(True,index=d.index)
    if minutes is not None and "datetime" in d.columns:
        adjacent=d.datetime.diff().eq(pd.Timedelta(minutes=minutes))
    three_adjacent=adjacent&adjacent.shift(1,fill_value=False)
    prev_body=body.shift(1)
    engulf_up=valid&adjacent&(prev_body<0)&(body>0)&(o<=c.shift(1))&(c>=o.shift(1))&((o<c.shift(1))|(c>o.shift(1)))&(absbody>=.4*span)
    engulf_down=valid&adjacent&(prev_body>0)&(body<0)&(o>=c.shift(1))&(c<=o.shift(1))&((o>c.shift(1))|(c<o.shift(1)))&(absbody>=.4*span)
    # Pin bars use a directional body, not an ambiguous doji.
    pin_body=valid&(absbody>=.1*span)&(absbody<=.33*span)
    hammer=pin_body&(body>0)&(lower>=2*absbody)&(lower>=.5*span)&(upper<=.2*span)
    shooting=pin_body&(body<0)&(upper>=2*absbody)&(upper>=.5*span)&(lower<=.2*span)
    first_mid=(o.shift(2)+c.shift(2))/2
    small_middle=(span.shift(1)>0)&(absbody.shift(1)<=.3*span.shift(1))
    first_down=(body.shift(2)<0)&(absbody.shift(2)>=.5*span.shift(2))&(span.shift(2)>0)
    first_up=(body.shift(2)>0)&(absbody.shift(2)>=.5*span.shift(2))&(span.shift(2)>0)
    middle_top=d[["open","close"]].max(axis=1).shift(1)
    middle_bottom=d[["open","close"]].min(axis=1).shift(1)
    morning=valid&three_adjacent&first_down&small_middle&(middle_top<=first_mid)&(body>0)&(absbody>=.5*span)&(c>first_mid)&(c>middle_top)
    evening=valid&three_adjacent&first_up&small_middle&(middle_bottom>=first_mid)&(body<0)&(absbody>=.5*span)&(c<first_mid)&(c<middle_bottom)
    impulse_up=valid&(body>0)&(absbody>=.7*span)&(upper<=.15*span)
    impulse_down=valid&(body<0)&(absbody>=.7*span)&(lower<=.15*span)
    up=engulf_up|hammer|morning|impulse_up
    down=engulf_down|shooting|evening|impulse_down
    signs=pd.Series(np.select([up&~down,down&~up],[1,-1],default=0),index=d.index)
    names=pd.Series(np.select(
        [engulf_up,engulf_down,hammer,shooting,morning,evening,impulse_up,impulse_down],
        ["Engolfo de alta","Engolfo de baixa","Martelo","Estrela cadente","Estrela da manhã","Estrela da noite","Vela de impulso de alta","Vela de impulso de baixa"],default="Sem padrão confirmado"),index=d.index)
    names=names.where(signs.ne(0),"Sem padrão confirmado")
    return pd.DataFrame({"direction":signs,"name":names},index=d.index)


def _evaluate_rules(d,minutes=None):
    checks,blocked=_confluence_checks(d,minutes)
    scores,ready=confluence_scores(checks,blocked)
    trend=trend_direction(d)
    patterns=candle_patterns(d,minutes)
    sign=np.sign(scores)
    # A closed directional breakout/retest candle is itself a price-action
    # confirmation when its real body covers >= half its range. Do not
    # require an additional unrelated engulfing/hammer pattern on that bar.
    span=d.high-d.low
    body=d.close-d.open
    directional_body=(span>0)&(body.abs()>=span*0.5)&(np.sign(body)==sign)
    price_action=checks[[TRIGGER_BREAKOUT,TRIGGER_PULLBACK]].eq(sign,axis=0).any(axis=1)
    confirmed=(patterns["direction"]==sign)|(price_action&directional_body)
    ready &= (sign!=0)&(trend==sign)&confirmed
    return checks,scores,ready,trend,patterns


def neutral_evidence(d,ready,minutes=None):
    """A genuine closed, sufficiently initialized candle with no qualified setup.

    Missing data, warmup or a suppressed reading cannot reset the lock. With
    dated candles, require three consecutive actual bars before accepting a
    neutral candle as evidence.
    """
    valid=pd.Series(np.arange(len(d))>=53,index=d.index)
    if minutes is not None and "datetime" in d.columns:
        contiguous=d.datetime.diff().eq(pd.Timedelta(minutes=minutes))
        valid &= contiguous & contiguous.shift(1,fill_value=False)
    return valid & ~ready


def assessment(d,minutes=None,*,with_confirmation=False,with_neutral=False):
    checks,scores,ready,trend,patterns=_evaluate_rules(d,minutes)
    score=int(scores.iloc[-1])
    label="AGUARDAR"
    if bool(ready.iloc[-1]):
        label="VIÉS DE ALTA" if score>0 else "VIÉS DE BAIXA"
    result=(label,score,{name:int(value) for name,value in checks.iloc[-1].items()})
    if with_confirmation:
        trend_name={1:"Alta",-1:"Baixa",0:"Indefinida"}[int(trend.iloc[-1])]
        result=(*result,{"Tendência":trend_name,"Padrão de candle":str(patterns["name"].iloc[-1])})
    if with_neutral:
        neutral=None
        if "datetime" in d.columns:
            candidates=d.loc[neutral_evidence(d,ready,minutes),"datetime"]
            if not candidates.empty:
                neutral=candidates.iloc[-1]
        result=(*result,neutral)
    return result


def historical_check(d, minutes=None):
    # Live, replay and historical analysis share trend/pattern restrictions.
    _,score,trigger_ready,_,_=_evaluate_rules(d,minutes)
    next_move=np.sign(d.close.shift(-1)-d.open.shift(-1))
    # Rearm is applied before judging outcomes, including ties.
    neutral=neutral_evidence(d,trigger_ready,minutes)
    eligible=trigger_ready&next_move.notna()&(np.arange(len(d))>=34)
    dated=minutes is not None and "datetime" in d.columns
    if dated:
        step=pd.Timedelta(minutes=minutes)
        eligible &= (d.datetime.shift(-1)-d.datetime)==step
    active=pd.Series(False,index=d.index)
    last=None
    unlocked=True
    for i in range(len(d)-1):
        if bool(neutral.iloc[i]):
            unlocked=True
        if not bool(eligible.iloc[i]) or not unlocked:
            continue
        target=d.datetime.iloc[i+1] if dated else i+1
        pause=step if dated else 1
        if last is not None and target-last<=pause:
            continue
        active.iloc[i]=True
        last=target
        unlocked=False
    active &= next_move!=0
    counts=int(active.sum())
    hits=int((active&(np.sign(score)==next_move)).sum())
    return hits, counts

