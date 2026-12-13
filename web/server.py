"""Tiny zero-dependency web demo: python3 web/server.py [--port 8000]

Serves a one-page UI; GET /api/dd?token=<mint-or-symbol> returns the memo
as JSON {memo, verdict, risk_score}. Uses the same agent core as the CLI.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coingecko_dd.analyze import analyze
from coingecko_dd.client import CoinGeckoClient
from coingecko_dd.memo import render_memo

INDEX = (Path(__file__).parent / "index.html").read_text(encoding="utf-8")

# One shared base client for the process; each request spawns a sibling
# sharing its TTL cache (repeat lookups of the same token do not re-spend
# API quota) with fresh per-request provenance.
_BASE_CLIENT = []


def request_client():
    if not _BASE_CLIENT:
        _BASE_CLIENT.append(CoinGeckoClient.from_env())
    return _BASE_CLIENT[0].spawn()

# The page is a single self-contained file (inline style/script, same-origin
# fetch only), so the CSP can deny everything else by default.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline' "
        "https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; "
        "script-src 'unsafe-inline'; connect-src 'self'; "
        "img-src data: https://assets.coingecko.com "
        "https://coin-images.coingecko.com; "
        "base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self._send(200, INDEX, "text/html; charset=utf-8")
        if parsed.path == "/api/dd":
            token = (parse_qs(parsed.query).get("token") or [""])[0].strip()
            if not token or len(token) > 100:
                return self._send(400, json.dumps({"error": "token required (max 100 chars)"}),
                                  "application/json")
            client = request_client()
            report = analyze(client, token)
            payload = {
                "memo": render_memo(report, client),
                "name": report.name,
                "symbol": report.symbol,
                "mint": report.mint,
                "coin_id": report.coin_id,
                "verdict": report.verdict,
                "risk_score": report.risk_score,
                "score_breakdown": report.score_breakdown,
                "checks_run": report.checks_run,
                "checks_possible": report.checks_possible,
                "metrics": [asdict(m) for m in report.metrics],
                "red_flags": report.red_flags,
                "positives": report.positives,
                "comparables": report.comparables,
                "unknowns": report.unknowns,
                "identity": report.identity,
                "sources": [{"name": r.name, "url": r.url, "status": r.status}
                            for r in client.provenance],
            }
            return self._send(200, json.dumps(payload), "application/json")
        return self._send(404, "not found", "text/plain")

    def _send(self, status, body, content_type):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for header, value in SECURITY_HEADERS.items():
            self.send_header(header, value)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"demo at http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
