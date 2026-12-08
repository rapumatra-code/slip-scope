"""Render SlipScope outputs: self-contained HTML dashboard, execution-plan
markdown, and evidence JSON. No external assets; inline SVG only."""
import html
import json
import math
from pathlib import Path

from .model import impact_pct, plan_position
from .pools import TRADE_SIZES_USD

DISCLAIMER = (
    "Estimates from a constant-product approximation of public pool data. "
    "Concentrated-liquidity pools and aggregator routing can differ. "
    "Not financial advice — verify in your wallet/aggregator before signing."
)


def money(value):
    if value is None:
        return "—"
    if abs(value) >= 1_000_000:
        return f"${value / 1e6:,.2f}M"
    if abs(value) >= 1_000:
        return f"${value / 1e3:,.1f}k"
    return f"${value:,.0f}"


def _impact_class(pct):
    if pct is None:
        return ""
    if pct <= 0.5:
        return "good"
    if pct <= 1:
        return "ok"
    if pct <= 2:
        return "warn"
    return "bad"


def slippage_curve_svg(pools, width=860, height=300):
    """Impact % (y, capped 10%) vs trade size USD (x, log) for top pools."""
    top = [p for p in pools if p["reserve_usd"]][:5]
    if not top:
        return ""
    colours = ["#22c55e", "#38bdf8", "#f59e0b", "#f472b6", "#a78bfa"]
    x0, x1, y0, y1 = 64, width - 170, 24, height - 44
    lo, hi = math.log10(50), math.log10(100_000)

    def px(trade):
        return x0 + (math.log10(trade) - lo) / (hi - lo) * (x1 - x0)

    def py(pct):
        return y1 - min(pct, 10.0) / 10.0 * (y1 - y0)

    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Slippage curves">']
    for pct in (0.5, 1, 2, 5, 10):
        parts.append(
            f'<line x1="{x0}" y1="{py(pct):.0f}" x2="{x1}" y2="{py(pct):.0f}" class="grid"/>'
            f'<text x="{x0 - 8}" y="{py(pct) + 4:.0f}" text-anchor="end" class="axis">{pct:g}%</text>'
        )
    for trade in (100, 1_000, 10_000, 100_000):
        parts.append(
            f'<text x="{px(trade):.0f}" y="{height - 22}" text-anchor="middle" class="axis">'
            f"${trade:,}</text>"
        )
    sizes = [50 * (2000 ** (i / 40)) for i in range(41)]  # 50 .. 100k log steps
    for i, pool in enumerate(top):
        pts = " ".join(
            f"{px(s):.1f},{py(impact_pct(s, pool['reserve_usd'])):.1f}" for s in sizes
        )
        parts.append(
            f'<polyline points="{pts}" fill="none" stroke="{colours[i]}" stroke-width="2.5"/>'
            f'<text x="{x1 + 12}" y="{y0 + 18 + i * 22}" fill="{colours[i]}" class="legend">'
            f"{html.escape(pool['name'][:22])}</text>"
        )
    parts.append("</svg>")
    return "".join(parts)


def render_dashboard(result, capital=10_000.0, risk_pct=1.0, stop_pct=20.0):
    s = result["summary"]
    pools = result["pools"]
    esc = html.escape
    rows = []
    for p in pools:
        yt = p["your_trade"] or {}
        flags = "<br>".join(esc(f) for f in p["flags"]) or "—"
        rows.append(
            "<tr>"
            f"<td><strong>{esc(p['name'])}</strong><br><span class='mut'>{esc(p['dex'] or '?')} · "
            f"{p['origin']} · {esc(str(p['address'] or ''))[:8]}…</span></td>"
            f"<td>{p['execution_score']:.0f}</td>"
            f"<td>{money(p['reserve_usd'])}<br><span class='mut'>{p['depth_tier']}</span></td>"
            f"<td>{money(p['volume_h24_usd'])}<br><span class='mut'>{esc(p['heat'])}"
            f"{' · ' + format(p['vol_reserve_ratio'], '.2f') + 'x' if p['vol_reserve_ratio'] is not None else ''}</span></td>"
            f"<td>{money(p['max_trade_usd'].get('0.5pct'))} / {money(p['max_trade_usd'].get('1pct'))}"
            f" / {money(p['max_trade_usd'].get('2pct'))}</td>"
            f"<td class='{_impact_class(yt.get('impact_pct'))}'>"
            f"{yt.get('impact_pct', '—')}%<br><span class='mut'>round-trip ~"
            f"{yt.get('round_trip_cost_pct_est', '—')}% ({money(yt.get('round_trip_cost_usd_est'))})</span></td>"
            f"<td>{esc(p['verdict'])}<br><span class='mut'>{flags}</span></td>"
            "</tr>"
        )
    matrix_rows = []
    for p in pools[:12]:
        cells = "".join(
            f"<td class='{_impact_class(p['impact_by_size_pct'].get(str(size)))}'>"
            f"{p['impact_by_size_pct'].get(str(size), '—')}%</td>"
            for size in TRADE_SIZES_USD
        )
        matrix_rows.append(f"<tr><td>{esc(p['name'])}</td>{cells}</tr>")
    plan_rows = []
    ranked = [p for p in pools if p["reserve_usd"]]
    liq = [p for p in ranked[5:]
           if plan_position(capital, risk_pct, stop_pct, p["reserve_usd"])["binding_constraint"] == "liquidity"][:3]
    for p in ranked[:5] + liq:
        if not p["reserve_usd"]:
            continue
        plan = plan_position(capital, risk_pct, stop_pct, p["reserve_usd"])
        plan_rows.append(
            "<tr>"
            f"<td>{esc(p['name'])}</td><td>{money(plan['position_by_risk_usd'])}</td>"
            f"<td>{money(plan['position_by_liquidity_usd'])}</td>"
            f"<td><strong>{money(plan['suggested_position_usd'])}</strong></td>"
            f"<td>{plan['binding_constraint']}</td>"
            f"<td>{plan['impact_at_suggested_pct']}%</td>"
            f"<td>{money(plan['loss_if_stopped_usd'])}</td></tr>"
        )
    size_headers = "".join(f"<th>${size:,}</th>" for size in TRADE_SIZES_USD)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SlipScope — Solana DEX execution-cost planner</title>
<style>
body{{font-family:system-ui,sans-serif;background:#0b1220;color:#e2e8f0;margin:0;padding:32px}}
h1{{margin:0 0 4px}} .mut{{color:#94a3b8;font-size:.85em}}
.cards{{display:flex;gap:12px;flex-wrap:wrap;margin:20px 0}}
.card{{background:#111c30;border:1px solid #1e293b;border-radius:14px;padding:14px 18px;min-width:150px}}
.card b{{font-size:1.5em;display:block}}
table{{border-collapse:collapse;width:100%;margin:12px 0 28px;font-size:.92em}}
th,td{{border-bottom:1px solid #1e293b;padding:8px;text-align:left;vertical-align:top}}
.good{{color:#22c55e}} .ok{{color:#a3e635}} .warn{{color:#f59e0b}} .bad{{color:#f87171}}
.grid{{stroke:#1e293b}} .axis,.legend{{fill:#94a3b8;font-size:13px}}
section{{background:#0f1830;border:1px solid #1e293b;border-radius:16px;padding:20px;margin:20px 0}}
</style></head><body>
<h1>SlipScope — what will this Solana trade actually cost?</h1>
<p class="mut">Execution-cost &amp; position-sizing planner for Solana DEX pools ·
captured {esc(str(result['captured_at']))} ({esc(str(result['source']))}) · Data by CoinGecko ·
your trade {money(s['trade_usd'])} ({s['trade_in_sol']} SOL @ {money(s['sol_price_usd'])}) ·
fee assumption {s['fee_bps_assumption']} bps</p>
<div class="cards">
<div class="card"><b>{s['pool_count']}</b>pools scanned ({s['trending_count']} trending + {s['new_count']} new)</div>
<div class="card"><b>{money(s['median_reserve_usd'])}</b>median reserve</div>
<div class="card"><b>{money(s['median_max_trade_1pct_usd'])}</b>median max trade @1% impact</div>
<div class="card"><b>{s['fragile_or_micro_count']}</b>fragile/micro pools</div>
<div class="card"><b>{s['new_pool_under_24h_count']}</b>pools &lt;24h old</div>
<div class="card"><b>{s['clean_at_your_size_count']}</b>clean at your size</div>
</div>
<section><h2>Slippage curves — top 5 pools by execution score</h2>
{slippage_curve_svg(pools)}
<p class="mut">Estimated price impact vs trade size (constant-product model, input side ≈ reserve/2). Flatter = deeper.</p></section>
<section><h2>Impact matrix — estimated price impact by trade size</h2>
<table><tr><th>Pool</th>{size_headers}</tr>{''.join(matrix_rows)}</table></section>
<section><h2>Position-sizing planner</h2>
<p class="mut">Capital {money(capital)}, risk {risk_pct:g}% per trade, stop {stop_pct:g}% →
risk budget {money(capital * risk_pct / 100)}. Suggested size = min(risk sizing, max trade @1% impact).
On long-tail Solana pools, liquidity usually binds before risk appetite does.</p>
<table><tr><th>Pool</th><th>By risk</th><th>By liquidity (@1%)</th><th>Suggested</th>
<th>Binding</th><th>Impact</th><th>Loss if stopped</th></tr>{''.join(plan_rows)}</table></section>
<section><h2>All pools, ranked by execution score</h2>
<table><tr><th>Pool</th><th>Score</th><th>Reserve</th><th>24h volume / heat</th>
<th>Max trade @0.5/1/2%</th><th>Your trade impact</th><th>Verdict &amp; flags</th></tr>
{''.join(rows)}</table></section>
<p class="mut">{DISCLAIMER}<br>Data by CoinGecko (https://www.coingecko.com) ·
endpoints: {esc(', '.join(result['endpoints'].values()))}</p>
</body></html>
"""


def render_plan_md(result, capital=10_000.0, risk_pct=1.0, stop_pct=20.0):
    s = result["summary"]
    lines = [
        "# SlipScope execution plan",
        "",
        f"Captured {result['captured_at']} ({result['source']}). Data by CoinGecko. "
        f"SOL {money(s['sol_price_usd'])} ({s['sol_change_24h_pct']} % 24h). "
        f"Planned trade {money(s['trade_usd'])} ({s['trade_in_sol']} SOL), "
        f"fee assumption {s['fee_bps_assumption']} bps.",
        "",
        f"Scanned {s['pool_count']} Solana pools ({s['trending_count']} trending, "
        f"{s['new_count']} new). Median reserve {money(s['median_reserve_usd'])}; "
        f"median max trade at 1% impact {money(s['median_max_trade_1pct_usd'])}; "
        f"{s['fragile_or_micro_count']} fragile/micro, "
        f"{s['new_pool_under_24h_count']} under 24h old, "
        f"{s['clean_at_your_size_count']} clean at your size.",
        "",
        "## Best execution right now",
        "",
        "| Pool | Score | Reserve | Max @1% | Your impact | Round-trip est. | Verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in result["pools"][:10]:
        yt = p["your_trade"] or {}
        lines.append(
            f"| {p['name']} ({p['dex']}) | {p['execution_score']:.0f} | {money(p['reserve_usd'])} "
            f"| {money(p['max_trade_usd'].get('1pct'))} | {yt.get('impact_pct', '—')}% "
            f"| ~{yt.get('round_trip_cost_pct_est', '—')}% | {p['verdict']} |"
        )
    lines += [
        "",
        f"## Position sizing (capital {money(capital)}, risk {risk_pct:g}%, stop {stop_pct:g}%)",
        "",
        "| Pool | By risk | By liquidity | Suggested | Binding constraint |",
        "|---|---|---|---|---|",
    ]
    ranked = [p for p in result["pools"] if p["reserve_usd"]]
    liq = [p for p in ranked[5:]
           if plan_position(capital, risk_pct, stop_pct, p["reserve_usd"])["binding_constraint"] == "liquidity"][:3]
    for p in ranked[:5] + liq:
        plan = plan_position(capital, risk_pct, stop_pct, p["reserve_usd"])
        lines.append(
            f"| {p['name']} | {money(plan['position_by_risk_usd'])} "
            f"| {money(plan['position_by_liquidity_usd'])} "
            f"| **{money(plan['suggested_position_usd'])}** | {plan['binding_constraint']} |"
        )
    lines += ["", "## Flags to respect", ""]
    flagged = [p for p in result["pools"] if p["flags"]][:10]
    if flagged:
        for p in flagged:
            lines.append(f"- **{p['name']}**: " + "; ".join(p["flags"]))
    else:
        lines.append("- None.")
    lines += ["", f"_{DISCLAIMER}_", ""]
    return "\n".join(lines)


def write_outputs(result, out_dir, capital=10_000.0, risk_pct=1.0, stop_pct=20.0):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "dashboard.html").write_text(render_dashboard(result, capital, risk_pct, stop_pct))
    (out / "execution-plan.md").write_text(render_plan_md(result, capital, risk_pct, stop_pct))
    evidence = {
        "tool": "SlipScope",
        "captured_at": result["captured_at"],
        "source": result["source"],
        "endpoints": result["endpoints"],
        "attribution": "Data by CoinGecko (https://www.coingecko.com)",
        "methodology": (
            "Constant-product impact = T/(R/2+T); max trade at target s = s*(R/2)/(1-s); "
            "execution score = depth 40 + turnover sanity 20 + age 15 + trader breadth 15 "
            "+ flow balance 10. Estimates only; not financial advice."
        ),
        "summary": result["summary"],
        "pools": result["pools"],
    }
    (out / "evidence.json").write_text(json.dumps(evidence, indent=2))
    return out
