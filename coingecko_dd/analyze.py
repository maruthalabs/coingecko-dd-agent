"""Due-diligence analysis: transparent rules over CoinGecko data.

Every metric records the endpoint that produced it. Anything the data does
not establish is listed under `unknowns` instead of being guessed.
"""
from __future__ import annotations

import html as _html
import itertools
import math
import re
import statistics
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from urllib.parse import urlparse

from .client import CoinGeckoClient

BASE58_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def looks_like_solana_mint(value: str) -> bool:
    return bool(BASE58_RE.match(value.strip()))


@dataclass
class Metric:
    label: str
    value: str
    source: str  # endpoint name


@dataclass
class Report:
    query: str
    name: str = "unknown"
    symbol: str = "unknown"
    coin_id: str | None = None
    mint: str | None = None
    metrics: list = field(default_factory=list)
    red_flags: list = field(default_factory=list)
    positives: list = field(default_factory=list)
    unknowns: list = field(default_factory=list)
    comparables: list = field(default_factory=list)
    score_breakdown: list = field(default_factory=list)  # [{rule, points}]
    checks_run: int = 0
    checks_possible: int = 8
    verdict: str = "INSUFFICIENT DATA"
    risk_score: int | None = None  # 0 (lowest risk) .. 100
    identity: dict = field(default_factory=dict)  # logo/links/facts (see below)


def _usd(x) -> str:
    if x is None:
        return "unknown"
    if abs(x) >= 1e9:
        return f"${x/1e9:.2f}B"
    if abs(x) >= 1e6:
        return f"${x/1e6:.2f}M"
    if abs(x) >= 1e3:
        return f"${x/1e3:.1f}K"
    if abs(x) < 0.01:
        return f"${x:.3g}"
    return f"${x:,.4f}" if abs(x) < 1 else f"${x:,.2f}"


def _pct(x) -> str:
    return "unknown" if x is None else f"{x:+.2f}%"


def daily_volatility_pct(prices: list) -> float | None:
    """Std-dev of daily log returns, in percent, from [ts_ms, price] pairs.

    market_chart returns sub-daily points for short windows, so prices are
    first reduced to one close per UTC day (last point of each day).
    """
    by_day = {}
    for p in prices or []:
        if p and len(p) > 1 and p[1] and p[1] > 0:
            by_day[int(p[0]) // 86_400_000] = p[1]
    days_sorted = sorted(by_day)
    if len(days_sorted) < 3:
        return None
    # Only consecutive UTC days form a daily return. A return spanning a
    # missing day covers more than one day and would inflate the figure.
    returns = [math.log(by_day[b] / by_day[a])
               for a, b in itertools.pairwise(days_sorted) if b - a == 1]
    if len(returns) < 2:
        return None
    return statistics.pstdev(returns) * 100


def _category_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug


# --- coin identity validation ------------------------------------------------
# The coin record carries the project's public identity: logo, website,
# social accounts, categories, launch date. A token with no website or no
# social presence on its CoinGecko record is an impersonation risk signal:
# anyone can mint a copycat with the same name and symbol, and there is no
# official channel to check it against. Presence is a positive; absence is
# reported as an unknown, never assumed. Only https URLs are kept, and the
# logo must come from CoinGecko's own image hosts (the CSP allows only
# those), so a hostile or stale record cannot inject arbitrary links.
IMAGE_HOSTS = {"assets.coingecko.com", "coin-images.coingecko.com"}
_HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,64}$")


def _https_url(value, hosts=None) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or len(value) > 500:
        return None
    try:
        parts = urlparse(value)
    except ValueError:
        return None
    if parts.scheme != "https" or not parts.netloc or parts.username or parts.password:
        return None
    if hosts is not None and parts.hostname not in hosts:
        return None
    return value


def _first_https(values, hosts=None) -> str | None:
    if isinstance(values, str):
        values = [values]
    for v in values or []:
        url = _https_url(v, hosts)
        if url:
            return url
    return None


def _int_or_none(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _description_snippet(raw, limit=280) -> str | None:
    if isinstance(raw, dict):
        raw = raw.get("en")
    if not isinstance(raw, str):
        return None
    text = _html.unescape(re.sub(r"<[^>]+>", " ", raw))
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def extract_identity(d: dict, mint: str | None) -> dict:
    """Identity facts + validation findings from a CoinGecko coin record."""
    links = d.get("links") or {}
    image = d.get("image") or {}
    logo = {k: _https_url(image.get(k), IMAGE_HOSTS)
            for k in ("large", "small", "thumb")}
    website = _first_https(links.get("homepage"))

    socials = []
    twitter = links.get("twitter_screen_name")
    if isinstance(twitter, str) and _HANDLE_RE.match(twitter.strip()):
        socials.append({"kind": "x", "label": "X (Twitter)",
                        "handle": "@" + twitter.strip(),
                        "url": f"https://x.com/{twitter.strip()}"})
    telegram = links.get("telegram_channel_identifier")
    if isinstance(telegram, str) and _HANDLE_RE.match(telegram.strip()):
        socials.append({"kind": "telegram", "label": "Telegram",
                        "handle": "@" + telegram.strip(),
                        "url": f"https://t.me/{telegram.strip()}"})
    chat = _first_https(links.get("chat_url"))
    if chat:
        kind = "discord" if "discord" in chat else "chat"
        socials.append({"kind": kind, "label": "Discord" if kind == "discord" else "Chat",
                        "handle": None, "url": chat})
    reddit = _https_url(links.get("subreddit_url"))
    if reddit:
        socials.append({"kind": "reddit", "label": "Reddit",
                        "handle": None, "url": reddit})
    repos = (links.get("repos_url") or {}).get("github") or []
    github = _first_https(repos)
    if github:
        socials.append({"kind": "github", "label": "GitHub",
                        "handle": None, "url": github})
    forum = _https_url(links.get("official_forum_url"))
    if forum:
        socials.append({"kind": "forum", "label": "Forum",
                        "handle": None, "url": forum})
    explorer = _first_https(links.get("blockchain_site"))
    if explorer:
        socials.append({"kind": "explorer", "label": "Explorer",
                        "handle": None, "url": explorer})

    platforms = {k: v for k, v in (d.get("platforms") or {}).items()
                 if isinstance(k, str) and isinstance(v, str) and v.strip()}
    community = d.get("community_data") or {}
    developer = d.get("developer_data") or {}
    findings = []

    def finding(level, message):
        findings.append({"level": level, "message": message})

    if logo["large"] or logo["small"]:
        finding("positive", "logo present on the CoinGecko record")
    else:
        finding("warning", "no logo on the CoinGecko record: "
                           "copycat tokens are harder to tell apart")
    if website:
        finding("positive", f"official website listed: {website}")
    else:
        finding("warning", "no official website listed on CoinGecko: "
                           "nothing official to verify this token against")
    if socials:
        names = ", ".join(s["label"] for s in socials)
        finding("positive", f"social channels listed: {names}")
    else:
        finding("warning", "no social channels listed on CoinGecko: "
                           "impersonation risk, no official account to check")
    if mint and platforms.get("solana") and platforms["solana"] != mint:
        finding("warning", "Solana contract on the coin record differs "
                           "from the mint being checked; verify the mint")

    return {
        "logo": logo,
        "website": website,
        "socials": socials,
        "categories": [c for c in (d.get("categories") or []) if isinstance(c, str)],
        "genesis_date": d.get("genesis_date") if isinstance(d.get("genesis_date"), str) else None,
        "market_cap_rank": _int_or_none(d.get("market_cap_rank")),
        "hashing_algorithm": d.get("hashing_algorithm") or None,
        "platforms": platforms,
        "description": _description_snippet(d.get("description")),
        "community": {
            "twitter_followers": _int_or_none(community.get("twitter_followers")),
            "telegram_users": _int_or_none(community.get("telegram_channel_user_count")),
            "reddit_subscribers": _int_or_none(community.get("reddit_subscribers")),
            "facebook_likes": _int_or_none(community.get("facebook_likes")),
        },
        "developer": {
            "forks": _int_or_none(developer.get("forks")),
            "stars": _int_or_none(developer.get("stars")),
            "subscribers": _int_or_none(developer.get("subscribers")),
            "total_issues": _int_or_none(developer.get("total_issues")),
            "closed_issues": _int_or_none(developer.get("closed_issues")),
            "pull_requests_merged": _int_or_none(developer.get("pull_requests_merged")),
            "commits_4_weeks": _int_or_none(developer.get("commit_count_4_weeks")),
        },
        "sentiment_up_pct": d.get("sentiment_votes_up_percentage")
            if isinstance(d.get("sentiment_votes_up_percentage"), (int, float)) else None,
        "watchlist_users": _int_or_none(d.get("watchlist_portfolio_users")),
        "findings": findings,
        "source": "coin",
    }


def analyze(client: CoinGeckoClient, query: str, days: int = 30) -> Report:
    if not 1 <= days <= 365:
        raise ValueError("days must be between 1 and 365")
    rep = Report(query=query)
    risk = 0
    checks = 0

    def flag(points: int, rule: str, message: str) -> None:
        nonlocal risk
        risk += points
        rep.score_breakdown.append({"rule": rule, "points": points})
        rep.red_flags.append(message)

    # --- resolve the token --------------------------------------------------
    if looks_like_solana_mint(query):
        rep.mint = query.strip()
        by_contract = client.coin_by_contract(rep.mint)
        if by_contract.ok:
            rep.coin_id = by_contract.data.get("id")
    else:
        found = client.search(query)
        if found.ok:
            coins = [c for c in (found.data.get("coins") or []) if isinstance(c, dict)]
            if coins:
                # Search ranking is not identity: prefer an exact symbol,
                # id, or name match over the first ranked result, and say
                # so when several coins share the exact symbol.
                q = query.strip().lower()
                # Tier exact matches: symbol > id > name. A name-only
                # match must not beat an exact-symbol coin ranked lower.
                chosen = coins[0]
                for field in ("symbol", "id", "name"):
                    tier = [c for c in coins
                            if isinstance(c.get(field), str)
                            and c[field].lower() == q]
                    if tier:
                        chosen = tier[0]
                        break
                rep.coin_id = chosen.get("id")
                same_symbol = [c for c in coins
                               if (c.get("symbol") or "").lower() == q]
                if len(same_symbol) > 1:
                    rep.unknowns.append(
                        f"symbol {query.strip().upper()} matches "
                        f"{len(same_symbol)} CoinGecko coins; resolved to "
                        f"{rep.coin_id} by search rank - verify the mint")

    coin = client.coin(rep.coin_id) if rep.coin_id else None
    md = {}
    if coin and coin.ok:
        d = coin.data
        rep.name = d.get("name") or rep.name
        rep.symbol = (d.get("symbol") or rep.symbol).upper()
        md = d.get("market_data") or {}
        platforms = d.get("platforms") or {}
        if not rep.mint and platforms.get("solana"):
            rep.mint = platforms["solana"]
        categories = d.get("categories") or []
        rep.identity = extract_identity(d, rep.mint)
        for f in rep.identity["findings"]:
            if f["level"] == "positive":
                rep.positives.append("identity: " + f["message"])
            else:
                rep.unknowns.append("identity: " + f["message"])
    else:
        categories = []
        rep.unknowns.append("CoinGecko coin record not resolved from the query")

    # Independent endpoint calls run concurrently: once the token is
    # resolved, price history and the three onchain views do not depend
    # on each other. Results are consumed below in the original order,
    # so metrics/flags/provenance semantics are unchanged; only wall
    # time drops (previously 4 sequential round trips, each up to the
    # 20s timeout plus retries). Category comparables stay sequential:
    # they are a fallback chain, and firing all four would waste quota.
    prefetched = {}
    jobs = {}
    if rep.coin_id:
        jobs["chart"] = lambda: client.market_chart(rep.coin_id, days=days)
    if rep.mint:
        jobs["token"] = lambda: client.onchain_token(rep.mint)
        jobs["pools"] = lambda: client.onchain_pools(rep.mint)
        jobs["holders"] = lambda: client.onchain_top_holders(rep.mint)
    if len(jobs) > 1:
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            futures = {key: pool.submit(fn) for key, fn in jobs.items()}
            prefetched = {key: fut.result() for key, fut in futures.items()}
    else:
        prefetched = {key: fn() for key, fn in jobs.items()}

    def num(key):
        entry = md.get(key)
        v = entry.get("usd") if isinstance(entry, dict) else None
        # json.loads accepts NaN/Infinity literals; non-finite figures
        # must degrade to unknown, never score as safe.
        return v if isinstance(v, (int, float)) and math.isfinite(v) else None

    price, mcap, volume = num("current_price"), num("market_cap"), num("total_volume")
    fdv = num("fully_diluted_valuation")
    if price is not None:
        rep.metrics.append(Metric("Price", _usd(price), "coin"))
    if mcap is not None:
        rep.metrics.append(Metric("Market cap", _usd(mcap), "coin"))
        checks += 1
        if mcap < 1_000_000:
            flag(25, "micro market cap", f"micro market cap ({_usd(mcap)}): exit liquidity is fragile")
        elif mcap < 10_000_000:
            flag(12, "small market cap", f"small market cap ({_usd(mcap)})")
        else:
            rep.positives.append(f"market cap {_usd(mcap)} is above micro-cap range")
    if volume is not None:
        rep.metrics.append(Metric("24h volume", _usd(volume), "coin"))
        if mcap:
            ratio = volume / mcap
            rep.metrics.append(Metric("Volume / market cap (24h)", f"{ratio:.3f}", "coin (derived)"))
            checks += 1
            if ratio < 0.01:
                flag(20, "volume under 1% of market cap", "24h volume under 1% of market cap: thin trading, price easily moved")
            elif ratio > 1.0:
                flag(10, "volume exceeds market cap", "24h volume exceeds market cap: churn/wash-trading pattern possible")
            else:
                rep.positives.append("volume/market-cap ratio in a normal trading range")
    if fdv and mcap:
        rep.metrics.append(Metric("Fully diluted valuation", _usd(fdv), "coin"))
        checks += 1
        if fdv > 3 * mcap:
            flag(12, "FDV over 3x market cap", f"FDV is {fdv/mcap:.1f}x market cap: large unlocked supply overhang")

    for label, key in (("24h change", "price_change_percentage_24h"),
                       ("7d change", "price_change_percentage_7d"),
                       ("30d change", "price_change_percentage_30d")):
        v = md.get(key)
        if isinstance(v, (int, float)):
            rep.metrics.append(Metric(label, _pct(v), "coin"))

    ath_change = (md.get("ath_change_percentage") or {}).get("usd")
    if isinstance(ath_change, (int, float)):
        rep.metrics.append(Metric("Distance from ATH", _pct(ath_change), "coin"))
        checks += 1
        if ath_change < -90:
            flag(10, "more than 90% below ATH", "more than 90% below all-time high")

    # --- price history / volatility ----------------------------------------
    if rep.coin_id:
        chart = prefetched["chart"]
        if chart.ok:
            vol = daily_volatility_pct(chart.data.get("prices") or [])
            if vol is not None:
                rep.metrics.append(Metric(f"Daily volatility ({days}d)", f"{vol:.2f}%", "market_chart (derived)"))
                checks += 1
                if vol > 15:
                    flag(20, "extreme daily volatility", f"extreme daily volatility ({vol:.1f}% std-dev of daily returns)")
                elif vol > 8:
                    flag(10, "high daily volatility", f"high daily volatility ({vol:.1f}%)")
                else:
                    rep.positives.append(f"daily volatility {vol:.1f}% is within normal crypto range")
        else:
            rep.unknowns.append(f"price history unavailable ({chart.error})")

    # --- Solana onchain: liquidity + holders -------------------------------
    if rep.mint:
        # The token endpoint reports total_reserve_in_usd across all pools.
        # Summing the pools page understates liquidity: that page holds
        # only the first 20 pools and is not sorted by reserve (verified
        # live on BONK, 2026-12-12: page sum $720,776 vs total reserve
        # $1,297,058). Prefer the total; fall back to the page sum and
        # label it a lower bound.
        token = prefetched["token"]
        token_attrs = {}
        if token.ok and isinstance(token.data, dict):
            token_attrs = ((token.data.get("data") or {}).get("attributes") or {})
        total_reserve = None
        try:
            total_reserve = float(token_attrs.get("total_reserve_in_usd"))
        except (TypeError, ValueError):
            pass
        if total_reserve is not None and total_reserve <= 0:
            total_reserve = None

        # Cross-check identity and price between the market record and
        # the onchain record: two CoinGecko views of the same token
        # should agree. Disagreement is reported, never averaged away.
        onchain_coin_id = token_attrs.get("coingecko_coin_id")
        if onchain_coin_id and rep.coin_id and onchain_coin_id != rep.coin_id:
            rep.unknowns.append(
                f"identity mismatch: market record is {rep.coin_id} but the "
                f"onchain record names {onchain_coin_id}; verify the mint")
        try:
            onchain_price = float(token_attrs.get("price_usd"))
        except (TypeError, ValueError):
            onchain_price = None
        if onchain_price and price:
            checks += 1
            diff_pct = abs(onchain_price - price) / price * 100
            rep.metrics.append(Metric("Onchain vs market price difference",
                                      f"{diff_pct:.2f}%", "onchain_token + coin (derived)"))
            if diff_pct > 10:
                rep.unknowns.append(
                    f"onchain price differs from market price by {diff_pct:.1f}%: "
                    "one of the two records is stale or the token is misresolved")
            else:
                rep.positives.append(
                    f"onchain and market prices agree within {diff_pct:.2f}%")

        pools = prefetched["pools"]
        page_reserves = []
        pool_rows = []
        if pools.ok and isinstance(pools.data, dict):
            pool_rows = pools.data.get("data") or []
            for it in pool_rows:
                attrs = it.get("attributes") or {}
                try:
                    r = float(attrs.get("reserve_in_usd"))
                except (TypeError, ValueError):
                    continue
                if r > 0:
                    page_reserves.append(r)

        if total_reserve is not None:
            total_liq, liq_source = total_reserve, "onchain_token"
            rep.metrics.append(Metric("DEX liquidity (all pools, total reserve)",
                                      _usd(total_liq), liq_source))
        elif page_reserves:
            total_liq, liq_source = sum(page_reserves), "onchain_pools"
            rep.metrics.append(Metric("DEX liquidity (first pools page sum, lower bound)",
                                      _usd(total_liq), liq_source))
            rep.unknowns.append(
                "total reserve unavailable; liquidity is the first pools "
                "page sum and understates the true total")
        else:
            total_liq = None

        if pool_rows:
            rep.metrics.append(Metric("Pools in first page", str(len(pool_rows)),
                                      "onchain_pools"))
            if page_reserves:
                largest_share = max(page_reserves) / sum(page_reserves) * 100
                rep.metrics.append(Metric("Largest pool share of page reserves",
                                          f"{largest_share:.1f}%", "onchain_pools (derived)"))
                if len(page_reserves) >= 2 and largest_share > 80:
                    flag(10, "single-pool liquidity dominance",
                         f"largest pool holds {largest_share:.1f}% of page reserves: "
                         "exit depends on one pool")

        if total_liq is not None:
            checks += 1
            if total_liq < 50_000:
                flag(30, "DEX liquidity under $50K",
                     f"DEX liquidity only {_usd(total_liq)}: a single mid-size sell can collapse price")
            elif total_liq < 250_000:
                flag(15, "thin DEX liquidity", f"thin DEX liquidity ({_usd(total_liq)})")
            else:
                rep.positives.append(f"DEX liquidity {_usd(total_liq)} (source: {liq_source})")
            if mcap and total_liq / mcap < 0.02:
                flag(10, "liquidity under 2% of market cap",
                     "liquidity under 2% of market cap: quoted cap is not exitable")
            if mcap:
                rep.metrics.append(Metric("Liquidity / market cap",
                                          f"{total_liq / mcap * 100:.2f}%",
                                          f"{liq_source} + coin (derived)"))
        elif pools.ok or token.ok:
            rep.unknowns.append("onchain endpoints returned no reserve figures")
        else:
            rep.unknowns.append(f"DEX pool liquidity unavailable ({pools.error}); "
                                "Analyst key unlocks onchain endpoints")

        holders = prefetched["holders"]
        if holders.ok:
            # Live shape: data.attributes.holders[] with percentage on each
            # row. A list-shaped data[] of {attributes: {percentage}} is
            # also accepted so older fixtures keep working.
            payload = holders.data.get("data")
            if isinstance(payload, dict):
                rows = (payload.get("attributes") or {}).get("holders") or []
            elif isinstance(payload, list):
                rows = payload
            else:
                rows = []
            shares = []
            for r in rows:
                if not isinstance(r, dict):
                    continue
                a = r.get("attributes") or {}
                p_ = r.get("percentage", a.get("percentage"))
                try:
                    share = float(p_)
                except (TypeError, ValueError):
                    continue
                if math.isfinite(share) and 0 <= share <= 100:
                    shares.append(share)
            shares = sorted(shares, reverse=True)[:10]  # endpoint order is not trusted
            if shares:
                top10 = sum(shares)
                rep.metrics.append(Metric("Top-10 holder share", f"{top10:.2f}%", "onchain_top_holders"))
                rep.metrics.append(Metric("Largest single holder share", f"{max(shares):.2f}%",
                                          "onchain_top_holders"))
                if top10 > 100:
                    rep.unknowns.append(
                        f"holder percentages sum to {top10:.1f}%, above 100%: "
                        "endpoint data is internally inconsistent")
                checks += 1
                if top10 > 50:
                    flag(25, "top-10 holders over 50%",
                         f"top 10 holders control {top10:.1f}% of supply: coordinated dump risk")
                elif top10 > 30:
                    flag(12, "top-10 holders over 30%",
                         f"elevated holder concentration (top 10 = {top10:.1f}%)")
                else:
                    rep.positives.append(f"top-10 holder share {top10:.1f}% shows no extreme concentration")
            else:
                rep.unknowns.append("holder endpoint returned no percentages")
        else:
            rep.unknowns.append(f"holder concentration unavailable ({holders.error}); "
                                "needs Analyst-plan onchain access")
    else:
        rep.unknowns.append("no Solana mint resolved: onchain liquidity/holder checks skipped")

    # --- same-category comparables -----------------------------------------
    if categories:
        # coin.categories holds display names; /coins/markets wants the slug.
        # prefer specific categories (meme, sector) over generic ecosystem
        # buckets, and drop stablecoins + the token itself from comparables.
        def _specificity(name: str) -> int:
            n = name.lower()
            if "meme" in n:
                return 0
            if "stablecoin" in n or "ecosystem" in n or "wrapped" in n:
                return 3
            return 1

        ordered = sorted(categories, key=_specificity)
        stable = {"usdt", "usdc", "dai", "usds", "usde", "pyusd", "fdusd", "usdg", "tusd", "usdd"}
        comp = None
        used_cat = None
        rows = []
        for cat_name in ordered[:4]:
            attempt = client.category_markets(_category_slug(cat_name), per_page=15)
            if attempt.ok and isinstance(attempt.data, list) and attempt.data:
                rows = [r for r in attempt.data
                        if r.get("id") != rep.coin_id
                        and (r.get("symbol") or "").lower() not in stable
                        and "wrapped" not in (r.get("name") or "").lower()
                        and "stablecoin" not in (r.get("name") or "").lower()]
                if rows:
                    comp, used_cat = attempt, cat_name
                    break
            comp = attempt
        if comp is not None and comp.ok and rows:
            for row in rows[:5]:
                rep.comparables.append(
                    f"{row.get('name')} ({(row.get('symbol') or '').upper()}): "
                    f"mcap {_usd(row.get('market_cap'))}, 24h {_pct(row.get('price_change_percentage_24h'))}")
            rep.metrics.append(Metric("Category", used_cat, "coin"))
        else:
            err = comp.error if comp is not None else "no category"
            rep.unknowns.append(f"category comparables unavailable ({err})")

    # --- verdict -------------------------------------------------------------
    rep.checks_run = checks
    if 0 < checks < 4:
        rep.unknowns.append(
            f"low coverage: only {checks} of {rep.checks_possible} checks "
            "could run; a clean verdict on thin evidence is not safety")
    if checks == 0:
        rep.verdict = "INSUFFICIENT DATA"
        rep.risk_score = None
    else:
        rep.risk_score = min(risk, 100)
        if rep.risk_score >= 50:
            rep.verdict = "HIGH RISK - avoid without deeper onchain review"
        elif rep.risk_score >= 25:
            rep.verdict = "ELEVATED RISK - proceed only with position-size discipline"
        elif checks < 4:
            rep.verdict = "INSUFFICIENT DATA - partial coverage, no clean verdict"
        else:
            rep.verdict = "NO MAJOR RED FLAGS IN AVAILABLE DATA"
    return rep
