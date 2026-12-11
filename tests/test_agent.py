"""Tests with a mocked CoinGecko transport. Run: python3 -m unittest discover -s tests -v"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coingecko_dd.analyze import analyze, daily_volatility_pct, looks_like_solana_mint
from coingecko_dd.client import CoinGeckoClient
from coingecko_dd.memo import render_memo

MINT = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"


def make_transport(fixtures):
    def transport(url, headers):
        for needle, (status, payload) in fixtures.items():
            if needle in url:
                return status, payload
        return 404, {"error": "not mocked"}
    return transport


def healthy_fixtures():
    prices = [[i * 86400000, 100 * (1 + 0.01 * math.sin(i))] for i in range(30)]
    return {
        "/coins/solana/contract/": (200, {"id": "bonk"}),
        "/coins/bonk/market_chart": (200, {"prices": prices}),
        "/coins/bonk": (200, {
            "id": "bonk", "name": "Bonk", "symbol": "bonk",
            "platforms": {"solana": MINT},
            "categories": ["meme-token"],
            "market_data": {
                "current_price": {"usd": 0.00002},
                "market_cap": {"usd": 1_500_000_000},
                "total_volume": {"usd": 80_000_000},
                "fully_diluted_valuation": {"usd": 1_600_000_000},
                "price_change_percentage_24h": 2.5,
                "price_change_percentage_7d": -4.0,
                "price_change_percentage_30d": 12.0,
                "ath_change_percentage": {"usd": -55.0},
            },
        }),
        "/pools": (200, {"data": [
            {"attributes": {"reserve_in_usd": "40000000"}},
            {"attributes": {"reserve_in_usd": "20000000"}},
        ]}),
        "/top_holders": (200, {"data": [
            {"attributes": {"percentage": "4.0"}},
            {"attributes": {"percentage": "3.0"}},
            {"attributes": {"percentage": "2.0"}},
        ]}),
        "/coins/markets": (200, [
            {"name": "Dogwifhat", "symbol": "wif", "market_cap": 900_000_000,
             "price_change_percentage_24h": 1.2},
        ]),
    }


class TestResolution(unittest.TestCase):
    def test_mint_detection(self):
        self.assertTrue(looks_like_solana_mint(MINT))
        self.assertFalse(looks_like_solana_mint("BONK"))
        self.assertFalse(looks_like_solana_mint("0OIl-not-base58"))

    def test_volatility_math(self):
        day = 86_400_000
        flat = [[i * day, 10.0] for i in range(10)]
        self.assertAlmostEqual(daily_volatility_pct(flat), 0.0, places=6)
        wild = [[i * day, 10.0 * (2 if i % 2 else 1)] for i in range(10)]
        self.assertGreater(daily_volatility_pct(wild), 15)
        # sub-daily points collapse to daily closes
        hourly = [[i * 3_600_000, 10.0] for i in range(72)]
        self.assertAlmostEqual(daily_volatility_pct(hourly), 0.0, places=6)
        self.assertIsNone(daily_volatility_pct([[0, 1.0]]))


class TestAnalyze(unittest.TestCase):
    def test_healthy_token_no_major_flags(self):
        client = CoinGeckoClient(transport=make_transport(healthy_fixtures()))
        rep = analyze(client, MINT)
        self.assertEqual(rep.coin_id, "bonk")
        self.assertEqual(rep.mint, MINT)
        self.assertEqual(rep.verdict, "NO MAJOR RED FLAGS IN AVAILABLE DATA")
        self.assertEqual(rep.red_flags, [])
        self.assertTrue(rep.comparables)

    def test_risky_token_flags(self):
        fx = healthy_fixtures()
        fx["/coins/bonk"] = (200, {
            "id": "bonk", "name": "Risky", "symbol": "rsk",
            "platforms": {"solana": MINT}, "categories": [],
            "market_data": {
                "current_price": {"usd": 0.001},
                "market_cap": {"usd": 200_000},
                "total_volume": {"usd": 500},
                "fully_diluted_valuation": {"usd": 5_000_000},
                "ath_change_percentage": {"usd": -97.0},
            },
        })
        fx["/pools"] = (200, {"data": [{"attributes": {"reserve_in_usd": "3000"}}]})
        fx["/top_holders"] = (200, {"data": [{"attributes": {"percentage": "60.0"}}]})
        client = CoinGeckoClient(transport=make_transport(fx))
        rep = analyze(client, MINT)
        self.assertTrue(rep.verdict.startswith("HIGH RISK"))
        joined = " ".join(rep.red_flags)
        self.assertIn("micro market cap", joined)
        self.assertIn("liquidity", joined)
        self.assertIn("top 10 holders", joined)

    def test_missing_onchain_becomes_unknown_not_guess(self):
        fx = healthy_fixtures()
        fx["/pools"] = (403, {"error": "forbidden"})
        fx["/top_holders"] = (403, {"error": "forbidden"})
        client = CoinGeckoClient(transport=make_transport(fx))
        rep = analyze(client, MINT)
        self.assertTrue(any("liquidity unavailable" in u for u in rep.unknowns))
        self.assertTrue(any("holder concentration unavailable" in u for u in rep.unknowns))
        self.assertFalse(any("liquidity" in f and "only" in f for f in rep.red_flags))

    def test_unresolvable_query(self):
        client = CoinGeckoClient(transport=make_transport({"/search": (200, {"coins": []})}))
        rep = analyze(client, "nonexistenttokenxyz")
        self.assertEqual(rep.verdict, "INSUFFICIENT DATA")
        self.assertIsNone(rep.risk_score)

    def test_symbol_resolution(self):
        fx = healthy_fixtures()
        fx["/search"] = (200, {"coins": [{"id": "bonk"}]})
        client = CoinGeckoClient(transport=make_transport(fx))
        rep = analyze(client, "bonk")
        self.assertEqual(rep.coin_id, "bonk")
        self.assertEqual(rep.mint, MINT)  # mint recovered from platforms

    def test_memo_cites_sources(self):
        client = CoinGeckoClient(transport=make_transport(healthy_fixtures()))
        rep = analyze(client, MINT)
        memo = render_memo(rep, client)
        self.assertIn("## Verdict:", memo)
        self.assertIn("onchain_pools", memo)
        self.assertIn("Data powered by CoinGecko", memo)
        self.assertIn("api.coingecko.com", memo)


class TestClient(unittest.TestCase):
    def test_pro_plan_base_and_header(self):
        seen = {}

        def transport(url, headers):
            seen["url"], seen["headers"] = url, headers
            return 200, {}

        client = CoinGeckoClient(api_key="test-key", plan="pro", transport=transport)
        client.search("bonk")
        self.assertTrue(seen["url"].startswith("https://pro-api.coingecko.com/api/v3/search"))
        self.assertEqual(seen["headers"].get("x-cg-pro-api-key"), "test-key")

    def test_network_failure_recorded_not_raised(self):
        def transport(url, headers):
            raise OSError("boom")

        client = CoinGeckoClient(transport=transport)
        result = client.search("bonk")
        self.assertFalse(result.ok)
        self.assertIn("network", result.error)


if __name__ == "__main__":
    unittest.main()
