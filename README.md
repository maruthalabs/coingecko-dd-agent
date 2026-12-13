<p align="center">
  <img src="docs/banner.svg" alt="Solana Token Due-Diligence Agent — CoinGecko × Superteam Long Tail AI Agents" width="100%">
</p>

<p align="center">
  <img src="docs/logo.svg" alt="Agent logo" width="96">
</p>

<h1 align="center">Solana Token Due-Diligence Agent</h1>

<p align="center">
  <a href="https://github.com/maruthalabs/coingecko-dd-agent/actions/workflows/tests.yml"><img src="https://github.com/maruthalabs/coingecko-dd-agent/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-4cc3ff" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/dependencies-zero-2ee59d" alt="zero dependencies">
  <img src="https://img.shields.io/badge/data-CoinGecko%20live-2dd4bf" alt="live CoinGecko data">
  <img src="https://img.shields.io/badge/chain-Solana-b18cff" alt="Solana">
  <img src="https://img.shields.io/badge/checks-8%20named%20rules-ffb454" alt="8 named rules">
</p>

Give it a Solana mint address or a symbol. It pulls **true market and
onchain data from CoinGecko** and writes a short due-diligence memo in
which every figure names the endpoint that produced it, every risk
point names its rule, and anything the data cannot establish is listed
as an explicit unknown instead of being guessed. No mock data, no demo
data: if an endpoint does not answer, the memo says so.

Built for the CoinGecko x Superteam "Long Tail" hackathon, AI Agents
track (1-15 Dec 2026). New project, built during the hackathon window.

**Live demo:** https://coingecko-dd-agent.vercel.app — enter a mint or
symbol and read the report panel by panel. Data powered by
[CoinGecko](https://www.coingecko.com); on-chain data powered by
CoinGecko API.

## Key logic

Eight checks run over retrieved data. Each triggered rule adds named
points; the memo prints the breakdown, and the points sum to the score
(capped at 100). Coverage (`n of 8 checks ran`) is printed with the
verdict, so a clean result on thin evidence can never read as safety.

| Check | Rule | Points | Endpoint |
|---|---|---:|---|
| Market cap | micro cap under $1M / small cap under $10M | +25 / +12 | `coin` |
| Volume / market cap (24h) | under 1% (thin) / over 100% (churn) | +20 / +10 | `coin` |
| FDV vs market cap | FDV over 3x market cap | +12 | `coin` |
| Distance from ATH | more than 90% below ATH | +10 | `coin` |
| Daily volatility (30d) | over 8% / over 15% std-dev of daily log returns | +10 / +20 | `market_chart` |
| DEX liquidity | under $250K / under $50K total reserve | +15 / +30 | `onchain_token` |
| Liquidity / market cap | under 2%: quoted cap is not exitable | +10 | `onchain_token` + `coin` |
| Top-10 holder share | over 30% / over 50% of supply | +12 / +25 | `onchain_top_holders` |
| Price cross-check | onchain vs market price difference reported; over 10% becomes an unknown | — | `onchain_token` + `coin` |

Verdict bands: 50+ HIGH RISK, 25-49 ELEVATED RISK, under 25 NO MAJOR
RED FLAGS IN AVAILABLE DATA, zero checks INSUFFICIENT DATA (exit 2).

## Key note

- **Liquidity is the all-pools total reserve**, not a page sum. The
  pools endpoint returns one page of 20 pools, unsorted by reserve;
  summing it understates liquidity. The agent reads
  `total_reserve_in_usd` from the token endpoint and falls back to the
  page sum only when that is unavailable, labeled as a lower bound.
- **Symbol resolution prefers exact matches** over search rank, and an
  ambiguous symbol (several coins sharing it) is reported as an
  unknown with the resolved id, so the reader verifies the mint.
- **Missing data becomes an unknown, never a zero and never a guess.**
  Without an Analyst key the onchain endpoints refuse, and those checks
  are listed as unknowns with coverage reduced accordingly.
- Read-only by design: it never signs or sends transactions. Research
  tooling output, not financial advice. It does not audit program code
  or mint/freeze authorities beyond what the listed endpoints return.

## Proof: claims with evidence

Every claim below was verified on live CoinGecko pro endpoints on
2026-12-12. Reproduce with `python3 scripts/live_check.py BONK` (key
required) and the sample memos in `examples/`.

| Claim | Evidence (fact) |
|---|---|
| Liquidity figure is the true total, not a page sum | Live BONK read, 2026-12-12: first pools page sums to **$720,776** across 20 pools, while `onchain_token` reports `total_reserve_in_usd` **$1,297,058**. The old page-sum method understated liquidity by about 44%. |
| Score breakdown sums to the verdict | BONK memo: ATH +10, liquidity/mcap +10, holders +12 = **32/100**. SLERF memo: 12+20+10+20+25 = **87/100**. `scripts/live_check.py` asserts this contract on every live run. |
| Coverage is real, not assumed | Both live sample memos report **8 of 8 checks ran**, with every call in the Sources log at HTTP 200 (two category-slug fallbacks return 404, are logged as such, and the final slug answers 200). |
| Market and onchain records cross-check each other | BONK onchain vs market price difference **0.25%**; SLERF **0.31%**, computed from `onchain_token.price_usd` against `coin` current price in the same run. |
| Holder concentration is measured, not inferred | BONK top-10 share **40.39%**, largest single holder **10.62%**. SLERF top-10 **94.79%**, largest single holder **87.10%** (`onchain_top_holders`, live). |
| Rules cannot silently drift | **42 tests** pin resolution, scoring, coverage, identity validation, volatility math, retry, time budget, and `.env` handling; CI runs them on Python 3.10-3.14 on every push. |
| No fabricated numbers | `scripts/live_check.py` fails the run if any figure lacks a source endpoint, the breakdown does not sum, or the Sources log is empty. It passed on live data, 2026-12-12. |

## How the tech works

<p align="center">
  <img src="docs/how-it-works.svg" alt="How the tech works: input, CoinGecko endpoints, checks, sourced memo" width="100%">
</p>

## Quick start

Requires Python 3.10+. No third-party dependencies.

```bash
# CLI: by mint address
python3 -m coingecko_dd DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263

# CLI: by symbol, memo to a file, structured JSON on stdout
python3 -m coingecko_dd BONK --out memo.md --json

# Web UI (verdict, identity, figures, breakdown, sources)
python3 web/server.py --port 8000
# open http://127.0.0.1:8000  (shareable run link: /?token=BONK)

# Live proof against true CoinGecko data (key required)
python3 scripts/live_check.py BONK
```

Exit code is 0 when a verdict was reached, 2 on insufficient data.
`--days` accepts 1-365. `--json` alone emits parseable JSON only.

Use it as a library:

```python
from coingecko_dd.analyze import analyze
from coingecko_dd.client import CoinGeckoClient
from coingecko_dd.memo import render_memo

client = CoinGeckoClient.from_env()   # reads COINGECKO_API_KEY / .env
report = analyze(client, "BONK")      # or a Solana mint address
print(report.verdict, report.risk_score, report.score_breakdown)
print(render_memo(report, client))    # sourced Markdown memo
```

## API key setup

Copy `.env.example` to `.env` (the agent loads it; variables already in
the environment win), or export the variables:

```bash
export COINGECKO_API_KEY=your_key_here
export COINGECKO_PLAN=pro   # "pro" for Analyst/Lite keys, "demo" for demo keys
```

Without a key the agent still runs on public access: market endpoints
answer, onchain pool/holder endpoints return 401 and the memo reports
those checks as unknowns. With an Analyst key (plan `pro`) the onchain
liquidity and holder-concentration checks activate. Keys are read from
the environment or `.env` only and are never written to disk or printed.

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

## How CoinGecko API is used

CoinGecko data is the product's only data source and drives every line
of the memo:

- `/search` and `/coins/solana/contract/{mint}` resolve a symbol or mint
  to a CoinGecko coin id (exact-symbol match preferred over rank).
- `/coins/{id}` supplies price, market cap, FDV, volume, changes, ATH
  distance, categories, and the Solana mint from `platforms`. It also
  supplies identity validation: coin logo, official website, social
  accounts (X, Telegram, Discord, Reddit, GitHub), market-cap rank,
  genesis date, community/developer counts, and contracts. A missing
  website or social channel is reported as an impersonation-risk
  finding; a listed channel is a positive signal. Identity findings do
  not change the risk score.
- `/coins/{id}/market_chart` supplies the price history behind the
  volatility figure (consecutive-day log returns only).
- `/onchain/networks/solana/tokens/{mint}` supplies the all-pools
  `total_reserve_in_usd`, the onchain price for the cross-check, and
  the `coingecko_coin_id` identity check.
- `/onchain/networks/solana/tokens/{mint}/pools` supplies pool count
  and largest-pool share of page reserves.
- `/onchain/networks/solana/tokens/{mint}/top_holders` supplies holder
  concentration, including the largest single holder.
- `/coins/markets?category=...` supplies same-category comparables,
  stablecoins and the token itself excluded.

Every API call is logged with its full URL and HTTP status in the memo's
Sources section, and each figure in the table names its endpoint. Data
is attributed to CoinGecko in the memo footer and the web UI. Transient
failures (429, 502, 503, 504, network) retry up to three attempts with
backoff; the Sources log keeps one line per logical call.

## How Solana is used

The agent is Solana-native: input is a Solana mint address (base58
validated) or a symbol resolved to its Solana mint; liquidity comes from
Solana DEX pools and holder concentration from Solana token holders via
CoinGecko's onchain endpoints (`networks/solana`). The due-diligence
questions it answers (can I exit this position, who controls supply) are
Solana onchain questions. It is read-only by design: it never signs or
sends transactions.

## Web UI

Live at https://coingecko-dd-agent.vercel.app (also runs locally with
`python3 web/server.py`). White and green, plain copy, motion with
`prefers-reduced-motion` respected. The report reads sideways in five
panels you sweep left/right: verdict and coin identity (logo, website,
socials), figures, score breakdown and flags, comparables and
unknowns, then sources. Every value comes from the live CoinGecko
payload; there is no placeholder data. CoinGecko attribution is in the
footer.

Demo video (under 3 minutes, captioned): [docs/demo-video.mp4](docs/demo-video.mp4)

## Tests

```bash
python3 -m unittest discover -s tests -v   # 42 tests, no network
python3 scripts/live_check.py BONK         # live proof, true data, key required
```

Logic tests pin the rules over recorded-shape payloads: healthy and
risky tokens, missing-onchain degradation to unknowns, exact-symbol and
ambiguous-symbol resolution, breakdown-sums-to-score, total-reserve
preference over page sum, volatility across missing days, `.env`
loading, transient-retry, and path quoting. Live proof is separate and
runs only against the real CoinGecko API.

## Results (live sample runs, 12 Dec 2026)

Data powered by [CoinGecko](https://www.coingecko.com); on-chain data
powered by CoinGecko API.

- BONK: ELEVATED RISK, 32/100, coverage 8/8. Market cap $168.55M, DEX
  liquidity $1.30M total reserve (0.77% of cap: the quoted cap is not
  exitable), top 10 holders 40.39%, largest holder 10.62%, onchain vs
  market price difference 0.25%. Full memo:
  [examples/sample-memo-bonk.md](examples/sample-memo-bonk.md)
- SLERF: HIGH RISK, 87/100, coverage 8/8. Market cap $5.60M, 24h volume
  $50.78, daily volatility 106.17%, top 10 holders 94.79%, largest
  single holder 87.10%. Full memo:
  [examples/sample-memo-slerf.md](examples/sample-memo-slerf.md)

## Submission mapping (AI Agents track)

- Usefulness: a pre-trade safety memo for anyone about to buy a Solana
  long-tail token; the unknowns section tells the user exactly what
  still needs a manual check.
- CoinGecko data at work: eight endpoint types, each figure cited,
  onchain total reserve and holders drive the highest-weight rules, and
  the market record is cross-checked against the onchain record.
- Execution: live demo at https://coingecko-dd-agent.vercel.app;
  `python3 -m coingecko_dd <token>` runs end to end with zero installs;
  live proof in `scripts/live_check.py`.
- Solana integration: mint-first input, Solana DEX pools, Solana holder
  data.
- Design and demo: white/green sweep-panel UI with coin identity
  validation; demo video in `docs/demo-video.mp4`.
- Track lens (grounded, reliable alone): provenance on every figure,
  score breakdown that sums to the verdict, coverage printed with the
  verdict, explicit unknowns, no fabricated numbers, bounded retry,
  honest degradation without a key.
