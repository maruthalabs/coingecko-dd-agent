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
can be injected for tests: transport(url, headers) -> (status, parsed_json).
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

SOLANA_NETWORK = "solana"
Transport = Callable[[str, dict], "tuple[int, Any]"]


def connector_transport(helper_path: str) -> Transport:
    """Transport that shells out to a credential helper (see from_env).

    The helper is invoked as ``<helper> get --url <url>`` and must print
    one JSON object with ``status`` and ``data`` fields. Headers built by
    this client are ignored on this path; the helper owns authentication.
    """
    import subprocess
    import sys

    def transport(url: str, headers: dict) -> "tuple[int, Any]":
        proc = subprocess.run(
            [sys.executable, helper_path, "get", "--url", url],
            capture_output=True, text=True, timeout=60,
        )
        payload = json.loads(proc.stdout.strip().splitlines()[-1])
        if payload.get("error"):
            raise RuntimeError(payload["error"])
        return payload.get("status"), payload.get("data")

    return transport


@dataclass
class ApiResult:
    name: str
    url: str
    status: Optional[int]
    data: Any = None
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None and self.data is not None


@dataclass
class CoinGeckoClient:
    api_key: Optional[str] = None
    plan: str = "demo"
    transport: Optional[Transport] = None
    sleeper: Callable[[float], None] = time.sleep
    timeout: float = 20.0
    provenance: list = field(default_factory=list)

    @classmethod
    def from_env(cls) -> "CoinGeckoClient":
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
        return cls(
            api_key=os.environ.get("COINGECKO_API_KEY") or None,
            plan=(os.environ.get("COINGECKO_PLAN") or "demo").lower(),
        )

    @property
    def base_url(self) -> str:
        if self.api_key and self.plan == "pro":
            return "https://pro-api.coingecko.com/api/v3"
        return "https://api.coingecko.com/api/v3"

    def _headers(self) -> dict:
        headers = {"Accept": "application/json", "User-Agent": "coingecko-dd-agent/0.1"}
        if self.api_key:
            if self.plan == "pro":
                headers["x-cg-pro-api-key"] = self.api_key
            else:
                headers["x-cg-demo-api-key"] = self.api_key
        return headers

    def _default_transport(self, url: str, headers: dict) -> "tuple[int, Any]":
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode("utf-8"))
            except Exception:
                return exc.code, None

    def get(self, name: str, path: str, params: Optional[dict] = None) -> ApiResult:
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        transport = self.transport or self._default_transport
        status, data = None, None
        for attempt in range(3):
            try:
                status, data = transport(url, self._headers())
            except Exception as exc:  # network failure: record, never raise
                result = ApiResult(name=name, url=url, status=None, error=f"network: {exc}")
                self.provenance.append(result)
                return result
            if status != 429:
                break
            if attempt < 2:
                self.sleeper(2.0 * (attempt + 1))
        if status != 200:
            result = ApiResult(name=name, url=url, status=status,
                               error=f"HTTP {status}")
        else:
            result = ApiResult(name=name, url=url, status=status, data=data)
        self.provenance.append(result)
        return result

    # --- endpoint wrappers -------------------------------------------------
    def search(self, query: str) -> ApiResult:
        return self.get("search", "/search", {"query": query})

    def coin(self, coin_id: str) -> ApiResult:
        return self.get("coin", f"/coins/{coin_id}", {
            "localization": "false", "tickers": "false", "market_data": "true",
            "community_data": "false", "developer_data": "false", "sparkline": "false",
        })

    def coin_by_contract(self, contract: str) -> ApiResult:
        return self.get("coin_by_contract", f"/coins/{SOLANA_NETWORK}/contract/{contract}")

    def market_chart(self, coin_id: str, days: int = 30) -> ApiResult:
        return self.get("market_chart", f"/coins/{coin_id}/market_chart",
                        {"vs_currency": "usd", "days": days})

    def onchain_token(self, address: str) -> ApiResult:
        return self.get("onchain_token", f"/onchain/networks/{SOLANA_NETWORK}/tokens/{address}")

    def onchain_pools(self, address: str) -> ApiResult:
        return self.get("onchain_pools",
                        f"/onchain/networks/{SOLANA_NETWORK}/tokens/{address}/pools")

    def onchain_top_holders(self, address: str) -> ApiResult:
        return self.get("onchain_top_holders",
                        f"/onchain/networks/{SOLANA_NETWORK}/tokens/{address}/top_holders")

    def category_markets(self, category: str, per_page: int = 10) -> ApiResult:
        return self.get("category_markets", "/coins/markets", {
            "vs_currency": "usd", "category": category, "order": "market_cap_desc",
            "per_page": per_page, "page": 1, "sparkline": "false",
        })

    def trending(self) -> ApiResult:
        return self.get("trending", "/search/trending")
