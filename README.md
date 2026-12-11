# Solana Token Due-Diligence Agent

Give it a Solana mint address or a symbol. It pulls live CoinGecko market
and onchain data and writes a short due-diligence memo in which every
figure names the endpoint that produced it, red flags are stated with
their evidence, and anything the data cannot establish is listed as an
explicit unknown instead of being guessed.

Built for the CoinGecko x Superteam "Long Tail" hackathon, AI Agents
track (1-15 Dec 2026). New project, built during the hackathon window.

## Quick start

Requires Python 3.10+. No third-party dependencies.

```bash
# CLI: by mint address
python3 -m coingecko_dd DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263

# CLI: by symbol, memo to a file, plus structured JSON
python3 -m coingecko_dd BONK --out memo.md --json

# Web demo
python3 web/server.py --port 8000
# open http://127.0.0.1:8000
```

Exit code is 0 when a verdict was reached, 2 on insufficient data.

## API key setup

Copy `.env.example` to `.env` (or export the variables):

```bash
export COINGECKO_API_KEY=your_key_here
export COINGECKO_PLAN=pro   # "pro" for Analyst/Lite keys, "demo" for demo keys
```

Without a key the agent still runs on public access: market endpoints
answer, onchain pool/holder endpoints return 401 and the memo reports
those checks as unknowns. With an Analyst key (plan `pro`) the onchain
liquidity and holder-concentration checks activate. Keys are read from
the environment only and are never written to disk or printed.

Two credential paths exist, and the environment path above is the one
judges and other users run:

1. Environment key (shipped default): `COINGECKO_API_KEY` plus
   `COINGECKO_PLAN=pro`, sent as the `x-cg-pro-api-key` header to
   `pro-api.coingecko.com`.
2. Connector helper (local development only): set
   `COINGECKO_CONNECTOR_HELPER` to a helper script that injects the key
   itself and answers `<helper> get --url <url>` with one JSON object
   carrying `status` and `data`. The agent then shells out per call and
   no key ever enters its own process or environment. This is how the
   bundled sample memos were generated with onchain checks active.
   Leave the variable unset anywhere else.

## What the agent checks

- Market structure: price, market cap, FDV vs market cap, 24h volume and
  the volume/market-cap ratio, distance from ATH.
- Volatility: standard deviation of daily log returns over the chosen
  window, computed from daily closes of the market chart.
- Solana onchain liquidity: total DEX pool reserves and pool count;
  liquidity as a share of market cap (can the quoted cap actually exit?).
- Holder concentration: combined share of the top 10 holders.
- Same-category comparables: peer tokens by market cap, stablecoins and
  the token itself excluded.
- A transparent 0-100 risk score: every point comes from a named rule
  over a named figure, so a reader can re-derive the verdict by hand.

Sample output: [examples/sample-memo-bonk.md](examples/sample-memo-bonk.md)
and [examples/sample-memo-slerf.md](examples/sample-memo-slerf.md),
generated from live pro endpoints with the Analyst key active: DEX
liquidity and top-10 holder share are populated, and the Sources log
shows every data call at HTTP 200 (two category-slug fallbacks return
404, are logged as such, and the final slug answers 200). Without a
key the same runs degrade
honestly, reporting the onchain checks as unknowns instead of zeros.

## How CoinGecko API is used

CoinGecko data is the product's only data source and drives every line
of the memo:

- `/search` and `/coins/solana/contract/{mint}` resolve a symbol or mint
  to a CoinGecko coin id.
- `/coins/{id}` supplies price, market cap, FDV, volume, changes, ATH
  distance, categories, and the Solana mint from `platforms`.
- `/coins/{id}/market_chart` supplies the price history behind the
  volatility figure.
- `/onchain/networks/solana/tokens/{mint}/pools` supplies DEX liquidity.
- `/onchain/networks/solana/tokens/{mint}/top_holders` supplies holder
  concentration.
- `/coins/markets?category=...` supplies same-category comparables.

Every API call is logged with its full URL and HTTP status in the memo's
Sources section, and each figure in the table names its endpoint. Data
is attributed to CoinGecko in the memo footer and the web UI.

## How Solana is used

The agent is Solana-native: input is a Solana mint address (base58
validated) or a symbol resolved to its Solana mint; liquidity comes from
Solana DEX pools and holder concentration from Solana token holders via
CoinGecko's onchain endpoints (`networks/solana`). The due-diligence
questions it answers (can I exit this position, who controls supply) are
Solana onchain questions. It is read-only by design: it never signs or
sends transactions.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

10 tests, mocked transport: healthy token, risky token (micro-cap, thin
liquidity, concentrated holders), missing-onchain degradation to
unknowns, unresolvable query, symbol resolution, memo source citations,
pro-plan base URL/header, network-failure handling, volatility math.

## Results (live sample runs, 11 Dec 2026)

Data powered by [CoinGecko](https://www.coingecko.com); on-chain data
powered by CoinGecko API.

- BONK: ELEVATED RISK, 32/100. Market cap $162.89M, but DEX liquidity
  is $687.8K (under 2% of cap: the quoted cap is not exitable) and the
  top 10 holders hold 40.40%. Full memo:
  [examples/sample-memo-bonk.md](examples/sample-memo-bonk.md)
- SLERF: HIGH RISK, 87/100. Market cap $5.60M, 24h volume $66.95,
  daily volatility 106.17%, top 10 holders control 94.79% of supply.
  Full memo: [examples/sample-memo-slerf.md](examples/sample-memo-slerf.md)

## Screenshots

Web UI landing:

![Web UI landing](docs/01-landing.png)

BONK memo result (ELEVATED RISK, 32/100):

![BONK memo result](docs/02-bonk-memo.png)

SLERF high-risk result (87/100):

![SLERF high-risk result](docs/03-slerf-high-risk.png)

Sources and provenance view (every call logged with URL and status):

![Sources provenance view](docs/04-sources-provenance.png)

Terminal run (additional): [docs/05-terminal-run.png](docs/05-terminal-run.png)

Demo video (98 seconds, captioned): [docs/demo-video.mp4](docs/demo-video.mp4)

## Submission mapping (AI Agents track)

- Usefulness: a pre-trade safety memo for anyone about to buy a Solana
  long-tail token; the unknowns section tells the user exactly what
  still needs a manual check.
- CoinGecko data at work: six endpoints, each figure cited, onchain
  pools and holders drive the two highest-weight risk rules.
- Execution: `python3 -m coingecko_dd <token>` runs end to end with zero
  installs; web demo in `web/`.
- Solana integration: mint-first input, Solana DEX pools, Solana holder
  data.
- Design and demo: one-page web UI; 3-minute story in SUBMISSION.md.
- Track lens (grounded, reliable alone): provenance on every figure,
  explicit unknowns, no fabricated numbers, 429 retry, honest
  degradation without a key.
