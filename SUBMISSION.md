# Submission draft - Long Tail: AI Agents with CoinGecko Data

Deadline: 15 Dec 2026, 23:59 UTC (Superteam Earn listing).
Submit at: https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/

## Project name

Solana Token Due-Diligence Agent

## One-liner

Paste a Solana mint or symbol; get a sourced risk memo where every
figure names its CoinGecko endpoint and every gap is labeled unknown.

## Description (for the Earn form)

Long-tail Solana tokens are where people get hurt: thin liquidity,
concentrated holders, and market caps that cannot actually be exited.
This agent does the pre-trade homework in seconds. It resolves the token
on CoinGecko, pulls market structure (cap, FDV, volume ratio, ATH
distance), computes 30-day volatility from daily closes, reads Solana
DEX pool liquidity and top-holder concentration from CoinGecko's
onchain endpoints, and compares the token with same-category peers. The
output is a memo with a transparent 0-100 risk score: each red flag
cites the figure and endpoint behind it, and anything the data cannot
establish (for example holder data without an Analyst key) is listed
under Unknowns instead of being invented. Judges can verify every
number from the Sources section, which logs each API URL and status.

## How CoinGecko API is used

Eight endpoint types drive the product: search and contract
resolution (exact-symbol match preferred over search rank),
/coins/{id} market data, market_chart history, onchain token
(all-pools total reserve plus market-vs-onchain price cross-check),
onchain pools, onchain top holders, and category markets for
comparables. CoinGecko data is the sole data source; attribution
appears in the memo and UI. The memo prints a score breakdown whose
points sum to the verdict and a coverage count (checks ran of 8), so
a clean verdict on thin evidence can never read as safety. Live
proof: scripts/live_check.py asserts these contracts against true
CoinGecko data; it passed 2026-12-12 (BONK 32/100, coverage 8/8).

## How Solana is used

Mint-first input with base58 validation; Solana DEX pool liquidity and
Solana holder concentration from CoinGecko onchain endpoints
(networks/solana). Read-only: no transactions are signed or sent.

## Links

- Public GitHub repo: https://github.com/maruthalabs/coingecko-dd-agent
- Demo: LIVE_DEMO_URL (TODO: fill after Vercel deploy) — web UI in web/,
  also runs locally from the README; shown live in the demo video
- Demo video (98 seconds): https://x.com/youethereum/status/2131390511889994032
  (also docs/demo-video.mp4 in the repo)
- Screenshots: docs/06-web-ui-live.png (animated color-coded UI, live
  BONK run) embedded in the README; banner, logo, and how-it-works
  diagram in docs/banner.svg, docs/logo.svg, docs/how-it-works.svg

## 3-minute demo script

0:00 Problem: a trader sees a trending Solana token; the quoted market
cap says nothing about exit liquidity or holder control.
0:30 Run the agent on a well-known token (BONK mint): walk the figures
table, point at the endpoint column and the Sources log.
1:15 Run it on a thin long-tail token: red flags fire (liquidity,
concentration, volatility); show the risk score derivation.
2:00 Show the Unknowns section: with no key, onchain checks degrade
honestly; set the Analyst key and rerun to activate them.
2:40 Close: every number traceable, nothing fabricated, runs with zero
installs. "Homework before the trade, in ten seconds."

## Pre-submit checklist

- [x] Claim Analyst key (claimed and connected 11 Dec 2026; pro ping
      and onchain top-holders reads verified at HTTP 200)
- [x] Wire the pro key and regenerate sample memos with onchain checks
      active (BONK and SLERF regenerated 11 Dec 2026; DEX liquidity and
      top-10 holder share populated, zero 401s in either Sources log;
      local generation runs through the connector helper while the
      shipped agent reads COINGECKO_API_KEY from the environment)
- [x] Full test suite green (30/30 with Vercel handler tests); CI on Python 3.10-3.14
- [x] Create public GitHub repo; push; secret scan clean (fresh repo,
      3 commits, all content from the scanned folder; direct commit-diff
      inspection was unavailable at audit time)
- [x] Capture screenshots into docs/; 4 embedded in README per listing
      range, terminal shot linked as additional (11 Dec 2026)
- [x] Record demo video (docs/demo-video.mp4, 98s, 1280x720, captioned;
      attached to the X post)
- [x] Build-in-public post on X: https://x.com/youethereum/status/2131390511889994032
      (posted without @coingecko_api/@superteam tags; a tagging reply
      is the recommended fix before submitting)
- [x] Submit on the Earn listing before 15 Dec 23:59 UTC (submitted 11 Dec 2026 21:39 WIB, "Submission Received"; results 22 Dec 2026)
