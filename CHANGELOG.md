# Changelog

Every entry names its evidence. Figures below are from live CoinGecko
pro endpoints on the stated date, reproducible with
`python3 scripts/live_check.py BONK` and the memos in `examples/`.

## 0.2.0 — 2026-12-13 — packaging, performance, hardening

- `pyproject.toml`: installable with `pip`/`pipx`/`uv tool`, console
  script `coingecko-dd`, `requires-python >=3.10`, still zero runtime
  dependencies. Version is single-sourced from
  `coingecko_dd/_version.py` and sent in the User-Agent
  (`coingecko-dd-agent/0.2.0`).
- MIT `LICENSE` (Marutha Labs) added; the public repo previously had no
  license, so reuse was all-rights-reserved by default.
- Independent endpoint calls (price history, onchain token/pools/holders)
  now run concurrently once the token is resolved, instead of four
  sequential round trips; results are consumed in the original order, so
  metrics, flags, and provenance semantics are unchanged.
- Successful GETs are cached in-process for 60s (URL-keyed, thread-safe,
  `cache_ttl=0` disables); the web demo shares the cache across requests
  via spawned clients, so repeat lookups do not re-spend API quota.
- Retries honor `Retry-After` (delta-seconds and HTTP-date, capped at
  30s) and add jitter to the exponential backoff.
- Web demo sends a Content-Security-Policy (`default-src 'none'` with
  inline style/script and same-origin connect) plus frame, permissions,
  and cross-origin isolation headers on every response.
- CI matrix extended to Python 3.13/3.14; ruff lint job added (config in
  `pyproject.toml`); Dependabot keeps GitHub Actions current.
- `.gitignore` broadened: `.env.*` (with `!.env.example`), venv, build
  artifacts, editor/OS files.
- Tests: 19 -> 26, adding cache TTL/expiry, error non-caching, spawned
  client cache sharing, Retry-After honoring/parsing, jitter, and
  version/User-Agent consistency. No network in tests, as before.

## 2026-12-12 — true-data logic, breakdown, coverage, design

- Liquidity now reads the all-pools `total_reserve_in_usd` from
  `/onchain/networks/solana/tokens/{mint}`. Fact behind the change:
  live BONK read showed the first pools page summing to $720,776
  across 20 unsorted pools while the true total reserve was
  $1,297,058; the page-sum method understated liquidity by about 44%.
  The page sum remains only as a labeled lower-bound fallback.
- Score breakdown printed in the memo and JSON: every point names its
  rule and the points sum to the verdict (BONK 10+10+12=32,
  SLERF 12+20+10+20+25=87, live memos 2026-12-12).
- Coverage printed with the verdict (`n of 8 checks ran`); under 4 of 8
  adds a low-coverage unknown. Missing data is never scored as safe.
- Market-vs-onchain price cross-check and `coingecko_coin_id` identity
  check added (BONK price difference 0.25%, SLERF 0.31%, live).
- Largest single holder share and largest pool share reported
  (BONK 10.62% and 26.7%; SLERF 87.10% and 84.3%, live).
- Symbol resolution prefers exact symbol/id/name matches over search
  rank; ambiguous symbols become an explicit unknown.
- `.env` is now actually loaded (README promised it; code only read the
  environment). Environment variables win over file values.
- `--json` alone emits parseable JSON only; `--days` validated 1-365.
- Transient failures (429, 502, 503, 504, network) retry up to three
  attempts; one Sources line per logical call. URL path segments are
  quoted. Volatility uses consecutive-day returns only.
- Web UI redesigned: animated aurora background, gradient typography,
  color-coded verdict/figures/breakdown/flags/positives/unknowns/
  comparables/sources, animated risk gauge, shareable `/?token=` runs,
  reduced-motion respected. All values come from the live API payload.
- Combined Marutha Labs × CoinGecko × Superteam banner and logo,
  how-it-works diagram, all screenshots redesigned from live runs,
  repository About/topics/website/social preview set.
- CI on Python 3.10-3.12; 19 logic tests; `scripts/live_check.py`
  asserts the memo contracts against true CoinGecko data.

## 2026-12-11 — first release

- Solana token due-diligence agent built for the CoinGecko x Superteam
  Long Tail AI Agents track: mint/symbol in, sourced risk memo out.
- Six CoinGecko endpoint types, transparent 0-100 risk score,
  explicit unknowns, zero-dependency CLI and web UI, sample memos for
  BONK (32/100) and SLERF (87/100) from live pro endpoints.
- Superteam Earn submission received 2026-12-11 21:39 WIB.
