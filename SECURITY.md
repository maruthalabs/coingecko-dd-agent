# Security policy

## What this tool does with credentials

- The CoinGecko API key is read from the environment or a local `.env`
  file (gitignored) and sent only as the `x-cg-pro-api-key` or
  `x-cg-demo-api-key` header to CoinGecko hosts.
- The key is never printed, logged, written to disk by the agent, or
  included in memos, JSON output, or the Sources log.
- The optional connector-helper path keeps the key out of the agent
  process entirely; the helper owns authentication.
- The agent is read-only: it never signs or sends transactions and
  never asks for wallet keys or seed phrases. Anything claiming to be
  this tool and asking for those is not this tool.

## Reporting a vulnerability

Open a GitHub issue for non-sensitive reports. For anything involving
credential handling, contact the maintainer through
https://marutha.is-a.dev instead of posting details publicly, and do
not include a real API key in any report.

## Scope notes

- The web UI binds to 127.0.0.1 by default and is a local research
  tool, not a hardened public service. Do not expose it to the
  internet with a paid API key attached; each request spends API quota.
- Memos are research tooling output, not financial advice.
