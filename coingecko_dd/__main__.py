"""CLI: python3 -m coingecko_dd <mint-or-symbol> [--days 30] [--out memo.md] [--json]"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from .analyze import analyze
from .client import CoinGeckoClient
from .memo import render_memo


def _days(value: str) -> int:
    days = int(value)
    if not 1 <= days <= 365:
        raise argparse.ArgumentTypeError("days must be between 1 and 365")
    return days


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="coingecko_dd",
        description="Solana token due-diligence memo from CoinGecko data.")
    parser.add_argument("token", help="Solana mint address, CoinGecko id, or symbol/name")
    parser.add_argument("--days", type=_days, default=30,
                        help="price-history window in days, 1-365 (default 30)")
    parser.add_argument("--out", help="write memo to this file instead of stdout")
    parser.add_argument("--json", action="store_true",
                        help="emit the structured report as JSON on stdout "
                             "(memo goes to --out file when given)")
    parser.add_argument("--max-risk", type=int, default=None, metavar="N",
                        help="exit 3 when risk score >= N or coverage is "
                             "insufficient (CI gating)")
    args = parser.parse_args(argv)

    client = CoinGeckoClient.from_env()
    report = analyze(client, args.token, days=args.days)
    memo = render_memo(report, client)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(memo)
        print(f"memo written to {args.out}", file=sys.stderr)
    elif not args.json:
        print(memo)
    if args.json:
        payload = asdict(report)
        payload["sources"] = [asdict(r) for r in client.provenance]
        print(json.dumps(payload, indent=2, default=str, allow_nan=False))
    if report.risk_score is None or report.verdict.startswith("INSUFFICIENT"):
        return 3 if args.max_risk is not None else 2
    if args.max_risk is not None and report.risk_score >= args.max_risk:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
