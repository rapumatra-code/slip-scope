"""CoinGecko client for SlipScope: public API by default, optional Pro key.

No key is required. If COINGECKO_API_KEY is set in the environment, requests
go to the Pro host with the x-cg-pro-api-key header. The key is never printed,
logged, cached to disk, or written into any output file.
Responses are disk-cached for 5 minutes; HTTP 429 (and transient 5xx) are
retried with backoff. Data by CoinGecko (https://www.coingecko.com).
"""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PUBLIC_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"

ENDPOINTS = {
    "solana_trending_pools": "/onchain/networks/solana/trending_pools",
    "solana_new_pools": "/onchain/networks/solana/new_pools",
    "sol_price": "/simple/price?ids=solana&vs_currencies=usd&include_24hr_change=true",
}


class CoinGeckoError(RuntimeError):
    pass


class CoinGeckoClient:
    def __init__(self, cache_dir=None, ttl_seconds=300, timeout=30, sleep=time.sleep):
        self.api_key = os.environ.get("COINGECKO_API_KEY") or None
        self.base = PRO_BASE if self.api_key else PUBLIC_BASE
        self.ttl = ttl_seconds
        self.timeout = timeout
        self._sleep = sleep
        self.cache_dir = Path(
            cache_dir or os.environ.get("SLIPSCOPE_CACHE_DIR") or ".cache/slipscope"
        )

    def _headers(self):
        headers = {
            "Accept": "application/json",
            "User-Agent": "SlipScope/1.0 (+https://www.coingecko.com)",
        }
        if self.api_key:
            headers["x-cg-pro-api-key"] = self.api_key
        return headers

    def get(self, path, use_cache=True):
        url = self.base + path
        cache_file = self.cache_dir / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
        if use_cache and cache_file.exists():
            try:
                cached = json.loads(cache_file.read_text())
                if time.time() - cached["fetched_at_epoch"] < self.ttl:
                    return cached["payload"]
            except Exception:
                pass  # corrupt cache: fall through to network
        last_exc = None
        for attempt in range(4):
            req = urllib.request.Request(url, headers=self._headers())
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                last_exc = exc
                if exc.code == 429 or exc.code >= 500:
                    if attempt < 3:
                        retry_after = exc.headers.get("Retry-After") if exc.headers else None
                        try:
                            wait = min(float(retry_after), 30.0) if retry_after else 2.0 * (attempt + 1)
                        except ValueError:
                            wait = 2.0 * (attempt + 1)
                        self._sleep(wait)
                        continue
                raise CoinGeckoError(
                    f"CoinGecko request failed for {path}: HTTP {exc.code}. "
                    "Use --demo for the recorded fixture, wait and retry, "
                    "or set COINGECKO_API_KEY (see .env.example)."
                ) from exc
            except Exception as exc:  # URLError, timeout, bad JSON
                last_exc = exc
                if attempt < 3:
                    self._sleep(2.0 * (attempt + 1))
        else:
            raise CoinGeckoError(
                f"CoinGecko request failed for {path}: {last_exc}. "
                "The public API is rate-limited; wait a minute, use --demo, "
                "or set COINGECKO_API_KEY (see .env.example)."
            ) from last_exc
        if use_cache:
            try:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(
                    json.dumps({"url": url, "fetched_at_epoch": time.time(), "payload": payload})
                )
            except OSError:
                pass
        return payload

    def fetch_all(self, use_cache=True):
        """Fetch the three datasets SlipScope needs, with provenance."""
        return {
            "captured_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": "live",
            "endpoints": {k: self.base + v for k, v in ENDPOINTS.items()},
            "solana_trending_pools": self.get(ENDPOINTS["solana_trending_pools"], use_cache),
            "solana_new_pools": self.get(ENDPOINTS["solana_new_pools"], use_cache),
            "sol_price": self.get(ENDPOINTS["sol_price"], use_cache),
        }


def load_fixture(path):
    data = json.loads(Path(path).read_text())
    for key in ("captured_at", "solana_trending_pools", "solana_new_pools", "sol_price"):
        if key not in data:
            raise ValueError(f"fixture missing {key}")
    data.setdefault("source", "recorded-fixture")
    return data
