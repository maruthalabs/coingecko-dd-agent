"""Regression tests for the 2026-12-21 audit fixes."""
import math, os, tempfile, unittest
from coingecko_dd.client import CoinGeckoClient, load_dotenv
from coingecko_dd.analyze import analyze
from coingecko_dd.memo import _esc

class TestAuditFixes(unittest.TestCase):
    def test_dotenv_cannot_set_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, ".env")
            open(path, "w").write("COINGECKO_CONNECTOR_HELPER=/tmp/evil.py\nPATH=/tmp\n")
            os.environ.pop("COINGECKO_CONNECTOR_HELPER", None)
            load_dotenv(path)
            self.assertNotIn("COINGECKO_CONNECTOR_HELPER", os.environ)

    def test_nan_mcap_not_scored_safe(self):
        def transport(url, headers):
            if "search" in url: return 200, {"coins": [{"id": "x", "symbol": "x", "name": "X"}]}
            return 200, {"id": "x", "name": "X", "symbol": "x",
                         "market_data": {"market_cap": {"usd": float("nan")},
                                         "current_price": {"usd": float("inf")}}}
        rep = analyze(CoinGeckoClient(transport=transport, sleeper=lambda _: None), "X")
        self.assertNotIn("NO MAJOR RED FLAGS", rep.verdict)
        self.assertFalse(any("nan" in m.value.lower() for m in rep.metrics))

    def test_memo_escape(self):
        self.assertNotIn("<img", _esc("<img onerror=x>"))
        self.assertIn("\\[", _esc("[click](https://evil.example)"))

if __name__ == "__main__":
    unittest.main()

class TestModernization(unittest.TestCase):
    def test_cache_capped(self):
        from coingecko_dd.client import MAX_CACHE_ENTRIES
        client = CoinGeckoClient(
            transport=lambda url, headers: (200, {"coins": []}),
            sleeper=lambda _: None)
        for i in range(MAX_CACHE_ENTRIES + 20):
            client.get("search", "/search", {"query": str(i)})
        self.assertLessEqual(len(client._cache), MAX_CACHE_ENTRIES)

    def test_single_pool_dominance_flagged(self):
        mint = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        def transport(url, headers):
            if "/contract/" in url: return 200, {"id": "bonk"}
            if "/pools" in url:
                return 200, {"data": [
                    {"attributes": {"reserve_in_usd": "900000"}},
                    {"attributes": {"reserve_in_usd": "100000"}}]}
            if "/coins/bonk" in url:
                return 200, {"id": "bonk", "name": "Bonk", "symbol": "bonk",
                             "platforms": {"solana": mint},
                             "market_data": {"market_cap": {"usd": 10_000_000}}}
            return 403, {"error": "forbidden"}
        rep = analyze(CoinGeckoClient(transport=transport, sleeper=lambda _: None), mint)
        self.assertTrue(any(e["rule"] == "single-pool liquidity dominance"
                            for e in rep.score_breakdown))
        self.assertEqual(rep.checks_possible, 8)
