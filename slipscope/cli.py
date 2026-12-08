"""SlipScope CLI.

Examples:
  python3 -m slipscope --demo                 # recorded real fixture, offline
  python3 -m slipscope --trade 5000           # live CoinGecko data
  python3 -m slipscope --trade 2500 --capital 20000 --risk-pct 0.5 --stop-pct 15
  python3 -m slipscope --demo --pool SOL      # filter pools by name substring
  python3 -m slipscope --demo --json          # print evidence JSON to stdout
"""
import argparse
import json
import sys
from pathlib import Path

from .coingecko import CoinGeckoClient, CoinGeckoError, load_fixture
from .pools import analyse
from .report import money, write_outputs

DEFAULT_FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "demo.json"


def build_parser():
    p = argparse.ArgumentParser(prog="slipscope", description=__doc__)
    p.add_argument("--demo", action="store_true", help="use the recorded fixture (offline)")
    p.add_argument("--fixture", default=str(DEFAULT_FIXTURE), help="fixture path for --demo")
    p.add_argument("--trade", type=float, default=1000.0, help="your trade size in USD")
    p.add_argument("--capital", type=float, default=10_000.0, help="capital in USD for sizing")
    p.add_argument("--risk-pct", type=float, default=1.0, help="risk %% of capital per trade")
    p.add_argument("--stop-pct", type=float, default=20.0, help="stop-loss distance %%")
    p.add_argument("--fee-bps", type=float, default=25.0, help="assumed pool fee in bps")
    p.add_argument("--pool", default=None, help="only pools whose name contains this text")
    p.add_argument("--out", default="out", help="output directory")
    p.add_argument("--no-cache", action="store_true", help="bypass the 5-minute disk cache")
    p.add_argument("--json", action="store_true", help="print evidence JSON instead of a summary")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.trade <= 0 or args.capital <= 0:
        print("error: --trade and --capital must be positive", file=sys.stderr)
        return 2
    try:
        if args.demo:
            data = load_fixture(args.fixture)
        else:
            data = CoinGeckoClient().fetch_all(use_cache=not args.no_cache)
    except (CoinGeckoError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    result = analyse(data, trade_usd=args.trade, fee_bps=args.fee_bps)
    if args.pool:
        needle = args.pool.lower()
        result["pools"] = [p for p in result["pools"] if needle in p["name"].lower()]
    out = write_outputs(result, args.out, args.capital, args.risk_pct, args.stop_pct)
    if args.json:
        print((out / "evidence.json").read_text())
        return 0
    s = result["summary"]
    print(
        f"SlipScope · {result['captured_at']} ({result['source']}) · Data by CoinGecko\n"
        f"SOL {money(s['sol_price_usd'])} · your trade {money(s['trade_usd'])} "
        f"({s['trade_in_sol']} SOL) · {s['pool_count']} pools, "
        f"median max @1% impact {money(s['median_max_trade_1pct_usd'])}, "
        f"{s['clean_at_your_size_count']} clean at your size\n"
    )
    for p in result["pools"][:10]:
        yt = p["your_trade"] or {}
        print(
            f"{p['execution_score']:5.0f}  {p['name'][:34]:34s} reserve {money(p['reserve_usd']):>9s} "
            f"max@1% {money(p['max_trade_usd'].get('1pct')):>9s} "
            f"impact {yt.get('impact_pct', '—')}%  {p['verdict']}"
        )
        for flag in p["flags"][:2]:
            print(f"       ! {flag}")
    print(f"\nWrote {out}/dashboard.html, {out}/execution-plan.md, {out}/evidence.json")
    print("Estimates only — not financial advice.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
