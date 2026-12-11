# Token due-diligence memo: Slerf [OLD] (SLERF)

- Query: `SLERF`
- Solana mint: `7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3`
- CoinGecko id: `slerf`
- Generated: 2026-12-11 14:15 UTC

## Verdict: HIGH RISK - avoid without deeper onchain review (risk score 87/100)

## Figures (each tied to its endpoint)

| Metric | Value | Source endpoint |
|---|---|---|
| Price | $0.0112 | coin |
| Market cap | $5.60M | coin |
| 24h volume | $66.95 | coin |
| Volume / market cap (24h) | 0.000 | coin (derived) |
| Fully diluted valuation | $5.60M | coin |
| 24h change | -4.76% | coin |
| 7d change | -13.92% | coin |
| 30d change | -31.62% | coin |
| Distance from ATH | -99.14% | coin |
| Daily volatility (30d) | 106.17% | market_chart (derived) |
| DEX liquidity (largest pools page) | $11.54M | onchain_pools |
| Pools found | 20 | onchain_pools |
| Top-10 holder share | 94.79% | onchain_top_holders |
| Category | Solana Ecosystem | coin |

## Red flags

- small market cap ($5.60M)
- 24h volume under 1% of market cap: thin trading, price easily moved
- more than 90% below all-time high
- extreme daily volatility (106.2% std-dev of daily returns)
- top 10 holders control 94.8% of supply: coordinated dump risk

## Positive signals

- DEX liquidity $11.54M across 20 pools

## Same-category comparables (category_markets)

- Solana (SOL): mcap $33.96B, 24h -5.15%
- Chainlink (LINK): mcap $5.39B, 24h -4.94%
- Circle USYC (USYC): mcap $2.37B, 24h +0.04%
- Ondo US Dollar Yield (USDY): mcap $2.36B, 24h +0.03%
- USD1 (USD1): mcap $2.08B, 24h +0.04%

## Unknowns (not established by the data retrieved)

- none

## Sources

- `search`: https://pro-api.coingecko.com/api/v3/search?query=SLERF -> 200
- `coin`: https://pro-api.coingecko.com/api/v3/coins/slerf?localization=false&tickers=false&market_data=true&community_data=false&developer_data=false&sparkline=false -> 200
- `market_chart`: https://pro-api.coingecko.com/api/v3/coins/slerf/market_chart?vs_currency=usd&days=30 -> 200
- `onchain_pools`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3/pools -> 200
- `onchain_top_holders`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3/top_holders -> 200
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=meme&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 404 (HTTP 404)
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=solana-meme&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 404 (HTTP 404)
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=solana-ecosystem&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 200

---
Data powered by CoinGecko (https://www.coingecko.com); on-chain data powered by CoinGecko API. This memo is research tooling output, not financial advice. Risk scoring is a transparent rule set over the figures above; it does not audit the token's program code, mint/freeze authorities beyond what the listed endpoints return, or off-chain claims.
