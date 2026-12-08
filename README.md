# SlipScope — what will this Solana trade actually cost?

**SlipScope** is an execution-cost and position-sizing planner for Solana DEX
traders. Before you sign a swap, it answers the questions that decide whether
a trade is viable at all:

- How much **price impact / slippage** will my trade size cause in this pool?
- What is the **maximum sensible trade size** at 0.5% / 1% / 2% impact?
- What does the **round trip** (in + out, fees included) really cost?
- Given my capital, risk % and stop distance, how big should the position be —
  and is **risk or liquidity** the binding constraint?
- Which trending/new pools are traps: micro liquidity, brand-new pools,
  extreme turnover, sell pressure, crowded exits?

It scans Solana's trending **and** newly created pools from CoinGecko's
on-chain API, scores execution quality transparently, and produces a
self-contained HTML dashboard, a markdown execution plan, and an evidence
JSON. Python standard library only, zero dependencies, no API key required.

![Overview and slippage curves](screenshots/01-overview-curves.png)
![Impact matrix](screenshots/02-impact-matrix.png)
![Position sizing](screenshots/03-sizing-flags.png)

## Quick start

```bash
python3 -m slipscope --demo                    # recorded real fixture, offline
python3 -m slipscope --trade 5000              # live CoinGecko data, $5k trade
python3 -m slipscope --trade 2500 --capital 20000 --risk-pct 0.5 --stop-pct 15
python3 -m slipscope --demo --pool SOL         # filter by pool name
python3 -m slipscope --demo --json             # evidence JSON to stdout
python3 -m unittest discover -s tests          # 24 tests, no network
```

Outputs land in `out/`: `dashboard.html` (open in any browser, no server),
`execution-plan.md`, `evidence.json`.

Example (recorded live fixture, 2026-12-08, SOL $59.33): of 40 pools scanned
(20 trending + 20 new), median reserve was only **$19.8k**, so the median max
trade at 1% impact was **$100**; 33/40 pools were fragile/micro and only
3 were "clean" for a $5,000 trade. The deepest, ZEC/SOL on Orca ($2.81M
reserve, score 90), takes $14.2k at 1% impact; a $5k trade there costs an
estimated 0.35% impact + 0.25% fee ≈ 1.21% round trip (~$60). That gap —
between where attention is and where liquidity is — is the product.

## How the CoinGecko API is used

| Endpoint | Used for |
|---|---|
| `GET /onchain/networks/solana/trending_pools` | Pools traders are looking at: reserve, 24h/1h volume, buys/sells/unique traders, price change, pool age, DEX |
| `GET /onchain/networks/solana/new_pools` | Freshly created pools — where age/liquidity risk is highest and sizing discipline matters most |
| `GET /simple/price?ids=solana&vs_currencies=usd&include_24hr_change=true` | SOL price so trade sizes can be read in SOL as well as USD |

Public API by default — **no key required**. If `COINGECKO_API_KEY` is set in
the environment, requests switch to the Pro host with the `x-cg-pro-api-key`
header (see `.env.example`); the key is never printed, logged, cached, or
written to any output. Responses are disk-cached for 5 minutes
(`SLIPSCOPE_CACHE_DIR`), and HTTP 429/5xx are retried with backoff honouring
`Retry-After`. Every output carries "Data by CoinGecko" attribution, the
capture timestamp, the source (live vs recorded fixture) and the endpoints.

`fixtures/demo.json` is a **real recorded fixture**: verbatim public-API
responses captured 2026-12-08T02:47:02Z (`source: recorded-live`), so the
demo and tests run offline with honest numbers. Re-record any time with
`python3 tools_record_fixture.py`.

## How Solana is used

- The universe is Solana DEX pools only (Raydium, Orca, PumpSwap, Meteora, …)
  from CoinGecko's Solana on-chain network data.
- Trade sizes are expressed in SOL at the live SOL price, the unit Solana
  traders actually think in.
- Risk flags target Solana long-tail realities: sub-24h pools, micro
  reserves, pump-style extreme turnover, buy-frenzy/sell-pressure flow.
- Read-only: no wallet connection, no signing, no transactions. SlipScope
  plans the trade; your wallet/aggregator executes it.

## Methodology

Constant-product approximation. A pool with total reserve `R` USD holds about
`x = R/2` on the input side, so a trade of `T` USD has estimated price
impact `T / (x + T)`. Inverting gives the max trade at target impact `s`:
`s·x / (1 − s)`. One-way cost = impact + fee (default assumption 25 bps,
`--fee-bps` to change); round-trip ≈ 2× one-way assuming unchanged exit
liquidity, labelled as an estimate. Chunk counts show how many pieces a
trade needs for ≤1% impact per chunk **if** liquidity replenishes between
chunks — splitting inside one untouched pool does not reduce total impact.

Position sizing is classic fixed-fractional: risk budget = capital × risk%;
position by risk = risk budget / stop distance. Suggested size is the smaller
of that and the pool's max trade at 1% impact, with the binding constraint
named. On long-tail Solana pools, liquidity usually binds first.

Execution score (0–100, components shown in evidence JSON): depth 40
(log reserve), turnover sanity 20 (volume/reserve sweet spot 0.25–1×), pool
age 15, trader breadth 15 (log unique traders), flow balance 10 (buy share
near 50%). A high score means "cheap and calm to trade", **not** "good
investment".

### Limitations — read before trading

- Concentrated-liquidity pools (Orca Whirlpools, Raydium CLMM) can be deeper
  or shallower near spot than `R/2` implies; aggregators route across pools.
  Treat numbers as planning estimates and verify the quote before signing.
- Reserve/volume are snapshots; long-tail pools reprice in seconds.
- The fee is an assumption (default 25 bps), not read per-pool.
- **Not financial advice.** SlipScope estimates execution cost; it does not
  recommend any token or trade.

## Project layout

```
slipscope/   coingecko.py (client, cache, 429 retry) · model.py (impact/sizing maths)
             pools.py (parsing, flags, score) · report.py (HTML/MD/JSON) · cli.py
tests/       24 unittest tests (maths, flags, fixture end-to-end; no network)
fixtures/    demo.json — recorded real CoinGecko responses, labelled
screenshots/ dashboard renders from the fixture
out/         generated dashboard.html · execution-plan.md · evidence.json
```

## License

MIT — see `LICENSE`. Data by CoinGecko (https://www.coingecko.com).
