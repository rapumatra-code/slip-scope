"""SlipScope tests — stdlib unittest, no network (fixture + synthetic pools)."""
import json
import math
import unittest
from datetime import datetime, timezone
from pathlib import Path

from slipscope.coingecko import load_fixture
from slipscope.model import (
    chunks_needed,
    cost_breakdown,
    depth_tier,
    heat_label,
    impact_pct,
    max_trade_for_impact,
    plan_position,
)
from slipscope.pools import analyse, execution_score, parse_pool, risk_flags, verdict
from slipscope.report import render_dashboard, render_plan_md, slippage_curve_svg

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 8, tzinfo=timezone.utc)


def fake_pool(reserve=1_000_000, vol24=500_000, age_hours=24 * 60, buys=500,
              sells=500, traders=800, change=5.0):
    return {
        "name": "TEST / SOL", "base_symbol": "TEST", "address": "abc", "dex": "raydium",
        "origin": "trending", "reserve_usd": reserve, "volume_h24_usd": vol24,
        "volume_h1_usd": vol24 / 24, "buys_h24": buys, "sells_h24": sells,
        "unique_traders_h24": traders,
        "buy_share_pct": 100 * buys / (buys + sells) if buys + sells else None,
        "base_price_usd": 1.0, "change_h24_pct": change, "change_h1_pct": 0.0,
        "pool_created_at": None, "age_hours": age_hours,
        "depth_tier": depth_tier(reserve),
        "heat": heat_label(vol24, reserve)[0],
        "vol_reserve_ratio": vol24 / reserve if reserve else None,
    }


class TestModel(unittest.TestCase):
    def test_impact_zero_trade(self):
        self.assertEqual(impact_pct(0, 1_000_000), 0.0)

    def test_impact_known_value(self):
        # x = 500k, T = 5k -> 5/505 = 0.990099...%
        self.assertAlmostEqual(impact_pct(5_000, 1_000_000), 100 * 5 / 505, places=9)

    def test_impact_monotonic_and_bounded(self):
        vals = [impact_pct(t, 100_000) for t in (10, 100, 1_000, 10_000, 1_000_000)]
        self.assertEqual(vals, sorted(vals))
        self.assertLess(vals[-1], 100)

    def test_impact_rejects_bad_reserve(self):
        with self.assertRaises(ValueError):
            impact_pct(100, 0)
        with self.assertRaises(ValueError):
            impact_pct(-1, 100_000)

    def test_max_trade_inverts_impact(self):
        for target in (0.5, 1.0, 2.0):
            t = max_trade_for_impact(target, 2_000_000)
            self.assertAlmostEqual(impact_pct(t, 2_000_000), target, places=9)

    def test_max_trade_scales_with_reserve(self):
        self.assertAlmostEqual(
            max_trade_for_impact(1, 2_000_000), 2 * max_trade_for_impact(1, 1_000_000))

    def test_cost_breakdown_adds_fee(self):
        c = cost_breakdown(5_000, 1_000_000, fee_bps=25)
        self.assertAlmostEqual(c["fee_pct"], 0.25)
        self.assertAlmostEqual(c["one_way_cost_pct"], c["impact_pct"] + 0.25, places=3)
        self.assertAlmostEqual(c["round_trip_cost_pct_est"], 2 * c["one_way_cost_pct"], places=3)
        self.assertGreater(c["round_trip_cost_usd_est"], 0)

    def test_chunks_needed(self):
        # max @1% for $200k reserve = 0.01*100k/0.99 ~= $1,010 -> $5k needs 5 chunks
        self.assertEqual(chunks_needed(5_000, 200_000, 1.0), 5)
        self.assertEqual(chunks_needed(500, 200_000, 1.0), 1)
        self.assertEqual(chunks_needed(0, 200_000, 1.0), 0)

    def test_depth_tiers(self):
        self.assertEqual(depth_tier(6_000_000), "Deep")
        self.assertEqual(depth_tier(1_500_000), "Solid")
        self.assertEqual(depth_tier(300_000), "Thin")
        self.assertEqual(depth_tier(100_000), "Fragile")
        self.assertEqual(depth_tier(10_000), "Micro")
        self.assertEqual(depth_tier(None), "Unknown")

    def test_heat_labels(self):
        self.assertEqual(heat_label(20_000_000, 1_000_000)[0], "Extreme turnover")
        self.assertEqual(heat_label(4_000_000, 1_000_000)[0], "Overheated")
        self.assertEqual(heat_label(500_000, 1_000_000)[0], "Active")
        self.assertEqual(heat_label(10_000, 1_000_000)[0], "Quiet")
        self.assertEqual(heat_label(None, 1_000_000), ("Unknown", None))

    def test_plan_position_liquidity_binds(self):
        # risk sizing: $10k * 1% / 20% = $500; liquidity @1% of $40k pool ~= $202
        plan = plan_position(10_000, 1.0, 20.0, 40_000)
        self.assertEqual(plan["binding_constraint"], "liquidity")
        self.assertAlmostEqual(plan["position_by_risk_usd"], 500.0)
        self.assertLess(plan["suggested_position_usd"], 500)
        self.assertAlmostEqual(plan["impact_at_suggested_pct"], 1.0, places=3)

    def test_plan_position_risk_binds(self):
        plan = plan_position(10_000, 1.0, 20.0, 50_000_000)
        self.assertEqual(plan["binding_constraint"], "risk")
        self.assertAlmostEqual(plan["suggested_position_usd"], 500.0)
        self.assertAlmostEqual(plan["loss_if_stopped_usd"], 100.0)

    def test_plan_position_validates(self):
        with self.assertRaises(ValueError):
            plan_position(0, 1, 20, 100_000)
        with self.assertRaises(ValueError):
            plan_position(10_000, 1, 0, 100_000)


class TestPools(unittest.TestCase):
    def test_parse_pool(self):
        item = {"attributes": {
            "name": "ABC / SOL", "address": "Addr123", "reserve_in_usd": "250000",
            "volume_usd": {"h24": "500000", "h1": "20000"},
            "transactions": {"h24": {"buys": 60, "sells": 40, "unique_traders": 90}},
            "base_token_price_usd": "0.5",
            "price_change_percentage": {"h24": "12.5", "h1": "1.0"},
            "pool_created_at": "2026-12-07T00:00:00Z",
        }, "relationships": {"dex": {"data": {"id": "orca"}}}}
        p = parse_pool(item, "trending", NOW)
        self.assertEqual(p["dex"], "orca")
        self.assertEqual(p["base_symbol"], "ABC")
        self.assertEqual(p["buy_share_pct"], 60.0)
        self.assertEqual(p["age_hours"], 24.0)
        self.assertEqual(p["vol_reserve_ratio"], 2.0)

    def test_flags_fire(self):
        flags = risk_flags(fake_pool(reserve=30_000, vol24=900_000, age_hours=3,
                                     buys=10, sells=200, traders=20, change=-45))
        text = " ".join(flags)
        for tag in ("NEW_POOL", "MICRO_LIQUIDITY", "EXTREME_TURNOVER",
                    "SELL_PRESSURE", "PRICE_CRASH_24H", "FEW_TRADERS"):
            self.assertIn(tag, text)

    def test_flags_quiet_for_healthy_pool(self):
        self.assertEqual(risk_flags(fake_pool()), [])

    def test_execution_score_ordering(self):
        deep, _ = execution_score(fake_pool(reserve=5_000_000))
        micro, _ = execution_score(fake_pool(reserve=20_000, vol24=400_000,
                                             age_hours=2, traders=15))
        self.assertGreater(deep, micro)
        self.assertTrue(0 <= micro <= deep <= 100)

    def test_verdict_bands(self):
        self.assertTrue(verdict(0.2, []).startswith("Clean"))
        self.assertTrue(verdict(0.8, []).startswith("Acceptable"))
        self.assertTrue(verdict(1.5, []).startswith("Costly"))
        self.assertTrue(verdict(5.0, []).startswith("Punishing"))
        self.assertFalse(verdict(0.2, ["NEW_POOL: x"]).startswith("Clean"))


class TestFixtureEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_fixture(ROOT / "fixtures" / "demo.json")
        cls.result = analyse(cls.data, trade_usd=5_000, fee_bps=25)

    def test_fixture_is_labelled(self):
        self.assertIn("captured_at", self.data)
        self.assertIn(self.data["source"], ("recorded-live", "recorded-fixture"))

    def test_pools_deduped_and_ranked(self):
        pools = self.result["pools"]
        self.assertGreaterEqual(len(pools), 20)
        addrs = [p["address"] for p in pools if p["address"]]
        self.assertEqual(len(addrs), len(set(addrs)))
        scores = [p["execution_score"] for p in pools]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_summary_consistent(self):
        s = self.result["summary"]
        self.assertEqual(s["pool_count"], len(self.result["pools"]))
        self.assertEqual(s["trending_count"] + s["new_count"], s["pool_count"])
        self.assertGreater(s["sol_price_usd"], 0)
        self.assertAlmostEqual(s["trade_in_sol"], 5_000 / s["sol_price_usd"], places=3)

    def test_every_pool_has_estimates(self):
        for p in self.result["pools"]:
            if p["reserve_usd"]:
                self.assertIn("1pct", p["max_trade_usd"])
                self.assertIsNotNone(p["your_trade"])
                self.assertGreaterEqual(p["chunks_for_1pct"], 1)

    def test_dashboard_and_plan_render(self):
        html = render_dashboard(self.result)
        self.assertIn("SlipScope", html)
        self.assertIn("Data by CoinGecko", html)
        self.assertIn("Not financial advice", html)
        self.assertIn("<svg", html)
        plan = render_plan_md(self.result)
        self.assertIn("execution plan", plan)
        self.assertIn("Binding", plan)

    def test_curve_svg(self):
        svg = slippage_curve_svg(self.result["pools"])
        self.assertIn("polyline", svg)


if __name__ == "__main__":
    unittest.main()
