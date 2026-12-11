# Portfolio entries (Superteam Earn ready)

Paste-ready project entries for Hendry Kun's Superteam Earn profile
(https://superteam.fun/earn/t/hendrykun). Written in first person for
public use. No findings are claimed beyond what is verified and
released; security work is described by method, not by undisclosed
results.

---

## 1. Solana Token Due-Diligence Agent

One-line pitch: Paste a Solana mint or symbol; get a sourced risk memo
where every figure names its CoinGecko endpoint and every gap is
labeled unknown.

Description: Long-tail Solana tokens are where people get hurt: thin
liquidity, concentrated holders, and market caps that cannot actually
be exited. I built an agent that does the pre-trade homework in
seconds. It resolves the token on CoinGecko, pulls market structure
(cap, FDV, volume ratio, ATH distance), computes 30-day volatility
from daily closes, reads Solana DEX pool liquidity and top-holder
concentration from CoinGecko's onchain endpoints, and compares the
token with same-category peers. The output is a memo with a transparent
0-100 risk score: each red flag cites the figure and endpoint behind
it, and anything the data cannot establish is listed under Unknowns
instead of being invented. Live sample runs: BONK scored ELEVATED
RISK 32/100 (DEX liquidity under 2% of market cap, top-10 holders
40.40%); SLERF scored HIGH RISK 87/100 (top-10 holders 94.79%, daily
volatility 106%). Zero third-party dependencies; CLI and one-page web
UI; 10 automated tests.

Built for: CoinGecko x Superteam "Long Tail" hackathon, AI Agents
track (Dec 2026).

Links:
- Demo video: docs/demo-video.mp4 (98 seconds, captioned)
- Screenshots: docs/01-landing.png, docs/02-bonk-memo.png,
  docs/03-slerf-high-risk.png, docs/04-sources-provenance.png,
  docs/05-terminal-run.png
- Sample memos: examples/sample-memo-bonk.md,
  examples/sample-memo-slerf.md
- Public repo: https://github.com/maruthalabs/coingecko-dd-agent
- Build-in-public post: https://x.com/youethereum/status/2131390511889994032

Skills shown: Python, AI Agents, Solana, API Integration, Data
Analysis, Risk Scoring

---

## 2. no nam3 — iMessage Brand-Mention Watchdog

One-line pitch: An iMessage agent that watches TikTok and Reddit
hourly for brand mentions, texts first on spikes, and drafts responses
on a one-tap reply.

Description: Brand-monitoring tools charge hundreds per month for
12-hour updates and often exclude TikTok. I built no nam3 to kill that
subscription: it checks TikTok and Reddit hourly, texts the owner
first when mentions spike, drafts a response the owner can approve
with one tap, and sends a 7am local digest. It runs on free-tier
routes end to end. Built and entered in the Keiki iMessage agent
contest (Dec 2026), with a public demo page and a 43-second demo
video built from the agent's exact reply texts.

Links:
- Public repo: https://github.com/maruthalabs/no-nam3
- Live agent page: https://onkeiki.com/a/no-nam3-5edd93
- Announcement thread: https://x.com/youethereum/status/2131336292436943123

Skills shown: AI Agents, TypeScript, API Integration, Automation,
Product Design

---

## 3. Researcher Site — marutha.is-a.dev

One-line pitch: My security research home on the web: focus areas,
verified profiles, and contact, in one fast static page.

Description: A minimal dark site I designed and shipped to present my
security research work: web application security, API security, source
code review, and container and runtime security. It links every
verified researcher profile (HackerOne, Bugcrowd, Intigriti, GitHub,
Sorona) with icon buttons and keeps the contact address behind a
single mail button. Findings appear on the site only after vendor
confirmation and release. Source lives in a private repo and deploys
free on Vercel; the page itself is hand-written HTML and CSS with no
framework and no tracking.

Links:
- Live site: https://marutha.is-a.dev
- GitHub: https://github.com/maruthalabs

Skills shown: Web Design, HTML/CSS, Security Research, Technical
Writing

---

## Short bio (profile summary)

Security researcher and full-stack builder. I audit web, API, and
container security, reproduce every finding before reporting it, and
build agent tooling that turns raw data into sourced, checkable
answers. Current work: crypto token due diligence with
evidence-linked memos.

Profiles: https://marutha.is-a.dev · https://github.com/maruthalabs ·
https://x.com/youethereum
