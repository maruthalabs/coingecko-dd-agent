# Token due-diligence memo: Bonk (BONK)

- Query: `BONK`
- Solana mint: `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`
- CoinGecko id: `bonk`
- Generated: 2026-12-12 03:23 UTC

## Verdict: ELEVATED RISK - proceed only with position-size discipline (risk score 32/100)

Coverage: 8 of 8 checks ran on retrieved data. Missing checks are listed under Unknowns, never scored as safe.

## Risk score breakdown (points per rule)

- more than 90% below ATH: +10
- liquidity under 2% of market cap: +10
- top-10 holders over 30%: +12
- total: 32/100

## Figures (each tied to its endpoint)

| Metric | Value | Source endpoint |
|---|---|---|
| Price | $1.92e-06 | coin |
| Market cap | $168.55M | coin |
| 24h volume | $13.14M | coin |
| Volume / market cap (24h) | 0.078 | coin (derived) |
| Fully diluted valuation | $168.55M | coin |
| 24h change | +3.49% | coin |
| 7d change | +13.13% | coin |
| 30d change | -29.42% | coin |
| Distance from ATH | -96.71% | coin |
| Daily volatility (30d) | 5.69% | market_chart (derived) |
| Onchain vs market price difference | 0.25% | onchain_token + coin (derived) |
| DEX liquidity (all pools, total reserve) | $1.30M | onchain_token |
| Pools in first page | 20 | onchain_pools |
| Largest pool share of page reserves | 26.7% | onchain_pools (derived) |
| Liquidity / market cap | 0.77% | onchain_token + coin (derived) |
| Top-10 holder share | 40.39% | onchain_top_holders |
| Largest single holder share | 10.62% | onchain_top_holders |
| Category | GMCI Meme Index | coin |

## Red flags

- more than 90% below all-time high
- liquidity under 2% of market cap: quoted cap is not exitable
- elevated holder concentration (top 10 = 40.4%)

## Positive signals

- market cap $168.55M is above micro-cap range
- volume/market-cap ratio in a normal trading range
- daily volatility 5.7% is within normal crypto range
- onchain and market prices agree within 0.25%
- DEX liquidity $1.30M (source: onchain_token)

## Same-category comparables (category_markets)

- Dogecoin (DOGE): mcap $7.48B, 24h +1.35%
- Shiba Inu (SHIB): mcap $1.90B, 24h +0.33%
- Pepe (PEPE): mcap $1.52B, 24h -1.00%
- FLOKI (FLOKI): mcap $136.87M, 24h +0.93%
- dogwifhat (WIF): mcap $114.32M, 24h -0.64%

## Unknowns (not established by the data retrieved)

- symbol BONK matches 4 CoinGecko coins; resolved to bonk by search rank - verify the mint

## Sources

- `search`: https://pro-api.coingecko.com/api/v3/search?query=BONK -> 200
- `coin`: https://pro-api.coingecko.com/api/v3/coins/bonk?localization=false&tickers=false&market_data=true&community_data=false&developer_data=false&sparkline=false -> 200
- `market_chart`: https://pro-api.coingecko.com/api/v3/coins/bonk/market_chart?vs_currency=usd&days=30 -> 200
- `onchain_token`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 -> 200
- `onchain_pools`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/pools -> 200
- `onchain_top_holders`: https://pro-api.coingecko.com/api/v3/onchain/networks/solana/tokens/DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263/top_holders -> 200
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=meme&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 404 (HTTP 404)
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=solana-meme&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 404 (HTTP 404)
- `category_markets`: https://pro-api.coingecko.com/api/v3/coins/markets?vs_currency=usd&category=gmci-meme-index&order=market_cap_desc&per_page=15&page=1&sparkline=false -> 200

---
Data powered by CoinGecko (https://www.coingecko.com); on-chain data powered by CoinGecko API. This memo is research tooling output, not financial advice. Risk scoring is a transparent rule set over the figures above; it does not audit the token's program code, mint/freeze authorities beyond what the listed endpoints return, or off-chain claims.
