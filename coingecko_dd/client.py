"""CoinGecko REST client (standard library only).

Plan handling:
- COINGECKO_API_KEY unset  -> public keyless access (rate limited, some
  onchain endpoints may refuse; the agent reports those as unknowns).
- COINGECKO_PLAN=demo       -> https://api.coingecko.com/api/v3 with
  header x-cg-demo-api-key.
- COINGECKO_PLAN=pro        -> https://pro-api.coingecko.com/api/v3 with
  header x-cg-pro-api-key. The hackathon Analyst key is a pro-plan key.

Every call returns an ApiResult carrying the exact URL used, so the memo
can tie each figure to the endpoint that produced it. A transport callable
can be injected for tests: transport(url, headers) -> (status, parsed_json),
or (status, parsed_json, response_headers) when it can report headers
(used to honor Retry-After on 429/503).

An optional absolute ``deadline`` (on the injected clock) bounds a whole
analysis: per-request timeouts shrink to the remaining budget, retry
sleeps are capped by ``max_retry_after`` and never cross the deadline,
and calls past the deadline fail fast as recorded errors (unknowns in
the memo) instead of hanging. Default None = CLI behavior unchanged;
the serverless entrypoint sets a tight budget.

Successful GETs are cached in-process for a short TTL (default 60s) so a
repeat analysis of the same token does not re-spend API quota. Only the
URL is the cache key; the key itself is never stored. Set cache_ttl=0 to
disable. The client is safe to share across threads.
"""
from __future__ import annotations

import json
import os
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

from ._version import __version__

SOLANA_NETWORK = "solana"
Transport = Callable[[str, dict], tuple]
RETRYABLE = (429, 502, 503, 504)
MAX_RETRY_AFTER = 30.0  # cap: never sleep longer than this on a server hint
MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # upstream body cap
MAX_CACHE_ENTRIES = 256


def parse_retry_after(value: Any, now: datetime | None = None,
                      cap: float = MAX_RETRY_AFTER) -> float | None:
    """Retry-After header -> seconds to wait, or None if unparseable.

    Accepts both delta-seconds and HTTP-date forms; result is clamped to
    [0, MAX_RETRY_AFTER] so a hostile or buggy hint cannot stall the agent.
    """
    if value is None:
        return None
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        try:
            when = parsedate_to_datetime(str(value))
        except (TypeError, ValueError):
            return None
        if when is None:
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        seconds = (when - (now or datetime.now(timezone.utc))).total_seconds()
    return min(max(seconds, 0.0), cap)


def load_dotenv(path: str = ".env") -> None:
    """Load KEY=value lines from a local .env file into os.environ.

    Variables already set in the environment win; the file only fills
    gaps. Missing or unreadable files are ignored, so keyless public
    access still works. Values are never printed or logged.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
    except OSError:
        return
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        # Allowlist: a .env in an untrusted checkout must not be able to
        # set COINGECKO_CONNECTOR_HELPER (executed as a subprocess) or any
        # other variable. Only the documented config keys are honored.
        if key in ("COINGECKO_API_KEY", "COINGECKO_PLAN", "COINGECKO_PLAN_PRO") \
                and key not in os.environ:
            os.environ[key] = value


def connector_transport(helper_path: str) -> Transport:
    """Transport that shells out to a credential helper (see from_env).

    The helper is invoked as ``<helper> get --url <url>`` and must print
    one JSON object with ``status`` and ``data`` fields. Headers built by
    this client are ignored on this path; the helper owns authentication.
    """
    import subprocess
    import sys

    def transport(url: str, headers: dict) -> tuple:
        proc = subprocess.run(
            [sys.executable, helper_path, "get", "--url", url],
            capture_output=True, text=True, timeout=60, check=False,
        )
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        if payload.get("error"):
            raise RuntimeError(payload["error"])
        return payload.get("status"), payload.get("data"), payload.get("headers") or {}

    return transport


@dataclass
class ApiResult:
    name: str
    url: str
    status: int | None
    data: Any = None
    error: str | None = None
    cached: bool = False

    @property
    def ok(self) -> bool:
        return self.error is None and self.data is not None


@dataclass
class CoinGeckoClient:
    api_key: str | None = None
    plan: str = "demo"
    transport: Transport | None = None
    sleeper: Callable[[float], None] = time.sleep
    timeout: float = 20.0
    max_attempts: int = 3
    max_retry_after: float = MAX_RETRY_AFTER
    deadline: float | None = None  # absolute, on self.clock
    cache_ttl: float = 60.0
    clock: Callable[[], float] = time.monotonic
    # Jitter added on top of each backoff delay; injectable for tests.
    jitter: Callable[[float], float] = field(
        default_factory=lambda: (lambda delay: random.uniform(0, delay * 0.25)))
    provenance: list = field(default_factory=list)
    _cache: dict = field(default_factory=dict, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @classmethod
    def from_env(cls) -> CoinGeckoClient:
        load_dotenv()
        helper = os.environ.get("COINGECKO_CONNECTOR_HELPER")
        if helper:
            # Local-only path: route calls through a credential-helper
            # process that injects the key itself, so no key ever sits in
            # this process or its environment. The helper receives the
            # full URL and prints {"status": ..., "data": ...} as JSON.
            # Judges and other users simply leave this unset and use
            # COINGECKO_API_KEY instead.
            return cls(api_key="connector", plan="pro",
                       transport=connector_transport(helper))
        raw_plan = os.environ.get("COINGECKO_PLAN") or os.environ.get("COINGECKO_PLAN_PRO")
        plan = (raw_plan or "").strip().strip("'\"").lower()
        if plan in ("analyst", "paid", "true", "1", "yes"):
            plan = "pro"
        if plan not in ("demo", "pro"):
            # A supplied key with no recognizable plan is a pro/Analyst key
            # (hackathon access); keyless stays on the public demo host.
            plan = "pro" if os.environ.get("COINGECKO_API_KEY") else "demo"
        return cls(
            api_key=os.environ.get("COINGECKO_API_KEY") or None,
            plan=plan if plan in ("demo", "pro") else "demo",
        )

    def spawn(self) -> CoinGeckoClient:
        """Sibling client sharing this one's cache (and its lock) but with
        fresh provenance — for servers handling concurrent requests."""
        return replace(self, provenance=[])

    @property
    def base_url(self) -> str:
        if self.api_key and self.plan == "pro":
            return "https://pro-api.coingecko.com/api/v3"
        return "https://api.coingecko.com/api/v3"

    def _headers(self) -> dict:
        headers = {"Accept": "application/json",
                   "User-Agent": f"coingecko-dd-agent/{__version__}"}
        if self.api_key:
            if self.plan == "pro":
                headers["x-cg-pro-api-key"] = self.api_key
            else:
                headers["x-cg-demo-api-key"] = self.api_key
        return headers

    def _remaining(self) -> float | None:
        """Seconds left before the deadline, or None if unbounded."""
        if self.deadline is None:
            return None
        return self.deadline - self.clock()

    def _default_transport(self, url: str, headers: dict) -> tuple:
        req = urllib.request.Request(url, headers=headers)
        timeout = self.timeout
        remaining = self._remaining()
        if remaining is not None:
            timeout = max(0.1, min(timeout, remaining))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read(MAX_RESPONSE_BYTES + 1)
                if len(body) > MAX_RESPONSE_BYTES:
                    raise ValueError("upstream response exceeds size cap")
                return resp.status, json.loads(body.decode("utf-8")), dict(resp.headers)
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read(MAX_RESPONSE_BYTES).decode("utf-8")), dict(exc.headers or {})
            except Exception:  # noqa: BLE001 - body may be empty/non-JSON; status still matters
                return exc.code, None, dict(exc.headers or {})

    def _record(self, result: ApiResult) -> ApiResult:
        with self._lock:
            self.provenance.append(result)
        return result

    def _backoff(self, base: float, response_headers: dict | None) -> bool:
        """Sleep before a retry: exponential base + jitter, honoring
        Retry-After (capped by max_retry_after). Returns False without
        sleeping when the wait would cross the deadline, so the caller
        gives up with the current status instead of timing out."""
        delay = base
        if response_headers:
            hinted = parse_retry_after(
                response_headers.get("Retry-After")
                or response_headers.get("retry-after"),
                cap=self.max_retry_after)
            if hinted is not None:
                delay = max(delay, hinted)
        delay = min(delay + self.jitter(delay), self.max_retry_after)
        remaining = self._remaining()
        if remaining is not None and delay >= remaining:
            return False
        self.sleeper(delay)
        return True

    def get(self, name: str, path: str, params: dict | None = None) -> ApiResult:
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        if self.cache_ttl > 0:
            with self._lock:
                hit = self._cache.get(url)
                fresh = hit is not None and hit[0] > self.clock()
            if fresh:
                return self._record(replace(hit[1], name=name, cached=True))
        transport = self.transport or self._default_transport
        status, data = None, None
        # Bounded retry for transient failures only: rate limit (429),
        # gateway errors (502/503/504), and network exceptions. GETs are
        # idempotent, so retrying cannot change server state. One
        # provenance entry is recorded per logical call, with the final
        # status, so the Sources log stays one line per figure.
        attempts = max(1, self.max_attempts)
        for attempt in range(attempts):
            remaining = self._remaining()
            if remaining is not None and remaining <= 0:
                return self._record(ApiResult(
                    name=name, url=url, status=status,
                    error="deadline exceeded before CoinGecko responded"))
            try:
                outcome = transport(url, self._headers())
                status, data = outcome[0], outcome[1]
                response_headers = outcome[2] if len(outcome) > 2 else None
            except Exception as exc:  # noqa: BLE001 - network failure: record, never raise
                if attempt < attempts - 1 and self._backoff(1.0 * (attempt + 1), None):
                    continue
                return self._record(ApiResult(name=name, url=url, status=None,
                                              error=f"network: {exc}"))
            if status not in RETRYABLE:
                break
            if attempt < attempts - 1:
                if not self._backoff(2.0 * (attempt + 1), response_headers):
                    break  # wait would cross deadline; keep current status
        if status != 200:
            result = ApiResult(name=name, url=url, status=status,
                               error=f"HTTP {status}")
        else:
            result = ApiResult(name=name, url=url, status=status, data=data)
            if self.cache_ttl > 0:
                with self._lock:
                    now = self.clock()
                    # Bounded cache: drop expired, then oldest, past the cap.
                    for k in [k for k, (exp, _) in self._cache.items() if exp <= now]:
                        del self._cache[k]
                    while len(self._cache) >= MAX_CACHE_ENTRIES:
                        oldest = min(self._cache, key=lambda k: self._cache[k][0])
                        del self._cache[oldest]
                    self._cache[url] = (now + self.cache_ttl, result)
        return self._record(result)

    # --- endpoint wrappers -------------------------------------------------
    def search(self, query: str) -> ApiResult:
        return self.get("search", "/search", {"query": query})

    def coin(self, coin_id: str) -> ApiResult:
        return self.get("coin", f"/coins/{urllib.parse.quote(coin_id, safe='')}", {
            "localization": "false", "tickers": "false", "market_data": "true",
            "community_data": "true", "developer_data": "true", "sparkline": "false",
        })

    def coin_by_contract(self, contract: str) -> ApiResult:
        return self.get("coin_by_contract", f"/coins/{SOLANA_NETWORK}/contract/{urllib.parse.quote(contract, safe='')}")

    def market_chart(self, coin_id: str, days: int = 30) -> ApiResult:
        return self.get("market_chart", f"/coins/{urllib.parse.quote(coin_id, safe='')}/market_chart",
                        {"vs_currency": "usd", "days": days})

    def onchain_token(self, address: str) -> ApiResult:
        return self.get("onchain_token", f"/onchain/networks/{SOLANA_NETWORK}/tokens/{urllib.parse.quote(address, safe='')}")

    def onchain_pools(self, address: str) -> ApiResult:
        return self.get("onchain_pools",
                        f"/onchain/networks/{SOLANA_NETWORK}/tokens/{urllib.parse.quote(address, safe='')}/pools")

    def onchain_top_holders(self, address: str) -> ApiResult:
        return self.get("onchain_top_holders",
                        f"/onchain/networks/{SOLANA_NETWORK}/tokens/{urllib.parse.quote(address, safe='')}/top_holders")

    def category_markets(self, category: str, per_page: int = 10) -> ApiResult:
        return self.get("category_markets", "/coins/markets", {
            "vs_currency": "usd", "category": category, "order": "market_cap_desc",
            "per_page": per_page, "page": 1, "sparkline": "false",
        })

    def trending(self) -> ApiResult:
        return self.get("trending", "/search/trending")
