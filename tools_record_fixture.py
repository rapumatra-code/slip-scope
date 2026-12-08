"""Record a REAL live fixture from the public CoinGecko API.

Run: python3 tools_record_fixture.py
Writes fixtures/demo.json labelled source=recorded-live with captured_at.
No API key is used or stored.
"""
import json
from pathlib import Path

from slipscope.coingecko import CoinGeckoClient

def main():
    data = CoinGeckoClient().fetch_all(use_cache=False)
    data["source"] = "recorded-live"
    data["note"] = ("Real responses from the public CoinGecko API, recorded "
                    "verbatim for the offline --demo mode. Data by CoinGecko.")
    out = Path("fixtures/demo.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(data, indent=1))
    print(f"recorded {out} at {data['captured_at']}: "
          f"{len(data['solana_trending_pools'].get('data', []))} trending, "
          f"{len(data['solana_new_pools'].get('data', []))} new pools, "
          f"SOL ${data['sol_price']['solana']['usd']}")

if __name__ == "__main__":
    main()
