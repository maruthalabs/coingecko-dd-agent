# Token due-diligence memo: Slerf [OLD] (SLERF)

- Query: `SLERF`
- Solana mint: `7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3`
- CoinGecko id: `slerf`
- Generated: 2026-12-12 03:23 UTC

## Verdict: HIGH RISK - avoid without deeper onchain review (risk score 87/100)

Coverage: 8 of 8 checks ran on retrieved data. Missing checks are listed under Unknowns, never scored as safe.

## Risk score breakdown (points per rule)

- small market cap: +12
- volume under 1% of market cap: +20
- more than 90% below ATH: +10
- extreme daily volatility: +20
- top-10 holders over 50%: +25
- total: 87/100

## Figures (each tied to its endpoint)

| Metric | Value | Source endpoint |
|---|---|---|
| Price | $0.0112 | coin |
| Market cap | $5.60M | coin |
| 24h volume | $50.78 | coin |
| Volume / market cap (24h) | 0.000 | coin (derived) |
| Fully diluted valuation | $5.60M | coin |
| 24h change | -1.15% | coin |
| 7d change | +3.74% | coin |
| 30d change | -30.53% | coin |
| Distance from ATH | -99.14% | coin |
| Daily volatility (30d) | 106.17% | market_chart (derived) |
| Onchain vs market price difference | 0.31% | onchain_token + coin (derived) |
| DEX liquidity (all pools, total reserve) | $5.79M | onchain_token |
| Pools in first page | 20 | onchain_pools |
| Largest pool share of page reserves | 84.3% | onchain_pools (derived) |
| Liquidity / market cap | 103.30% | onchain_token + coin (derived) |
| Top-10 holder share | 94.79% | onchain_top_holders |
| Largest single holder share | 87.10% | onchain_top_holders |
| Category | Solana Ecosystem | coin |

## Red flags

- small market cap ($5.60M)
- 24h volume under 1% of market cap: thin trading, price easily moved
- more than 90% below all-time high
- extreme daily volatility (106.2% std-dev of daily returns)
- top 10 holders control 94.8% of supply: coordinated dump risk

## Positive signals

- onchain and market prices agree within 0.31%
- DEX liquidity $5.79M (source: onchain_token)

## Same-category comparables (category_markets)

- Solana (SOL): mcap $34.12B, 24h -0.67%
- Chainlink (LINK): mcap $5.53B, 24h +0.99%
- Circle USYC (USYC): mcap $2.52B, 24h +0.04%
- Ondo US Dollar Yield (USDY): mcap $2.36B, 24h -0.06%
- BlackRock USD Institutional Digital Liquidity Fund (BUIDL): mcap $2.08B, 24h +0.00%

## Unknowns (not established by the data retrieved)

- symbol SLERF matches 2 CoinGecko coins; resolved to slerf by search rank - verify the mint

## Sources

- `search`: https://pro-api.coingecko.com/api/v3/search?query=SLERF -> 200
- `coin`: https://pro-api.coingecko.com/api/v3/coins/slerf?localization=false&tickers=false&market_data=true&community_data=false&developer_data=false&sparkline=false -> 200
- `market_chart`: https://pro-api.coingecko.com/api/v3/coins/slerf/market_chart?vs_currency=usd&days=30 -> 200
- `onchain_token`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3 -> 200
- `onchain_pools`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3/pools -> 200
- `onchain_top_holders`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3/top_holders -> 200
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=meme&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 404 (HTTP 404)
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=solana-meme&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 404 (HTTP 404)
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=solana-ecosystem&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 200

---
Data powered by CoinGecko (https://www.coingecko.com); on-chain data powered by CoinGecko API. This memo is research tooling output, not financial advice. Risk scoring is a transparent rule set over the figures above; it does not audit the token's program code, mint/freeze authorities beyond what the listed endpoints return, or off-chain claims.
