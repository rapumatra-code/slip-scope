# SlipScope execution plan

Captured 2026-12-08T03:24:04Z (live). Data by CoinGecko. SOL $59 (-3.3953736830834904 % 24h). Planned trade $2.5k (42.1372 SOL), fee assumption 25.0 bps.

Scanned 40 Solana pools (20 trending, 20 new). Median reserve $9.5k; median max trade at 1% impact $48; 34 fragile/micro, 23 under 24h old, 4 clean at your size.

## Best execution right now

| Pool | Score | Reserve | Max @1% | Your impact | Round-trip est. | Verdict |
|---|---|---|---|---|---|---|
| ZEC / SOL (orca) | 90 | $2.83M | $14.3k | 0.1761% | ~0.8521% | Clean execution at this size |
| CATE / SOL (pumpswap) | 88 | $1.25M | $6.3k | 0.3991% | ~1.2982% | Clean execution at this size |
| AVA / SOL (raydium) | 86 | $970.4k | $4.9k | 0.5126% | ~1.5252% | Acceptable — set slippage tolerance above the estimate |
| CLAUDIA / SOL (pumpswap) | 84 | $495.7k | $2.5k | 0.9987% | ~2.4974% | Acceptable — set slippage tolerance above the estimate |
| QTC / USDC (raydium-clmm) | 83 | $1.13M | $5.7k | 0.4398% | ~1.3796% | Clean execution at this size |
| Fartcoin / SOL (raydium) | 81 | $3.69M | $18.7k | 0.1352% | ~0.7703% | Clean execution at this size |
| mihao / SOL (pumpswap) | 78 | $221.6k | $1.1k | 2.2069% | ~4.9138% | Punishing impact — size down or use a deeper pool |
| QI / SOL (pumpswap) | 76 | $92.0k | $465 | 5.1525% | ~10.805% | Punishing impact — size down or use a deeper pool |
| JOB / SOL (pumpswap) | 76 | $216.2k | $1.1k | 2.2605% | ~5.0209% | Punishing impact — size down or use a deeper pool |
| Pois / SOL (pumpswap) | 74 | $119.4k | $603 | 4.02% | ~8.54% | Punishing impact — size down or use a deeper pool |

## Position sizing (capital $20.0k, risk 0.5%, stop 15%)

| Pool | By risk | By liquidity | Suggested | Binding constraint |
|---|---|---|---|---|
| ZEC / SOL | $667 | $14.3k | **$667** | risk |
| CATE / SOL | $667 | $6.3k | **$667** | risk |
| AVA / SOL | $667 | $4.9k | **$667** | risk |
| CLAUDIA / SOL | $667 | $2.5k | **$667** | risk |
| QTC / USDC | $667 | $5.7k | **$667** | risk |
| QI / SOL | $667 | $465 | **$465** | liquidity |
| Pois / SOL | $667 | $603 | **$603** | liquidity |
| Pistacio / SOL | $667 | $216 | **$216** | liquidity |

## Flags to respect

- **ZEC / SOL**: OVERHEATED: 24h volume is 4.2x reserve
- **mihao / SOL**: FRAGILE_LIQUIDITY: reserve $221,563; OVERHEATED: 24h volume is 3.1x reserve
- **QI / SOL**: FRAGILE_LIQUIDITY: reserve $92,040
- **JOB / SOL**: FRAGILE_LIQUIDITY: reserve $216,194; OVERHEATED: 24h volume is 4.8x reserve
- **Pois / SOL**: FRAGILE_LIQUIDITY: reserve $119,378; OVERHEATED: 24h volume is 6.8x reserve
- **Pistacio / SOL**: MICRO_LIQUIDITY: reserve $42,816 — even $500 moves price hard; EXTREME_TURNOVER: 24h volume is 20.6x reserve — verify flow is real; PRICE_MOON_24H: +251% in 24h — exit liquidity may be crowded
- **Suzy / SOL**: YOUNG_POOL: created 3.6d ago; MICRO_LIQUIDITY: reserve $47,362 — even $500 moves price hard; OVERHEATED: 24h volume is 5.3x reserve
- **duh / SOL**: MICRO_LIQUIDITY: reserve $28,101 — even $500 moves price hard; EXTREME_TURNOVER: 24h volume is 11.5x reserve — verify flow is real
- **Blip / WBTC**: YOUNG_POOL: created 1.6d ago; MICRO_LIQUIDITY: reserve $49,704 — even $500 moves price hard; EXTREME_TURNOVER: 24h volume is 14.9x reserve — verify flow is real
- **SATINU / SOL**: NEW_POOL: created 22.6h ago — liquidity can vanish or be pulled; FRAGILE_LIQUIDITY: reserve $120,167; EXTREME_TURNOVER: 24h volume is 28.5x reserve — verify flow is real; PRICE_MOON_24H: +756% in 24h — exit liquidity may be crowded

_Estimates from a constant-product approximation of public pool data. Concentrated-liquidity pools and aggregator routing can differ. Not financial advice — verify in your wallet/aggregator before signing._
