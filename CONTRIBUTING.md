# Contributing

The bar for changes here is the same bar the agent sets for tokens:
a claim needs evidence, and missing evidence is labeled, not guessed.

## Rules

- **True data only.** No mock or demo data in the product, the sample
  memos, or the screenshots. Logic tests pin rules over
  recorded-shape payloads; live proof runs against the real CoinGecko
  API through `scripts/live_check.py`.
- **Every figure names its endpoint.** A new metric without a source
  endpoint does not merge.
- **Every risk point names its rule,** and the breakdown must still
  sum to the verdict score. `scripts/live_check.py` asserts this.
- **Missing data becomes an unknown,** never a zero and never a guess.
- **Zero dependencies.** Standard library only, Python 3.10+.

## Before opening a pull request

```bash
python3 -m unittest discover -s tests -v   # 19 logic tests, no network
python3 scripts/live_check.py BONK         # live proof, key required
```

State in the pull request: the claim, the evidence (live figure,
endpoint, date), and what remains unverified. Scoring-weight changes
must regenerate the sample memos in `examples/` from live data and
update the README results and proof table in the same change.
