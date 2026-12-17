import unittest
from concurrent.futures import ThreadPoolExecutor
from quota import RequestBudget, LocalQuotaWait, MAX_WATCHLIST
from market import ProviderRateLimit, candles_from_twelve, parse_forex_catalog


class QuotaTest(unittest.TestCase):
    def setUp(self):
        self.now = 1000
        self.budget = RequestBudget(per_minute=6, per_day=10, clock=lambda: self.now)

    def test_watchlist_and_rolling_quota(self):
        self.assertGreater(MAX_WATCHLIST, 5)
        for _ in range(6): self.budget.reserve()
        with self.assertRaises(LocalQuotaWait): self.budget.reserve()
        self.now += 59
        with self.assertRaises(LocalQuotaWait): self.budget.reserve()
        self.now += 1
        for _ in range(4): self.budget.reserve()
        with self.assertRaisesRegex(LocalQuotaWait, 'Cota'): self.budget.reserve()
        self.now += 86400
        self.budget.reserve()

    def test_provider_rate_limit_payloads(self):
        for parse in (candles_from_twelve, parse_forex_catalog):
            with self.assertRaises(ProviderRateLimit): parse({"status":"error","code":429})

    def test_provider_cooldown(self):
        self.budget.pause()
        with self.assertRaisesRegex(LocalQuotaWait, 'pausa'): self.budget.reserve()
        self.now += 300
        self.budget.reserve()

    def test_shared_reservations_thread_safe(self):
        def attempt(_):
            try:
                self.budget.reserve()
                return True
            except LocalQuotaWait:
                return False
        with ThreadPoolExecutor(max_workers=10) as pool:
            self.assertEqual(sum(pool.map(attempt, range(20))), 6)

if __name__ == '__main__': unittest.main()
