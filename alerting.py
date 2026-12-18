"""Timing and display rules for informational candle-direction alerts."""
import pandas as pd

MIN_CONFLUENCE = 4
TOTAL_CONFLUENCES = 8
CURRENT_RULE = "5.0"

LABELS = {'CALL': 'COMPRA (CALL) · viés de alta',
          'PUT': 'VENDA (PUT) · viés de baixa',
          'AGUARDAR': 'AGUARDAR'}


def alert_direction(score, last_closed_start, minutes, now, queued=False, qualified=None):
    """Return direction and theoretical target close only for a current reading.

    A stale/queued quote never produces a new alert. This is a descriptive
    indicator consensus, not a trade entry or a validated probability.
    """
    if queued or last_closed_start is None or pd.isna(last_closed_start):
        return 'AGUARDAR', None
    step = pd.Timedelta(minutes=minutes)
    target = last_closed_start + step
    expires = target + step
    if not target <= now < expires:
        return 'AGUARDAR', None
    allowed=abs(score)>=MIN_CONFLUENCE if qualified is None else bool(qualified) and score!=0
    return ('CALL' if allowed and score>0 else 'PUT' if allowed and score<0 else 'AGUARDAR'), expires


def valid_record(record):
    score=abs(record.get("Confluência",0))
    # Old records retain the eligibility of their original rule. The new
    # level-based rule can register a confirmed trigger with fewer checks.
    return score>=MIN_CONFLUENCE or (score>0 and record.get("Regra")==CURRENT_RULE)



def target_timing(target, expires, recorded, now, timezone='America/Sao_Paulo'):
    """Describe the candle actually referenced, not an order entry time.

    The alert cannot predate target opening, and must be withdrawn when the
    theoretical target candle closes. Delay is measured on the app clock;
    provider transport latency and a broker's quotes are not measured here.
    """
    if any(x is None or pd.isna(x) for x in (target, expires, recorded, now)):
        return None
    if not target <= recorded <= now < expires:
        return None
    def local_stamp(value):
        return value.tz_convert(timezone).strftime('%d/%m %H:%M:%S')
    return {
        'opening': local_stamp(target),
        'closing': local_stamp(expires),
        'recorded': local_stamp(recorded),
        'delay': f'{(recorded-target).total_seconds():.1f} s'.replace('.', ','),
    }

