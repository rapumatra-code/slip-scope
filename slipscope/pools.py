"""Parse CoinGecko on-chain pool payloads and score execution quality."""
import math
import statistics
from datetime import datetime, timezone

from .model import (
    IMPACT_TARGETS_PCT,
    chunks_needed,
    cost_breakdown,
    depth_tier,
    heat_label,
    impact_pct,
    max_trade_for_impact,
)

TRADE_SIZES_USD = (100, 500, 1_000, 5_000, 10_000, 50_000)


def _f(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_time(text):
    if not text:
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def parse_pool(item, origin, now):
    """Normalise one CoinGecko on-chain pool object. `origin` is
    'trending' or 'new'; `now` is a tz-aware datetime for age maths."""
    a = item.get("attributes", {}) or {}
    rel = item.get("relationships", {}) or {}
    dex = ((rel.get("dex") or {}).get("data") or {}).get("id")
    reserve = _f(a.get("reserve_in_usd"))
    vol = a.get("volume_usd") or {}
    vol24 = _f(vol.get("h24"))
    tx = (a.get("transactions") or {}).get("h24") or {}
    buys, sells = tx.get("buys") or 0, tx.get("sells") or 0
    created = _parse_time(a.get("pool_created_at"))
    age_hours = (now - created).total_seconds() / 3600.0 if created else None
    heat, ratio = heat_label(vol24, reserve)
    name = a.get("name") or "?"
    return {
        "name": name,
        "base_symbol": name.split("/")[0].strip(),
        "address": a.get("address"),
        "dex": dex,
        "origin": origin,
        "reserve_usd": reserve,
        "volume_h24_usd": vol24,
        "volume_h1_usd": _f(vol.get("h1")),
        "buys_h24": buys,
        "sells_h24": sells,
        "unique_traders_h24": tx.get("unique_traders"),
        "buy_share_pct": round(100.0 * buys / (buys + sells), 1) if (buys + sells) else None,
        "base_price_usd": _f(a.get("base_token_price_usd")),
        "change_h24_pct": _f((a.get("price_change_percentage") or {}).get("h24")),
        "change_h1_pct": _f((a.get("price_change_percentage") or {}).get("h1")),
        "pool_created_at": a.get("pool_created_at"),
        "age_hours": round(age_hours, 2) if age_hours is not None else None,
        "depth_tier": depth_tier(reserve),
        "heat": heat,
        "vol_reserve_ratio": round(ratio, 3) if ratio is not None else None,
    }


def risk_flags(pool):
    """Plain-language execution risk flags, each with its trigger value."""
    flags = []
    age = pool["age_hours"]
    if age is not None and age < 24:
        flags.append(f"NEW_POOL: created {age:.1f}h ago — liquidity can vanish or be pulled")
    elif age is not None and age < 24 * 7:
        flags.append(f"YOUNG_POOL: created {age / 24:.1f}d ago")
    reserve = pool["reserve_usd"]
    if reserve is not None and reserve < 50_000:
        flags.append(f"MICRO_LIQUIDITY: reserve ${reserve:,.0f} — even $500 moves price hard")
    elif reserve is not None and reserve < 250_000:
        flags.append(f"FRAGILE_LIQUIDITY: reserve ${reserve:,.0f}")
    ratio = pool["vol_reserve_ratio"]
    if ratio is not None and ratio >= 10:
        flags.append(f"EXTREME_TURNOVER: 24h volume is {ratio:.1f}x reserve — verify flow is real")
    elif ratio is not None and ratio >= 3:
        flags.append(f"OVERHEATED: 24h volume is {ratio:.1f}x reserve")
    tx_total = pool["buys_h24"] + pool["sells_h24"]
    share = pool["buy_share_pct"]
    if share is not None and tx_total >= 100 and share < 40:
        flags.append(f"SELL_PRESSURE: only {share:.0f}% of 24h trades are buys")
    if share is not None and tx_total >= 100 and share > 65:
        flags.append(f"BUY_FRENZY: {share:.0f}% of 24h trades are buys — chasing risk")
    change = pool["change_h24_pct"]
    if change is not None and change <= -30:
        flags.append(f"PRICE_CRASH_24H: {change:.0f}% in 24h")
    if change is not None and change >= 100:
        flags.append(f"PRICE_MOON_24H: +{change:.0f}% in 24h — exit liquidity may be crowded")
    traders = pool["unique_traders_h24"]
    if traders is not None and traders < 50:
        flags.append(f"FEW_TRADERS: {traders} unique traders in 24h")
    return flags


def execution_score(pool):
    """0-100 execution-quality score with shown components.

    Depth 40 (log reserve), turnover sanity 20 (sweet spot 0.25x-1x),
    age 15, trader breadth 15 (log), flow balance 10 (buy share near 50%).
    A high score means 'cheap and calm to trade', not 'good investment'.
    """
    reserve = pool["reserve_usd"] or 0
    depth = 40 * max(0.0, min(1.0, (math.log10(reserve) - 3) / 4)) if reserve > 0 else 0.0
    ratio = pool["vol_reserve_ratio"]
    if ratio is None:
        turnover = 0.0
    elif 0.25 <= ratio <= 1:
        turnover = 20.0
    elif ratio < 0.25:
        turnover = 20 * ratio / 0.25
    else:
        turnover = max(0.0, 20 - 6 * math.log10(ratio))
    age = pool["age_hours"]
    if age is None:
        age_pts = 5.0
    elif age >= 24 * 30:
        age_pts = 15.0
    elif age >= 24 * 7:
        age_pts = 11.0
    elif age >= 24:
        age_pts = 7.0
    else:
        age_pts = 2.0
    traders = pool["unique_traders_h24"] or 0
    breadth = 15 * max(0.0, min(1.0, math.log10(traders + 1) / 3.5)) if traders else 0.0
    share = pool["buy_share_pct"]
    balance = 10 * max(0.0, 1 - abs(share - 50) / 50) if share is not None else 5.0
    parts = {
        "depth": round(depth, 1),
        "turnover_sanity": round(turnover, 1),
        "age": round(age_pts, 1),
        "trader_breadth": round(breadth, 1),
        "flow_balance": round(balance, 1),
    }
    return round(sum(parts.values()), 1), parts


def enrich(pool, trade_usd, fee_bps):
    """Attach execution estimates for the trader's chosen size + targets."""
    reserve = pool["reserve_usd"]
    out = dict(pool)
    out["flags"] = risk_flags(pool)
    score, parts = execution_score(pool)
    out["execution_score"] = score
    out["score_parts"] = parts
    if reserve and reserve > 0:
        out["max_trade_usd"] = {
            f"{t:g}pct": round(max_trade_for_impact(t, reserve), 2)
            for t in IMPACT_TARGETS_PCT
        }
        out["impact_by_size_pct"] = {
            str(s): round(impact_pct(s, reserve), 3) for s in TRADE_SIZES_USD
        }
        out["your_trade"] = cost_breakdown(trade_usd, reserve, fee_bps)
        out["chunks_for_1pct"] = chunks_needed(trade_usd, reserve, 1.0)
        out["verdict"] = verdict(out["your_trade"]["impact_pct"], out["flags"])
    else:
        out["max_trade_usd"] = {}
        out["impact_by_size_pct"] = {}
        out["your_trade"] = None
        out["chunks_for_1pct"] = None
        out["verdict"] = "No reserve data — do not trade blind"
    return out


def verdict(impact, flags):
    severe = any(f.startswith(("NEW_POOL", "MICRO_LIQUIDITY", "EXTREME_TURNOVER")) for f in flags)
    if impact <= 0.5 and not severe:
        return "Clean execution at this size"
    if impact <= 1.0 and not severe:
        return "Acceptable — set slippage tolerance above the estimate"
    if impact <= 2.0:
        return "Costly — consider a smaller size or splitting over time"
    return "Punishing impact — size down or use a deeper pool"


def analyse(data, trade_usd=1000.0, fee_bps=25):
    """Full analysis over a fetched/fixture payload."""
    captured = _parse_time(data.get("captured_at")) or datetime.now(timezone.utc)
    pools = []
    seen = set()
    for origin, key in (("trending", "solana_trending_pools"), ("new", "solana_new_pools")):
        for item in (data.get(key) or {}).get("data", []) or []:
            pool = parse_pool(item, origin, captured)
            addr = pool["address"]
            if addr and addr in seen:
                continue  # trending wins over new for the same pool
            if addr:
                seen.add(addr)
            pools.append(enrich(pool, trade_usd, fee_bps))
    pools.sort(key=lambda p: p["execution_score"], reverse=True)
    sol = (data.get("sol_price") or {}).get("solana") or {}
    reserves = [p["reserve_usd"] for p in pools if p["reserve_usd"]]
    max1 = [p["max_trade_usd"]["1pct"] for p in pools if p["max_trade_usd"]]
    summary = {
        "pool_count": len(pools),
        "trending_count": sum(1 for p in pools if p["origin"] == "trending"),
        "new_count": sum(1 for p in pools if p["origin"] == "new"),
        "median_reserve_usd": round(statistics.median(reserves), 2) if reserves else None,
        "median_max_trade_1pct_usd": round(statistics.median(max1), 2) if max1 else None,
        "fragile_or_micro_count": sum(
            1 for p in pools if p["depth_tier"] in ("Fragile", "Micro")
        ),
        "new_pool_under_24h_count": sum(
            1 for p in pools if p["age_hours"] is not None and p["age_hours"] < 24
        ),
        "clean_at_your_size_count": sum(
            1 for p in pools if p["verdict"].startswith("Clean")
        ),
        "sol_price_usd": sol.get("usd"),
        "sol_change_24h_pct": sol.get("usd_24h_change"),
        "trade_usd": trade_usd,
        "trade_in_sol": round(trade_usd / sol["usd"], 4) if sol.get("usd") else None,
        "fee_bps_assumption": fee_bps,
    }
    return {
        "captured_at": data.get("captured_at"),
        "source": data.get("source", "live"),
        "endpoints": data.get("endpoints", {}),
        "summary": summary,
        "pools": pools,
    }
