"""Conservative per-process request allowance for the shared Twelve Data key.

This is a local safety budget, not the provider's authoritative account usage.
It serializes reservation across Streamlit sessions in the same process.
"""
from collections import deque
from threading import Lock
import time

MAX_WATCHLIST = 20
PER_MINUTE = 6
PER_DAY = 720


class LocalQuotaWait(Exception):
    """No local request slot is currently available; keep the asset queued."""


class RequestBudget:
    def __init__(self, per_minute=PER_MINUTE, per_day=PER_DAY, clock=time.monotonic):
        self.per_minute = per_minute
        self.per_day = per_day
        self.clock = clock
        self.minute = deque()
        self.day = deque()
        self.paused_until = 0
        self.lock = Lock()

    def reserve(self):
        with self.lock:
            now = self.clock()
            while self.minute and now - self.minute[0] >= 60:
                self.minute.popleft()
            while self.day and now - self.day[0] >= 86400:
                self.day.popleft()
            if now < self.paused_until:
                raise LocalQuotaWait('Fornecedor limitou consultas; pausa temporária.')
            if len(self.day) >= self.per_day:
                raise LocalQuotaWait('Cota de proteção do aplicativo atingida; aguarde a liberação de créditos.')
            if len(self.minute) >= self.per_minute:
                raise LocalQuotaWait('Na fila: aguardando a próxima janela de consultas.')
            self.minute.append(now)
            self.day.append(now)

    def pause(self, seconds=300):
        with self.lock:
            self.paused_until = max(self.paused_until, self.clock() + seconds)
