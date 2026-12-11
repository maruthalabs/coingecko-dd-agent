# Token due-diligence memo: Bonk (BONK)

- Query: `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`
- Solana mint: `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`
- CoinGecko id: `bonk`
- Generated: 2026-12-11 14:15 UTC

## Verdict: ELEVATED RISK - proceed only with position-size discipline (risk score 32/100)

## Figures (each tied to its endpoint)

| Metric | Value | Source endpoint |
|---|---|---|
| Price | $1.85e-06 | coin |
| Market cap | $162.89M | coin |
| 24h volume | $12.98M | coin |
| Volume / market cap (24h) | 0.080 | coin (derived) |
| Fully diluted valuation | $162.89M | coin |
| 24h change | -2.06% | coin |
| 7d change | -8.14% | coin |
| 30d change | -34.99% | coin |
| Distance from ATH | -96.82% | coin |
| Daily volatility (30d) | 5.65% | market_chart (derived) |
| DEX liquidity (largest pools page) | $687.8K | onchain_pools |
| Pools found | 20 | onchain_pools |
| Top-10 holder share | 40.40% | onchain_top_holders |
| Category | GMCI Meme Index | coin |

## Red flags

- more than 90% below all-time high
- liquidity under 2% of market cap: quoted cap is not exitable
- elevated holder concentration (top 10 = 40.4%)

## Positive signals

- market cap $162.89M is above micro-cap range
- volume/market-cap ratio in a normal trading range
- daily volatility 5.6% is within normal crypto range
- DEX liquidity $687.8K across 20 pools

## Same-category comparables (category_markets)

- Dogecoin (DOGE): mcap $7.34B, 24h -3.41%
- Shiba Inu (SHIB): mcap $1.89B, 24h -2.49%
- Pepe (PEPE): mcap $1.47B, 24h -4.84%
- FLOKI (FLOKI): mcap $135.42M, 24h -2.06%
- dogwifhat (WIF): mcap $114.72M, 24h -3.59%

## Unknowns (not established by the data retrieved)

- none

## Sources

- `coin_by_contract`: https://pro-api.coingecko.com/api/v3/coins/solana/contract/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 -> 200
- `coin`: https://pro-api.coingecko.com/api/v3/coins/bonk?localization=false&tickers=false&market_data=true&community_data=false&developer_data=false&sparkline=false -> 200
- `market_chart`: https://pro-api.coingecko.com/api/v3/coins/bonk/market_chart?vs_currency=usd&days=30 -> 200
- `onchain_pools`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/pools -> 200
- `onchain_top_holders`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/top_holders -> 200
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=meme&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 404 (HTTP 404)
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=solana-meme&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 404 (HTTP 404)
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=gmci-meme-index&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 200

---
Data powered by CoinGecko (https://www.coingecko.com); on-chain data powered by CoinGecko API. This memo is research tooling output, not financial advice. Risk scoring is a transparent rule set over the figures above; it does not audit the token's program code, mint/freeze authorities beyond what the listed endpoints return, or off-chain claims.
