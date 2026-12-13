"""Vercel serverless entrypoint for the live demo.

Serves the same one-page UI as web/server.py and GET /api/dd?token=...
using the same agent core. Zero runtime dependencies.

Env (Vercel project settings, never hardcode):
  COINGECKO_API_KEY  optional; unset = keyless public access (5/8 checks)
  COINGECKO_PLAN     "pro" for the hackathon Analyst key, else "demo"
  DD_BUDGET_SECONDS  overall analysis budget (default 25, clamped 5-50);
                     well under the 60s function limit so a rate-limited
                     upstream yields a partial memo, never a 504
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from dataclasses import asdict, replace
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coingecko_dd.analyze import analyze
from coingecko_dd.client import CoinGeckoClient
from coingecko_dd.memo import render_memo

INDEX = (Path(__file__).resolve().parents[1] / "web" / "index.html").read_text(
    encoding="utf-8"
)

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

MAX_TOKEN_LEN = 100
RATE_LIMIT = 20          # memo requests per IP per window
RATE_WINDOW = 60.0       # seconds
# Serverless budget: one retry max, <=8s per upstream request,
# Retry-After sleeps capped at 3s, whole analysis bounded by deadline.
REQUEST_TIMEOUT = 8.0
MAX_ATTEMPTS = 2
MAX_RETRY_AFTER = 3.0
DEFAULT_BUDGET = 25.0


def budget_seconds():
    try:
        value = float(os.environ.get("DD_BUDGET_SECONDS") or DEFAULT_BUDGET)
    except ValueError:
        value = DEFAULT_BUDGET
    return min(max(value, 5.0), 50.0)


class RateLimiter:
    """Best-effort per-IP limiter (per warm serverless instance)."""

    def __init__(self, limit=RATE_LIMIT, window=RATE_WINDOW):
        self.limit = limit
        self.window = window
        self._hits = {}
        self._lock = threading.Lock()

    def allow(self, key, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            hits = [t for t in self._hits.get(key, []) if now - t < self.window]
            if len(hits) >= self.limit:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            return True


_LIMITER = RateLimiter()
_BASE_CLIENT = []


def request_client(budget=None):
    if not _BASE_CLIENT:
        _BASE_CLIENT.append(CoinGeckoClient.from_env())
    client = _BASE_CLIENT[0].spawn()
    return replace(
        client,
        timeout=min(client.timeout, REQUEST_TIMEOUT),
        max_attempts=MAX_ATTEMPTS,
        max_retry_after=MAX_RETRY_AFTER,
        deadline=client.clock() + (budget_seconds() if budget is None else budget),
    )


def parse_token(query):
    """Return (token, error). Token is a mint or symbol, bounded."""
    token = (parse_qs(query).get("token") or [""])[0].strip()
    if not token or len(token) > MAX_TOKEN_LEN:
        return None, "token required (max 100 chars)"
    return token, None


def classify(path, query):
    """Map request to 'index' | 'api' | None. Rewrites may present either
    the original path or /api/index, so a token param also means api."""
    if path in ("/", "/index.html"):
        return "index"
    if path in ("/api/dd", "/api/index"):
        return "api" if "token=" in query else ("index" if path == "/api/index" else "api")
    return None


def memo_payload(token, client=None, budget=None):
    client = client or request_client(budget)
    report = analyze(client, token)
    return {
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


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        route = classify(parsed.path, parsed.query)
        if route == "index":
            return self._send(200, INDEX, "text/html; charset=utf-8",
                              "public, max-age=300")
        if route == "api":
            token, error = parse_token(parsed.query)
            if error:
                return self._send(400, json.dumps({"error": error}),
                                  "application/json", "no-store")
            ip = (self.headers.get("x-forwarded-for") or "unknown").split(",")[0].strip()
            if not _LIMITER.allow(ip):
                return self._send(429, json.dumps({"error": "rate limited, retry in a minute"}),
                                  "application/json", "no-store")
            try:
                payload = memo_payload(token)
            except Exception:  # noqa: BLE001 - generic 500, no internals leaked
                return self._send(500, json.dumps({"error": "analysis failed, try again"}),
                                  "application/json", "no-store")
            return self._send(200, json.dumps(payload), "application/json",
                              "public, s-maxage=60, stale-while-revalidate=120")
        return self._send(404, "not found", "text/plain", "no-store")

    def _method_not_allowed(self):
        return self._send(405, json.dumps({"error": "method not allowed"}),
                          "application/json", "no-store")

    do_POST = do_PUT = do_DELETE = do_PATCH = _method_not_allowed

    def _send(self, status, body, content_type, cache):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache)
        for header, value in SECURITY_HEADERS.items():
            self.send_header(header, value)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass
