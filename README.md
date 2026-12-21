# coingecko-dd-agent

Solana token due diligence from live CoinGecko data, with sourced risk scores.

Live demo: https://coingecko-dd-agent.vercel.app

## What it does

- Resolves a mint, symbol, or name; validates identity (logo, website, socials).
- Checks market cap, FDV, volume, volatility, DEX liquidity, holder concentration.
- Scores risk with named rules; every figure names its endpoint.
- Lists unknowns explicitly — missing data is never scored as safe.
- Emits a Markdown memo (CLI, local web UI, or Vercel function).

## Quick start

```sh
python3 -m coingecko_dd BONK              # memo to stdout
python3 -m coingecko_dd <mint> --json     # structured report
python3 -m coingecko_dd BONK --max-risk 50  # exit 3 at/above score (CI gate)
python3 web/server.py                     # local web UI
```

Python 3.10+, zero dependencies. Exit codes: 0 ok, 2 insufficient data,
3 `--max-risk` gate tripped.

## Config

| Variable | Purpose |
|---|---|
| `COINGECKO_API_KEY` | Optional. Unset = keyless public access (fewer checks). |
| `COINGECKO_PLAN` | `pro` for Analyst key (onchain endpoints), else `demo`. |

Set them in the environment or a local `.env` (see `.env.example`).
Only these keys are read from `.env`. Never commit a real key.

## Tests

```sh
python3 -m unittest discover -s tests
```

## Limits

Research tooling, not financial advice. It does not audit token program
code or mint/freeze authority beyond what the listed endpoints return.
