"""Execution-cost maths for SlipScope.

Model: a constant-product AMM pool (x * y = k) whose total reserve is R USD,
split roughly evenly between the two sides, so the input side holds about
x = R / 2 USD of value. Selling/buying T USD into that side moves the
execution price away from spot by

    impact = T / (x + T)          (fraction; x = R / 2)

This is an approximation: concentrated-liquidity pools (e.g. Orca Whirlpools,
Raydium CLMM) can be deeper or shallower than R/2 near spot, and aggregators
route across pools. SlipScope therefore labels every number an *estimate*
and shows its inputs, so a trader can sanity-check before signing anything.
Not financial advice.
"""
import math

IMPACT_TARGETS_PCT = (0.5, 1.0, 2.0)
DEFAULT_FEE_BPS = 25  # 0.25% — a common Solana AMM fee tier; configurable, an assumption


def _check(trade_usd, reserve_usd):
    if reserve_usd is None or reserve_usd <= 0:
        raise ValueError("reserve_usd must be positive")
    if trade_usd is None or trade_usd < 0:
        raise ValueError("trade_usd must be non-negative")


def impact_pct(trade_usd, reserve_usd):
    """Estimated price impact (%) of a trade of `trade_usd` into the pool."""
    _check(trade_usd, reserve_usd)
    if trade_usd == 0:
        return 0.0
    x = reserve_usd / 2.0
    return 100.0 * trade_usd / (x + trade_usd)


def max_trade_for_impact(target_pct, reserve_usd):
    """Largest trade (USD) whose estimated impact stays at/under target_pct."""
    if reserve_usd is None or reserve_usd <= 0:
        raise ValueError("reserve_usd must be positive")
    if not (0 < target_pct < 100):
        raise ValueError("target_pct must be between 0 and 100")
    s = target_pct / 100.0
    x = reserve_usd / 2.0
    return s * x / (1.0 - s)


def cost_breakdown(trade_usd, reserve_usd, fee_bps=DEFAULT_FEE_BPS):
    """One-way and round-trip execution cost estimate for one trade size.

    Round trip assumes you exit the same USD size into unchanged liquidity,
    so it is roughly twice the one-way cost — labelled as such everywhere.
    """
    _check(trade_usd, reserve_usd)
    if fee_bps < 0:
        raise ValueError("fee_bps must be non-negative")
    imp = impact_pct(trade_usd, reserve_usd)
    fee_pct = fee_bps / 100.0
    one_way_pct = imp + fee_pct
    return {
        "trade_usd": trade_usd,
        "impact_pct": round(imp, 4),
        "fee_pct": round(fee_pct, 4),
        "one_way_cost_pct": round(one_way_pct, 4),
        "one_way_cost_usd": round(trade_usd * one_way_pct / 100.0, 2),
        "round_trip_cost_pct_est": round(2 * one_way_pct, 4),
        "round_trip_cost_usd_est": round(2 * trade_usd * one_way_pct / 100.0, 2),
    }


def chunks_needed(trade_usd, reserve_usd, target_pct=1.0):
    """Chunks needed so each chunk's impact <= target, *if* liquidity
    replenishes (arbitrage/other flow) between chunks. Splitting inside the
    same untouched pool does not reduce total impact — see README."""
    if trade_usd <= 0:
        return 0
    per_chunk = max_trade_for_impact(target_pct, reserve_usd)
    return max(1, math.ceil(trade_usd / per_chunk))


def depth_tier(reserve_usd):
    """Liquidity depth tier from total pool reserve (USD)."""
    if reserve_usd is None or reserve_usd <= 0:
        return "Unknown"
    if reserve_usd >= 5_000_000:
        return "Deep"
    if reserve_usd >= 1_000_000:
        return "Solid"
    if reserve_usd >= 250_000:
        return "Thin"
    if reserve_usd >= 50_000:
        return "Fragile"
    return "Micro"


def heat_label(vol24_usd, reserve_usd):
    """Volume/reserve turnover heat. Very high turnover in a small pool is
    where wash-like churn and violent repricing live."""
    if not reserve_usd or reserve_usd <= 0 or vol24_usd is None:
        return "Unknown", None
    ratio = vol24_usd / reserve_usd
    if ratio >= 10:
        return "Extreme turnover", ratio
    if ratio >= 3:
        return "Overheated", ratio
    if ratio >= 1:
        return "Hot", ratio
    if ratio >= 0.25:
        return "Active", ratio
    return "Quiet", ratio


def plan_position(capital_usd, risk_pct, stop_pct, reserve_usd, target_impact_pct=1.0):
    """Risk-based position sizing capped by pool execution capacity.

    Classic fixed-fractional sizing: risk_budget = capital * risk_pct;
    position_by_risk = risk_budget / (stop distance). The pool cap is the
    max trade at the target impact. Suggested size is the smaller of the
    two, and the binding constraint is named — that is the whole point:
    on Solana long-tail pools, liquidity, not risk appetite, usually binds.
    """
    if capital_usd <= 0:
        raise ValueError("capital_usd must be positive")
    if not (0 < risk_pct <= 100):
        raise ValueError("risk_pct must be in (0, 100]")
    if not (0 < stop_pct < 100):
        raise ValueError("stop_pct must be in (0, 100)")
    risk_budget = capital_usd * risk_pct / 100.0
    by_risk = risk_budget / (stop_pct / 100.0)
    by_liquidity = max_trade_for_impact(target_impact_pct, reserve_usd)
    suggested = min(by_risk, by_liquidity)
    binding = "liquidity" if by_liquidity < by_risk else "risk"
    return {
        "capital_usd": capital_usd,
        "risk_pct": risk_pct,
        "stop_pct": stop_pct,
        "risk_budget_usd": round(risk_budget, 2),
        "position_by_risk_usd": round(by_risk, 2),
        "position_by_liquidity_usd": round(by_liquidity, 2),
        "target_impact_pct": target_impact_pct,
        "suggested_position_usd": round(suggested, 2),
        "binding_constraint": binding,
        "impact_at_suggested_pct": round(impact_pct(suggested, reserve_usd), 4),
        "loss_if_stopped_usd": round(suggested * stop_pct / 100.0, 2),
    }
