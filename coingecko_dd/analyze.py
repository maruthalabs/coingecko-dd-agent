"""Due-diligence analysis: transparent rules over CoinGecko data.

Every metric records the endpoint that produced it. Anything the data does
not establish is listed under `unknowns` instead of being guessed.
"""
from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass, field
from typing import Optional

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
    coin_id: Optional[str] = None
    mint: Optional[str] = None
    metrics: list = field(default_factory=list)
    red_flags: list = field(default_factory=list)
    positives: list = field(default_factory=list)
    unknowns: list = field(default_factory=list)
    comparables: list = field(default_factory=list)
    verdict: str = "INSUFFICIENT DATA"
    risk_score: Optional[int] = None  # 0 (lowest risk) .. 100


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


def daily_volatility_pct(prices: list) -> Optional[float]:
    """Std-dev of daily log returns, in percent, from [ts_ms, price] pairs.

    market_chart returns sub-daily points for short windows, so prices are
    first reduced to one close per UTC day (last point of each day).
    """
    by_day = {}
    for p in prices or []:
        if p and len(p) > 1 and p[1]:
            by_day[int(p[0]) // 86_400_000] = p[1]
    closes = [by_day[d] for d in sorted(by_day)]
    if len(closes) < 3:
        return None
    returns = [math.log(b / a) for a, b in zip(closes, closes[1:]) if a > 0 and b > 0]
    if len(returns) < 2:
        return None
    return statistics.pstdev(returns) * 100


def _category_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug


def analyze(client: CoinGeckoClient, query: str, days: int = 30) -> Report:
    rep = Report(query=query)
    risk = 0
    checks = 0

    # --- resolve the token --------------------------------------------------
    if looks_like_solana_mint(query):
        rep.mint = query.strip()
        by_contract = client.coin_by_contract(rep.mint)
        if by_contract.ok:
            rep.coin_id = by_contract.data.get("id")
    else:
        found = client.search(query)
        if found.ok:
            coins = found.data.get("coins") or []
            solana_coins = [c for c in coins]
            if solana_coins:
                rep.coin_id = solana_coins[0].get("id")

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
    else:
        categories = []
        rep.unknowns.append("CoinGecko coin record not resolved from the query")

    def num(key):
        v = (md.get(key) or {}).get("usd")
        return v if isinstance(v, (int, float)) else None

    price, mcap, volume = num("current_price"), num("market_cap"), num("total_volume")
    fdv = num("fully_diluted_valuation")
    if price is not None:
        rep.metrics.append(Metric("Price", _usd(price), "coin"))
    if mcap is not None:
        rep.metrics.append(Metric("Market cap", _usd(mcap), "coin"))
        checks += 1
        if mcap < 1_000_000:
            risk += 25
            rep.red_flags.append(f"micro market cap ({_usd(mcap)}): exit liquidity is fragile")
        elif mcap < 10_000_000:
            risk += 12
            rep.red_flags.append(f"small market cap ({_usd(mcap)})")
        else:
            rep.positives.append(f"market cap {_usd(mcap)} is above micro-cap range")
    if volume is not None:
        rep.metrics.append(Metric("24h volume", _usd(volume), "coin"))
        if mcap:
            ratio = volume / mcap
            rep.metrics.append(Metric("Volume / market cap (24h)", f"{ratio:.3f}", "coin (derived)"))
            checks += 1
            if ratio < 0.01:
                risk += 20
                rep.red_flags.append("24h volume under 1% of market cap: thin trading, price easily moved")
            elif ratio > 1.0:
                risk += 10
                rep.red_flags.append("24h volume exceeds market cap: churn/wash-trading pattern possible")
            else:
                rep.positives.append("volume/market-cap ratio in a normal trading range")
    if fdv and mcap:
        rep.metrics.append(Metric("Fully diluted valuation", _usd(fdv), "coin"))
        checks += 1
        if fdv > 3 * mcap:
            risk += 12
            rep.red_flags.append(f"FDV is {fdv/mcap:.1f}x market cap: large unlocked supply overhang")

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
            risk += 10
            rep.red_flags.append("more than 90% below all-time high")

    # --- price history / volatility ----------------------------------------
    if rep.coin_id:
        chart = client.market_chart(rep.coin_id, days=days)
        if chart.ok:
            vol = daily_volatility_pct(chart.data.get("prices") or [])
            if vol is not None:
                rep.metrics.append(Metric(f"Daily volatility ({days}d)", f"{vol:.2f}%", "market_chart (derived)"))
                checks += 1
                if vol > 15:
                    risk += 20
                    rep.red_flags.append(f"extreme daily volatility ({vol:.1f}% std-dev of daily returns)")
                elif vol > 8:
                    risk += 10
                    rep.red_flags.append(f"high daily volatility ({vol:.1f}%)")
                else:
                    rep.positives.append(f"daily volatility {vol:.1f}% is within normal crypto range")
        else:
            rep.unknowns.append(f"price history unavailable ({chart.error})")

    # --- Solana onchain: liquidity + holders -------------------------------
    if rep.mint:
        pools = client.onchain_pools(rep.mint)
        if pools.ok:
            items = pools.data.get("data") or []
            reserves = []
            for it in items:
                attrs = it.get("attributes") or {}
                r = attrs.get("reserve_in_usd")
                try:
                    reserves.append(float(r))
                except (TypeError, ValueError):
                    pass
            if reserves:
                total_liq = sum(reserves)
                rep.metrics.append(Metric("DEX liquidity (largest pools page)", _usd(total_liq), "onchain_pools"))
                rep.metrics.append(Metric("Pools found", str(len(items)), "onchain_pools"))
                checks += 1
                if total_liq < 50_000:
                    risk += 30
                    rep.red_flags.append(f"DEX liquidity only {_usd(total_liq)}: a single mid-size sell can collapse price")
                elif total_liq < 250_000:
                    risk += 15
                    rep.red_flags.append(f"thin DEX liquidity ({_usd(total_liq)})")
                else:
                    rep.positives.append(f"DEX liquidity {_usd(total_liq)} across {len(items)} pools")
                if mcap and total_liq / mcap < 0.02:
                    risk += 10
                    rep.red_flags.append("liquidity under 2% of market cap: quoted cap is not exitable")
            else:
                rep.unknowns.append("pools returned without reserve figures")
        else:
            rep.unknowns.append(f"DEX pool liquidity unavailable ({pools.error}); "
                                "Analyst key unlocks onchain endpoints")

        holders = client.onchain_top_holders(rep.mint)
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
            for r in rows[:10]:
                if not isinstance(r, dict):
                    continue
                a = r.get("attributes") or {}
                p = r.get("percentage", a.get("percentage"))
                try:
                    shares.append(float(p))
                except (TypeError, ValueError):
                    pass
            if shares:
                top10 = sum(shares)
                rep.metrics.append(Metric("Top-10 holder share", f"{top10:.2f}%", "onchain_top_holders"))
                checks += 1
                if top10 > 50:
                    risk += 25
                    rep.red_flags.append(f"top 10 holders control {top10:.1f}% of supply: coordinated dump risk")
                elif top10 > 30:
                    risk += 12
                    rep.red_flags.append(f"elevated holder concentration (top 10 = {top10:.1f}%)")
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
    if checks == 0:
        rep.verdict = "INSUFFICIENT DATA"
        rep.risk_score = None
    else:
        rep.risk_score = min(risk, 100)
        if rep.risk_score >= 50:
            rep.verdict = "HIGH RISK - avoid without deeper onchain review"
        elif rep.risk_score >= 25:
            rep.verdict = "ELEVATED RISK - proceed only with position-size discipline"
        else:
            rep.verdict = "NO MAJOR RED FLAGS IN AVAILABLE DATA"
    return rep
