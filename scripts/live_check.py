"""Live proof against true CoinGecko data. No mocks, no demo data.

Usage:
    COINGECKO_API_KEY=... COINGECKO_PLAN=pro python3 scripts/live_check.py BONK

Runs the real agent against the real CoinGecko API and asserts the
contracts the memo claims: every figure names an endpoint, the score
breakdown sums to the verdict score, coverage is reported, and every
API call is in the Sources log with its HTTP status. Exits non-zero on
any broken contract, so it can gate a release.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coingecko_dd.analyze import analyze
from coingecko_dd.client import CoinGeckoClient
from coingecko_dd.memo import render_memo


def main(argv: list[str]) -> int:
    token = argv[1] if len(argv) > 1 else "BONK"
    client = CoinGeckoClient.from_env()
    report = analyze(client, token)
    memo = render_memo(report, client)

    failures = []
    if report.risk_score is None:
        failures.append("no verdict reached on live data")
    total = sum(e["points"] for e in report.score_breakdown)
    if report.risk_score is not None and min(total, 100) != report.risk_score:
        failures.append(f"breakdown total {total} != score {report.risk_score}")
    if not report.metrics:
        failures.append("no figures retrieved")
    if any(not m.source for m in report.metrics):
        failures.append("a figure has no source endpoint")
    if report.checks_run == 0:
        failures.append("zero checks ran")
    if not client.provenance:
        failures.append("Sources log is empty")
    if "Data powered by CoinGecko" not in memo:
        failures.append("CoinGecko attribution missing from memo")

    print(f"token={token} verdict={report.verdict!r} "
          f"score={report.risk_score}/100 "
          f"coverage={report.checks_run}/{report.checks_possible} "
          f"figures={len(report.metrics)} calls={len(client.provenance)}")
    for r in client.provenance:
        print(f"  {r.name}: HTTP {r.status}")
    if failures:
        for f in failures:
            print(f"FAIL: {f}", file=sys.stderr)
        return 1
    print("live check passed: true CoinGecko data, contracts hold")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
