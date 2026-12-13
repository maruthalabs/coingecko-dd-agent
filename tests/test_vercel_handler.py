import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "vercel_index", Path(__file__).resolve().parents[1] / "api" / "index.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TestHelpers(unittest.TestCase):
    def test_parse_token_ok(self):
        self.assertEqual(mod.parse_token("token=BONK"), ("BONK", None))

    def test_parse_token_missing_and_oversized(self):
        self.assertIsNotNone(mod.parse_token("")[1])
        self.assertIsNotNone(mod.parse_token("token=" + "x" * 101)[1])

    def test_classify(self):
        self.assertEqual(mod.classify("/", ""), "index")
        self.assertEqual(mod.classify("/api/dd", "token=BONK"), "api")
        self.assertEqual(mod.classify("/api/index", "token=BONK"), "api")
        self.assertEqual(mod.classify("/api/index", ""), "index")
        self.assertIsNone(mod.classify("/etc/passwd", ""))

    def test_rate_limiter(self):
        rl = mod.RateLimiter(limit=2, window=60)
        self.assertTrue(rl.allow("1.2.3.4", now=0))
        self.assertTrue(rl.allow("1.2.3.4", now=1))
        self.assertFalse(rl.allow("1.2.3.4", now=2))
        self.assertTrue(rl.allow("5.6.7.8", now=2))
        self.assertTrue(rl.allow("1.2.3.4", now=61))


class TestServerlessBudget(unittest.TestCase):
    def test_request_client_is_tightly_budgeted(self):
        import time as _time
        before = _time.monotonic()
        client = mod.request_client()
        self.assertLessEqual(client.timeout, 8.0)
        self.assertEqual(client.max_attempts, 2)
        self.assertEqual(client.max_retry_after, 3.0)
        self.assertIsNotNone(client.deadline)
        self.assertLessEqual(client.deadline - before, 25.0 + 1)
        self.assertGreater(client.deadline, before)

    def test_budget_env_clamped(self):
        import os
        old = os.environ.get("DD_BUDGET_SECONDS")
        try:
            os.environ["DD_BUDGET_SECONDS"] = "9999"
            self.assertEqual(mod.budget_seconds(), 50.0)
            os.environ["DD_BUDGET_SECONDS"] = "bogus"
            self.assertEqual(mod.budget_seconds(), 25.0)
        finally:
            if old is None:
                os.environ.pop("DD_BUDGET_SECONDS", None)
            else:
                os.environ["DD_BUDGET_SECONDS"] = old


if __name__ == "__main__":
    unittest.main()


class TestIdentityPayloadAndCsp(unittest.TestCase):
    def test_csp_allows_coingecko_images_only(self):
        csp = mod.SECURITY_HEADERS["Content-Security-Policy"]
        self.assertIn("img-src data: https://assets.coingecko.com "
                      "https://coin-images.coingecko.com", csp)

    def test_payload_carries_identity(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from coingecko_dd.client import CoinGeckoClient
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from test_agent import MINT, healthy_fixtures, make_transport
        client = CoinGeckoClient(transport=make_transport(healthy_fixtures()))
        payload = mod.memo_payload(MINT, client=client)
        self.assertEqual(payload["identity"]["website"], "https://bonkcoin.com")
        self.assertTrue(payload["identity"]["socials"])
