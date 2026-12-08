# SlipScope — demo video script (≤3:00)

Record screen + voiceover (or AI narration, disclosed). Terminal font large.
Pre-open: terminal in repo root, `out/dashboard.html` in a browser tab.

**0:00–0:25 — The problem**
"On Solana, the chart is not the cost. A trending pool can look liquid and
still eat 5% of your trade in price impact — and the exit costs the same
again. SlipScope answers one question before you sign: what will this trade
actually cost?"

**0:25–0:55 — One command, live data**
Run: `python3 -m slipscope --trade 5000`
"One command, no API key, Python standard library only. It pulls Solana
trending and newly-created pools plus the SOL price from CoinGecko, and
ranks 40 pools by execution quality. Notice the headline: median reserve is
under twenty thousand dollars, so the median max trade at one percent impact
is about a hundred dollars. Only three pools are clean at five thousand."

**0:55–1:35 — Dashboard: curves + matrix**
Switch to `out/dashboard.html`, scroll slowly.
"Slippage curves for the top five pools — flatter is deeper. The impact
matrix prices every pool from a hundred dollars to fifty thousand, green to
red. And every pool shows its max trade at half, one and two percent impact,
plus the round-trip cost including fees."

**1:35–2:15 — Position sizing**
Scroll to the planner; or run
`python3 -m slipscope --trade 2500 --capital 20000 --risk-pct 0.5 --stop-pct 15`.
"Sizing is risk-based — capital times risk percent over stop distance — but
capped by what the pool can absorb at one percent impact. SlipScope names
the binding constraint. On long-tail Solana pools, liquidity usually binds
before your risk budget does."

**2:15–2:45 — Flags + honesty**
Scroll to verdicts/flags.
"New pools, micro liquidity, extreme turnover, sell pressure — flagged with
the trigger values. The model is a constant-product approximation, shown in
the README with its limits. Estimates, not financial advice; verify the quote
before signing."

**2:45–3:00 — Close**
"SlipScope: size the trade to the pool, not to the hype. Open source, MIT,
data by CoinGecko."
Show repo URL + dashboard. End.
