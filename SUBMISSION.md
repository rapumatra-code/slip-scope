# SlipScope — Superteam Earn Long Tail submission (Trading & Financial Markets track)

Deadline: **2026-12-15 23:59 UTC**. Track: **Trading & Financial Markets**
(one project, one track — distinct from TailScope/AI Agents and
SectorTide/Analytics). Prizes: 1st $3,000 / 2nd $2,000 / 3rd $1,250 USDC.
CoinGecko Analyst API key form: already submitted (do not resubmit; key
arrives by email, never paste it in chat or commit it). SlipScope needs no key.

## Steps only Rama can do (≈15 minutes)

1. Create a **public** GitHub repo named `slip-scope` (no README/license
   auto-init — this repo already has them).
2. Push this folder to it:
   ```bash
   cd ~/workspace/bounties/superteam-long-tail-trading
   git remote add origin https://github.com/rapumatra-code/slip-scope.git
   git push -u origin main
   ```
   (Adjust the username/URL to the repo you created. Verify the repo is
   public and README screenshots render.)
3. Record/upload the demo video (≤3 min) using `DEMO_SCRIPT.md`; upload to
   YouTube (unlisted is fine; disclose AI narration if used) and copy the link.
4. On Superteam Earn, open the Long Tail hackathon, choose the **Trading &
   Financial Markets** track, and submit as `gold-crowded-18` with the fields
   below **before 2026-12-15 23:59 UTC**. Screenshot the confirmation.

## Form fields (paste-ready)

**Project name:** SlipScope — Solana DEX execution-cost & position-sizing planner

**Tagline / one-liner:** Before you sign a Solana swap, know its true cost: price impact by trade size, max sensible size at 0.5/1/2%, round-trip cost, and risk-based position sizing capped by pool liquidity. Data by CoinGecko.

**Description:**
SlipScope is a trading tool for Solana DEX traders. It scans CoinGecko's Solana trending and newly-created on-chain pools (40 pools in the recorded example) and estimates execution cost with a transparent constant-product model: impact = T/(R/2+T), inverted for max trade at 0.5/1/2% impact, plus fee drag and round-trip cost. It ranks pools by a 0–100 execution score (depth, turnover sanity, age, trader breadth, flow balance — components shown), flags traps (new/micro-liquidity pools, extreme turnover, sell pressure, buy frenzy, crowded exits) with trigger values, and plans position size fixed-fractional style (capital × risk% / stop distance) capped by what the pool can absorb, naming whether risk or liquidity binds. In the recorded live fixture (2026-12-08, SOL $59.33) median reserve was $19.8k and median max trade at 1% impact just $100 — only 3 of 40 pools were clean for a $5,000 trade. One command produces a self-contained HTML dashboard (slippage curves, impact matrix, sizing planner), a markdown execution plan, and evidence JSON. Python standard library only, zero dependencies, no API key required (optional Pro key via env), 5-minute cache, 429 retry, 24 tests, recorded real fixture labelled for offline demo. Estimates only, model limits documented; not financial advice.

**GitHub repo:** https://github.com/rapumatra-code/slip-scope *(replace if the repo URL differs)*

**Demo video:** *(paste YouTube link after upload)*

**How CoinGecko API is used:** `GET /onchain/networks/solana/trending_pools` and `GET /onchain/networks/solana/new_pools` for pool reserve/volume/transactions/age/DEX; `GET /simple/price?ids=solana` to express sizes in SOL. Public API by default, optional Pro key via `COINGECKO_API_KEY` env (never committed), disk cache, 429 backoff, "Data by CoinGecko" attribution throughout. Full table in README.

**How Solana is used:** Universe is Solana DEX pools only (Raydium, Orca, PumpSwap, …); sizes shown in SOL at live price; flags target Solana long-tail realities (sub-24h pools, micro reserves, extreme turnover). Read-only — no wallet or transactions needed.

**Tech stack:** Python 3.10+ standard library only; inline SVG charts; unittest.

## Pre-submit checklist
- [ ] Repo public, README + 3 screenshots render, `.env.example` present, no real keys anywhere
- [ ] Video ≤3:00, link opens without login
- [ ] Trading & Financial Markets track selected (not AI Agents/Analytics — those are TailScope/SectorTide)
- [ ] Submitted before 2026-12-15 23:59 UTC; confirmation screenshot saved
