"""Logic tests over recorded-shape CoinGecko payloads.

Run: python3 -m unittest discover -s tests -v
Live proof against true CoinGecko data is scripts/live_check.py; these
tests pin the rules so a refactor cannot silently change a verdict.
"""
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coingecko_dd import __version__
from coingecko_dd.analyze import (
    analyze,
    daily_volatility_pct,
    extract_identity,
    looks_like_solana_mint,
)
from coingecko_dd.client import CoinGeckoClient, load_dotenv, parse_retry_after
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
            "image": {"large": "https://assets.coingecko.com/coins/images/1/large/bonk.png",
                      "small": "https://coin-images.coingecko.com/coins/images/1/small/bonk.png"},
            "links": {"homepage": ["https://bonkcoin.com", ""],
                      "twitter_screen_name": "bonk_inu",
                      "telegram_channel_identifier": "bonk_inu",
                      "chat_url": ["https://discord.com/invite/bonk"],
                      "subreddit_url": "https://www.reddit.com/r/bonk",
                      "repos_url": {"github": ["https://github.com/BonkLabs"]}},
            "genesis_date": "2022-12-25", "market_cap_rank": 61,
            "description": {"en": "<p>Bonk is a <b>dog</b> coin.</p>"},
            "community_data": {"twitter_followers": 400000,
                               "telegram_channel_user_count": 50000},
            "developer_data": {"stars": 120, "forks": 30},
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

        client = CoinGeckoClient(transport=transport, sleeper=lambda _: None)
        result = client.search("bonk")
        self.assertFalse(result.ok)
        self.assertIn("network", result.error)


class TestImprovements(unittest.TestCase):
    def test_exact_symbol_beats_search_rank(self):
        fx = healthy_fixtures()
        fx["/search"] = (200, {"coins": [
            {"id": "dogebonk", "symbol": "DOBO", "name": "DogeBonk"},
            {"id": "bonk", "symbol": "BONK", "name": "Bonk"},
        ]})
        rep = analyze(CoinGeckoClient(transport=make_transport(fx)), "BONK")
        self.assertEqual(rep.coin_id, "bonk")

    def test_ambiguous_symbol_is_an_unknown(self):
        fx = healthy_fixtures()
        fx["/search"] = (200, {"coins": [
            {"id": "bonk", "symbol": "BONK", "name": "Bonk"},
            {"id": "bonk-2", "symbol": "BONK", "name": "Bonk Two"},
        ]})
        rep = analyze(CoinGeckoClient(transport=make_transport(fx)), "BONK")
        self.assertTrue(any("matches 2 CoinGecko coins" in u for u in rep.unknowns))

    def test_breakdown_sums_to_score_and_coverage_counts(self):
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
        rep = analyze(CoinGeckoClient(transport=make_transport(fx)), MINT)
        total = sum(e["points"] for e in rep.score_breakdown)
        self.assertEqual(rep.risk_score, min(total, 100))
        self.assertGreaterEqual(rep.checks_run, 6)
        self.assertEqual(rep.checks_possible, 8)

    def test_total_reserve_preferred_over_pools_page_sum(self):
        fx = healthy_fixtures()
        # pools page sums to $60M in the fixture; the token endpoint
        # reports the all-pools total and must win.
        fx["/onchain/networks/solana/tokens/"] = (200, {"data": {"attributes": {
            "total_reserve_in_usd": "1297057.58",
            "price_usd": "0.00002",
            "coingecko_coin_id": "bonk",
        }}})
        rep = analyze(CoinGeckoClient(transport=make_transport(fx)), MINT)
        liq = [m for m in rep.metrics if m.label.startswith("DEX liquidity")]
        self.assertEqual(len(liq), 1)
        self.assertEqual(liq[0].source, "onchain_token")
        self.assertIn("1.30M", liq[0].value)
        self.assertTrue(any(m.label == "Largest pool share of page reserves"
                            for m in rep.metrics))
        self.assertTrue(any(m.label == "Largest single holder share"
                            for m in rep.metrics))

    def test_volatility_ignores_returns_across_missing_days(self):
        day = 86_400_000
        # flat on consecutive days, then a jump after a 10-day gap: the
        # jump is not a daily return and must not inflate volatility.
        prices = [[i * day, 10.0] for i in range(5)] + [[15 * day, 40.0]]
        self.assertAlmostEqual(daily_volatility_pct(prices), 0.0, places=6)

    def test_days_range_validated(self):
        client = CoinGeckoClient(transport=make_transport({}))
        with self.assertRaises(ValueError):
            analyze(client, "BONK", days=0)
        with self.assertRaises(ValueError):
            analyze(client, "BONK", days=366)

    def test_dotenv_fills_gaps_but_environment_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, ".env")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("# comment\nCOINGECKO_API_KEY=from-file\nCOINGECKO_PLAN=from-file\n")
            os.environ["COINGECKO_PLAN"] = "from-env"
            try:
                load_dotenv(path)
                self.assertEqual(os.environ.get("COINGECKO_API_KEY"), "from-file")
                self.assertEqual(os.environ.get("COINGECKO_PLAN"), "from-env")
            finally:
                os.environ.pop("COINGECKO_API_KEY", None)
                os.environ.pop("COINGECKO_PLAN", None)

    def test_transient_503_retried_once_in_provenance(self):
        calls = {"n": 0}
        def transport(url, headers):
            calls["n"] += 1
            return (503, None) if calls["n"] == 1 else (200, {"coins": []})
        client = CoinGeckoClient(transport=transport, sleeper=lambda _: None)
        result = client.search("bonk")
        self.assertTrue(result.ok)
        self.assertEqual(calls["n"], 2)
        self.assertEqual(len(client.provenance), 1)

    def test_path_segments_are_quoted(self):
        seen = {}
        def transport(url, headers):
            seen["url"] = url
            return 200, {}
        CoinGeckoClient(transport=transport).coin("a/b?x=1")
        self.assertIn("/coins/a%2Fb%3Fx%3D1", seen["url"])


class TestCacheAndRetryAfter(unittest.TestCase):
    def test_successful_get_is_cached_within_ttl(self):
        calls = {"n": 0}

        def transport(url, headers):
            calls["n"] += 1
            return 200, {"coins": []}

        now = [1000.0]
        client = CoinGeckoClient(transport=transport, cache_ttl=60,
                                 clock=lambda: now[0])
        first = client.search("bonk")
        second = client.search("bonk")
        self.assertEqual(calls["n"], 1)
        self.assertFalse(first.cached)
        self.assertTrue(second.cached)
        self.assertEqual(len(client.provenance), 2)
        now[0] += 61  # past the TTL: refetch
        third = client.search("bonk")
        self.assertEqual(calls["n"], 2)
        self.assertFalse(third.cached)

    def test_errors_are_not_cached_and_cache_can_be_disabled(self):
        calls = {"n": 0}

        def transport(url, headers):
            calls["n"] += 1
            return 404, {"error": "nope"}

        client = CoinGeckoClient(transport=transport, sleeper=lambda _: None)
        client.search("bonk")
        client.search("bonk")
        self.assertEqual(calls["n"], 2)

        ok_calls = {"n": 0}

        def ok_transport(url, headers):
            ok_calls["n"] += 1
            return 200, {}

        uncached = CoinGeckoClient(transport=ok_transport, cache_ttl=0)
        uncached.search("bonk")
        uncached.search("bonk")
        self.assertEqual(ok_calls["n"], 2)

    def test_spawn_shares_cache_but_not_provenance(self):
        calls = {"n": 0}

        def transport(url, headers):
            calls["n"] += 1
            return 200, {}

        base = CoinGeckoClient(transport=transport)
        base.search("bonk")
        sibling = base.spawn()
        result = sibling.search("bonk")
        self.assertEqual(calls["n"], 1)
        self.assertTrue(result.cached)
        self.assertEqual(len(base.provenance), 1)
        self.assertEqual(len(sibling.provenance), 1)

    def test_retry_after_header_is_honored(self):
        calls = {"n": 0}
        sleeps = []

        def transport(url, headers):
            calls["n"] += 1
            if calls["n"] == 1:
                return 429, None, {"Retry-After": "7"}
            return 200, {"coins": []}, {}

        client = CoinGeckoClient(transport=transport, sleeper=sleeps.append,
                                 jitter=lambda delay: 0.0)
        result = client.search("bonk")
        self.assertTrue(result.ok)
        self.assertEqual(sleeps, [7.0])  # server hint beats the 2s base

    def test_backoff_includes_jitter(self):
        calls = {"n": 0}
        sleeps = []

        def transport(url, headers):
            calls["n"] += 1
            return (503, None) if calls["n"] == 1 else (200, {})

        client = CoinGeckoClient(transport=transport, sleeper=sleeps.append,
                                 jitter=lambda delay: delay * 0.25)
        client.search("bonk")
        self.assertEqual(sleeps, [2.5])  # 2s base + 25% jitter

    def test_parse_retry_after_forms_and_cap(self):
        self.assertEqual(parse_retry_after("5"), 5.0)
        self.assertEqual(parse_retry_after("9999"), 30.0)  # capped
        self.assertEqual(parse_retry_after("-3"), 0.0)
        self.assertIsNone(parse_retry_after("soon"))
        self.assertIsNone(parse_retry_after(None))
        from datetime import datetime, timedelta, timezone
        from email.utils import format_datetime
        now = datetime(2026, 12, 13, tzinfo=timezone.utc)
        when = format_datetime(now + timedelta(seconds=10))
        self.assertAlmostEqual(parse_retry_after(when, now=now), 10.0, places=3)

    def test_user_agent_carries_package_version(self):
        seen = {}

        def transport(url, headers):
            seen.update(headers)
            return 200, {}

        CoinGeckoClient(transport=transport).search("bonk")
        self.assertEqual(seen["User-Agent"], f"coingecko-dd-agent/{__version__}")
        self.assertEqual(__version__, "0.2.0")


class TestDeadlineBudget(unittest.TestCase):
    """Serverless budget: retries/sleeps bounded by an overall deadline."""

    def test_retry_after_capped_by_max_retry_after(self):
        calls = {"n": 0}
        sleeps = []

        def transport(url, headers):
            calls["n"] += 1
            if calls["n"] == 1:
                return 429, None, {"Retry-After": "30"}
            return 200, {"coins": []}, {}

        client = CoinGeckoClient(transport=transport, sleeper=sleeps.append,
                                 jitter=lambda delay: delay,
                                 max_retry_after=3.0, max_attempts=2)
        self.assertTrue(client.search("bonk").ok)
        self.assertEqual(sleeps, [3.0])  # 30s hint + jitter capped to 3s
        self.assertEqual(calls["n"], 2)  # exactly one retry

    def test_no_retry_when_wait_would_cross_deadline(self):
        calls = {"n": 0}
        sleeps = []
        now = [1000.0]

        def transport(url, headers):
            calls["n"] += 1
            return 429, None, {"Retry-After": "30"}

        client = CoinGeckoClient(transport=transport, sleeper=sleeps.append,
                                 jitter=lambda delay: 0.0, clock=lambda: now[0],
                                 deadline=now[0] + 2.0, max_retry_after=3.0,
                                 max_attempts=2)
        result = client.search("bonk")
        self.assertEqual(result.status, 429)  # gives up, keeps status
        self.assertEqual(calls["n"], 1)
        self.assertEqual(sleeps, [])  # never slept toward the deadline

    def test_calls_past_deadline_fail_fast(self):
        calls = {"n": 0}
        now = [1000.0]

        def transport(url, headers):
            calls["n"] += 1
            return 200, {}

        client = CoinGeckoClient(transport=transport, clock=lambda: now[0],
                                 deadline=now[0] - 1)
        result = client.search("bonk")
        self.assertFalse(result.ok)
        self.assertIn("deadline", result.error)
        self.assertEqual(calls["n"], 0)  # upstream never touched

    def test_slow_rate_limited_upstream_stays_in_budget(self):
        # Every call 429s with a huge Retry-After; with a fake clock the
        # whole sequence must end by the deadline, not after 30s sleeps.
        now = [0.0]
        sleeps = []

        def sleeper(delay):
            sleeps.append(delay)
            now[0] += delay

        def transport(url, headers):
            now[0] += 1.0  # each upstream call takes 1s
            return 429, None, {"Retry-After": "30"}

        client = CoinGeckoClient(transport=transport, sleeper=sleeper,
                                 jitter=lambda delay: 0.0, clock=lambda: now[0],
                                 deadline=25.0, max_retry_after=3.0,
                                 max_attempts=2, cache_ttl=0)
        for i in range(20):  # more calls than analyze makes
            client.get(f"call{i}", f"/x{i}")
            if now[0] > 25.0:
                break
        self.assertLessEqual(now[0], 26.0)  # last call may straddle by 1s
        self.assertTrue(all(d <= 3.0 for d in sleeps))


class TestIdentity(unittest.TestCase):
    def test_identity_extracted_and_positive(self):
        rep = analyze(CoinGeckoClient(transport=make_transport(healthy_fixtures())), MINT)
        ident = rep.identity
        self.assertTrue(ident["logo"]["large"].startswith("https://assets.coingecko.com/"))
        self.assertEqual(ident["website"], "https://bonkcoin.com")
        kinds = [s["kind"] for s in ident["socials"]]
        self.assertEqual(kinds, ["x", "telegram", "discord", "reddit", "github"])
        self.assertEqual(ident["socials"][0]["url"], "https://x.com/bonk_inu")
        self.assertEqual(ident["genesis_date"], "2022-12-25")
        self.assertEqual(ident["market_cap_rank"], 61)
        self.assertEqual(ident["community"]["twitter_followers"], 400000)
        self.assertEqual(ident["developer"]["stars"], 120)
        self.assertIn("dog coin", ident["description"])
        self.assertNotIn("<", ident["description"])
        self.assertTrue(all(f["level"] == "positive" for f in ident["findings"]))
        self.assertTrue(any(p.startswith("identity:") for p in rep.positives))

    def test_missing_website_and_socials_are_warnings(self):
        fx = healthy_fixtures()
        coin = dict(fx["/coins/bonk"][1])
        coin.pop("links")
        coin.pop("image")
        fx["/coins/bonk"] = (200, coin)
        rep = analyze(CoinGeckoClient(transport=make_transport(fx)), MINT)
        warnings = [f["message"] for f in rep.identity["findings"]
                    if f["level"] == "warning"]
        self.assertTrue(any("no official website" in w for w in warnings))
        self.assertTrue(any("no social channels" in w for w in warnings))
        self.assertTrue(any("no logo" in w for w in warnings))
        self.assertTrue(any(u.startswith("identity:") for u in rep.unknowns))

    def test_only_https_and_coingecko_image_hosts_kept(self):
        ident = extract_identity({
            "image": {"large": "https://evil.example/logo.png",
                      "small": "http://assets.coingecko.com/x.png"},
            "links": {"homepage": ["http://insecure.example", "javascript:alert(1)"],
                      "twitter_screen_name": "bad handle!",
                      "chat_url": ["https://user:pass@discord.example/invite"]},
            "platforms": {"solana": MINT},
        }, MINT)
        self.assertIsNone(ident["logo"]["large"])
        self.assertIsNone(ident["logo"]["small"])
        self.assertIsNone(ident["website"])
        self.assertEqual(ident["socials"], [])

    def test_memo_has_identity_section(self):
        client = CoinGeckoClient(transport=make_transport(healthy_fixtures()))
        memo = render_memo(analyze(client, MINT), client)
        self.assertIn("## Identity", memo)
        self.assertIn("https://bonkcoin.com", memo)
        self.assertIn("https://x.com/bonk_inu", memo)
        self.assertIn("Market cap rank: #61", memo)


if __name__ == "__main__":
    unittest.main()
