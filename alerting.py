"""Timing and display rules for informational candle-direction alerts."""
import pandas as pd

LABELS = {'CALL': 'COMPRA (CALL) · viés de alta',
          'PUT': 'VENDA (PUT) · viés de baixa',
          'AGUARDAR': 'AGUARDAR'}


def alert_direction(score, last_closed_start, minutes, now, queued=False):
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
    return ('CALL' if score >= 3 else 'PUT' if score <= -3 else 'AGUARDAR'), expires
