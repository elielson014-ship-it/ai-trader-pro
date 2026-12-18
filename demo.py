"""Independent educational replay; no broker, network, deposits or real orders."""
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
import wave
import numpy as np
import pandas as pd
from market import assessment, indicators, normalize
from alerting import MIN_CONFLUENCE, CURRENT_RULE

INITIAL_BALANCE = 10000
PAYOUT = Decimal('0.80')  # Illustrative, not a broker's quote.
WARMUP = 50


def synthetic_candles(symbol, minutes, seed, count=220):
    """Synthetic OHLC, independent of real quotations; reproducible by seed."""
    rng = np.random.default_rng(seed)
    amplitude = .003
    reference = 100.0  # normalized index; no actual exchange rate
    values = []
    for i in range(count):
        opening = reference
        move = rng.normal(.0005 * np.sin(i / 13), amplitude)
        reference = opening * np.exp(move)
        high = max(opening, reference) * (1 + abs(rng.normal(0, amplitude / 2)))
        low = min(opening, reference) * (1 - min(.1, abs(rng.normal(0, amplitude / 2))))
        values.append((opening, high, low, reference))
    return pd.DataFrame(values, columns=['open', 'high', 'low', 'close'])


def new_replay(raw):
    data = normalize(raw)
    data = data[(data[['open','high','low','close']] > 0).all(axis=1)].reset_index(drop=True)
    if len(data) <= WARMUP:
        raise ValueError(f'São necessárias pelo menos {WARMUP + 1} velas OHLC válidas e positivas.')
    return dict(data=data.tail(5000).reset_index(drop=True), cursor=WARMUP,
                balance=float(INITIAL_BALANCE), pending=None, trades=[], observations=[])


def visible(replay):
    return indicators(replay['data'].iloc[:replay['cursor']])


def register_choice(replay, direction, stake):
    if direction not in ('CALL', 'PUT') or replay['pending'] is not None or replay['cursor'] >= len(replay['data']):
        raise ValueError('Não é possível registrar esta escolha.')
    if type(stake) is not int or stake <= 0 or stake > replay['balance']:
        raise ValueError('Valor fictício inválido ou saldo insuficiente.')
    replay['pending'] = dict(direction=direction, stake=stake)
    replay['balance'] = round(replay['balance'] - stake, 2)


def candle_direction(row):
    return 'CALL' if row['close'] > row['open'] else 'PUT' if row['close'] < row['open'] else 'EMPATE'


def replay_reading(replay, *, with_raw=False):
    raw_label, score, votes = assessment(visible(replay))
    # On an older replay, conservatively require a new neutral observation.
    locked=replay.get('signal_locked',any(r['Leitura'] in ('CALL','PUT') for r in replay['observations']))
    label='AGUARDAR' if locked else raw_label
    return (label,score,votes,raw_label) if with_raw else (label,score,votes)


def advance(replay):
    """Only now reveal next candle; both choice and heuristic precede reveal."""
    cursor = replay['cursor']
    if cursor >= len(replay['data']):
        return
    label, score, _, raw_label = replay_reading(replay,with_raw=True)
    prediction = 'CALL' if label == 'VIÉS DE ALTA' else 'PUT' if label == 'VIÉS DE BAIXA' else 'AGUARDAR'
    # The raw setup, not a cooldown-suppressed label, can release the lock.
    if raw_label=='AGUARDAR':
        replay['signal_locked']=False
    elif prediction in ('CALL','PUT'):
        replay['signal_locked']=True
    row = replay['data'].iloc[cursor]
    actual = candle_direction(row)
    result = 'Sem leitura direcional' if prediction == 'AGUARDAR' else 'Empate' if actual == 'EMPATE' else 'Acerto' if actual == prediction else 'Erro'
    replay['observations'].append(dict(Vela=cursor + 1, Leitura=prediction, Confluência=score, Resultado=actual, Avaliação=result))
    choice = replay['pending']
    if choice:
        stake = Decimal(str(choice['stake']))
        profit = Decimal(0) if actual == 'EMPATE' else (stake * PAYOUT if actual == choice['direction'] else -stake)
        profit = profit.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
        replay['balance'] = round(replay['balance'] + float(stake + profit), 2)
        replay['trades'].append(dict(Vela=cursor+1, Escolha=choice['direction'], Abertura=float(row['open']), Fechamento=float(row['close']), Valor=choice['stake'], Resultado='Empate' if actual=='EMPATE' else 'Acerto' if actual==choice['direction'] else 'Erro', Resultado_pontos=float(profit), Saldo=replay['balance']))
        replay['pending'] = None
    replay['cursor'] += 1


def rate(rows, field='Avaliação'):
    hits = sum(r[field] == 'Acerto' for r in rows)
    misses = sum(r[field] == 'Erro' for r in rows)
    return hits, hits + misses


def monitor_observe(history, source, symbol, minutes, candles, score, now, changed=None, qualified=None, neutral_closed=None):
    """Evaluate only exact subsequent closed candle; do not backfill predictions."""
    if candles.empty:
        return False
    step = pd.Timedelta(minutes=minutes)
    latest = candles.datetime.iloc[-1]
    matching = (source, symbol, minutes)
    closed = {row.datetime: row for row in candles.itertuples()}
    target = latest + step
    last_key=None
    for key, item in history.items():
        if key[:3] != matching:
            continue
        if key[3]<target and (last_key is None or key[3]>last_key[3]):
            last_key=key
        if item['Avaliação'] not in ('Pendente','Sem vela correspondente'):
            continue
        evaluated = item['target']
        if evaluated in closed and evaluated + step <= now:
            actual = candle_direction({'open': closed[evaluated].open, 'close': closed[evaluated].close})
            item['Direção observada'] = actual
            item['Avaliação'] = 'Empate' if actual == 'EMPATE' else 'Acerto' if actual == item['Leitura'] else 'Erro'
            if changed is not None: changed.add(key)
        elif latest > evaluated and item['Avaliação']=='Pendente':
            item['Avaliação'] = 'Sem vela correspondente'
            if changed is not None: changed.add(key)
    # Store the first genuine neutral candle after that specific signal.
    # It may be discovered in subsequent confirmed provider history, but a
    # queue, missing candle or merely suppressed alert never counts as neutral.
    last=history.get(last_key) if last_key is not None else None
    if last is not None and neutral_closed is not None and not pd.isna(neutral_closed):
        if (neutral_closed in closed and last_key[3]<=neutral_closed<=latest
            and neutral_closed+step<=now
            and (last.get('Rearme UTC') is None or neutral_closed<last['Rearme UTC'])):
            last['Rearme UTC']=neutral_closed
            if changed is not None: changed.add(last_key)
    key = (*matching, target)
    # If the target has already closed, don't issue a belated reading.
    allowed=abs(score)>=MIN_CONFLUENCE if qualified is None else bool(qualified) and score!=0
    if not allowed or not target <= now < target + step or key in history:
        return False
    # Require an intervening neutral closed bar after the previous signal,
    # not merely passage of time or a change to the opposite direction.
    if last is not None:
        reset=last.get('Rearme UTC')
        if target-last_key[3]<=step or reset is None or not last_key[3]<=reset<latest:
            return False
    history[key] = {'Fonte': source, 'Ativo': symbol, 'Minutos': minutes,
                    'target': target, 'Registro UTC': now, 'Vela avaliada UTC': target,
                    'Leitura': 'CALL' if score > 0 else 'PUT', 'Confluência': score,
                    'Direção observada': '—', 'Avaliação': 'Pendente'}
    if qualified is not None: history[key]["Regra"]=CURRENT_RULE
    if changed is not None: changed.add(key)
    return True


def alert_wav(direction="MIXED"):
    """Short original notification tone; no asset dependency."""
    sample_rate = 16000
    t = np.arange(int(sample_rate * .24)) / sample_rate
    envelope = np.minimum(1, np.minimum(t / .02, (.24-t) / .04)).clip(0)
    # Distinct ascending/descending chimes for directional notifications.
    start,end = (520,850) if direction == "CALL" else (850,420) if direction == "PUT" else (660,660)
    phase = 2*np.pi*(start*t+(end-start)*t*t/(2*.24))
    samples = (np.sin(phase)*envelope*5000).astype('<i2')
    output = BytesIO()
    with wave.open(output, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sample_rate); w.writeframes(samples.tobytes())
    return output.getvalue()

