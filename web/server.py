"""Tiny zero-dependency web demo: python3 web/server.py [--port 8000]

Serves a one-page UI; GET /api/dd?token=<mint-or-symbol> returns the memo
as JSON {memo, verdict, risk_score}. Uses the same agent core as the CLI.
"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coingecko_dd.analyze import analyze
from coingecko_dd.client import CoinGeckoClient
from coingecko_dd.memo import render_memo

INDEX = (Path(__file__).parent / "index.html").read_text(encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self._send(200, INDEX, "text/html; charset=utf-8")
        if parsed.path == "/api/dd":
            token = (parse_qs(parsed.query).get("token") or [""])[0].strip()
            if not token:
                return self._send(400, json.dumps({"error": "token required"}), "application/json")
            client = CoinGeckoClient.from_env()
            report = analyze(client, token)
            payload = {
                "memo": render_memo(report, client),
                "verdict": report.verdict,
                "risk_score": report.risk_score,
                "red_flags": report.red_flags,
                "unknowns": report.unknowns,
            }
            return self._send(200, json.dumps(payload), "application/json")
        return self._send(404, "not found", "text/plain")

    def _send(self, status, body, content_type):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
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
