"""Render SlipScope screenshots (PNG) from the recorded fixture via PIL.

No headless browser is available in the build environment; the same data
renders as out/dashboard.html in any browser. Run from the repo root:
  python3 scripts_make_screenshots.py
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from slipscope.coingecko import load_fixture
from slipscope.model import impact_pct, plan_position
from slipscope.pools import TRADE_SIZES_USD, analyse
from slipscope.report import money

BG, CARD, FG, MUT = (11, 18, 32), (17, 28, 48), (226, 232, 240), (148, 163, 184)
GRN, AMB, RED, BLU = (34, 197, 94), (245, 158, 11), (248, 113, 113), (56, 189, 248)
CURVE_COLOURS = [GRN, BLU, AMB, (244, 114, 182), (167, 139, 250)]


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)
    except OSError:
        return ImageFont.load_default()


def canvas(title, sub):
    img = Image.new("RGB", (1280, 800), BG)
    d = ImageDraw.Draw(img)
    d.text((48, 34), title, font=font(36, True), fill=FG)
    d.text((48, 84), sub, font=font(19), fill=MUT)
    return img, d


def card(d, x, y, w, h):
    d.rounded_rectangle([x, y, x + w, y + h], 16, fill=CARD, outline=(30, 41, 59))


def impact_colour(pct):
    return GRN if pct <= 0.5 else (163, 230, 53) if pct <= 1 else AMB if pct <= 2 else RED


result = analyse(load_fixture("fixtures/demo.json"), trade_usd=5_000, fee_bps=25)
s, pools = result["summary"], result["pools"]
sub = (f"Recorded live fixture {result['captured_at'][:10]} · SOL {money(s['sol_price_usd'])} · "
       f"your trade $5,000 · Data by CoinGecko")
Path("screenshots").mkdir(exist_ok=True)

# 1 — overview cards + slippage curves
img, d = canvas("SlipScope — what will this Solana trade actually cost?", sub)
cards = [
    (f"{s['pool_count']}", "pools scanned"),
    (money(s["median_reserve_usd"]), "median reserve"),
    (money(s["median_max_trade_1pct_usd"]), "median max @1%"),
    (f"{s['fragile_or_micro_count']}", "fragile / micro pools"),
    (f"{s['clean_at_your_size_count']}", "clean at $5k"),
]
for i, (big, label) in enumerate(cards):
    x = 48 + i * 240
    card(d, x, 128, 224, 104)
    d.text((x + 18, 144), big, font=font(34, True), fill=FG)
    d.text((x + 18, 192), label, font=font(16), fill=MUT)
card(d, 48, 256, 1184, 492)
d.text((80, 276), "Slippage curves — top 5 pools by execution score", font=font(22, True), fill=FG)
x0, x1, y0, y1 = 140, 920, 330, 680
lo, hi = math.log10(50), math.log10(100_000)
for pct in (0.5, 1, 2, 5, 10):
    y = y1 - pct / 10 * (y1 - y0)
    d.line([x0, y, x1, y], fill=(30, 41, 59))
    d.text((x0 - 52, y - 10), f"{pct:g}%", font=font(16), fill=MUT)
for trade in (100, 1_000, 10_000, 100_000):
    x = x0 + (math.log10(trade) - lo) / (hi - lo) * (x1 - x0)
    d.text((x - 24, y1 + 12), f"${trade:,}", font=font(16), fill=MUT)
sizes = [50 * (2000 ** (i / 60)) for i in range(61)]
for i, pool in enumerate([p for p in pools if p["reserve_usd"]][:5]):
    pts = []
    for size in sizes:
        x = x0 + (math.log10(size) - lo) / (hi - lo) * (x1 - x0)
        y = y1 - min(impact_pct(size, pool["reserve_usd"]), 10) / 10 * (y1 - y0)
        pts.append((x, y))
    d.line(pts, fill=CURVE_COLOURS[i], width=3)
    d.text((x1 + 18, y0 + i * 30), pool["name"][:20], font=font(17), fill=CURVE_COLOURS[i])
img.save("screenshots/01-overview-curves.png")

# 2 — impact matrix
img, d = canvas("Impact matrix — estimated price impact by trade size", sub)
cols = [70, 430, 565, 700, 835, 970, 1105]
d.text((cols[0], 140), "Pool", font=font(18, True), fill=MUT)
for j, size in enumerate(TRADE_SIZES_USD):
    d.text((cols[j + 1], 140), f"${size:,}", font=font(18, True), fill=MUT)
y = 178
for pool in pools[:12]:
    d.text((cols[0], y), pool["name"][:30], font=font(19), fill=FG)
    for j, size in enumerate(TRADE_SIZES_USD):
        pct = pool["impact_by_size_pct"].get(str(size))
        d.text((cols[j + 1], y), f"{pct:.2f}%" if pct is not None else "—",
               font=font(19, True), fill=impact_colour(pct or 99))
    y += 46
d.text((70, y + 16), "Green ≤0.5% · lime ≤1% · amber ≤2% · red >2% (constant-product estimate)",
       font=font(17), fill=MUT)
img.save("screenshots/02-impact-matrix.png")

# 3 — position sizing + flags
img, d = canvas("Position sizing — liquidity usually binds before risk", sub)
d.text((70, 132), "Capital $10,000 · risk 1% · stop 20% → risk budget $100 · suggested = min(risk, max @1%)",
       font=font(19), fill=MUT)
y = 178
ranked=[p for p in pools if p["reserve_usd"]]
liq=[p for p in ranked[4:] if plan_position(10_000,1.0,20.0,p["reserve_usd"])["binding_constraint"]=="liquidity"][:3]
for pool in ranked[:4]+liq:
    plan = plan_position(10_000, 1.0, 20.0, pool["reserve_usd"])
    card(d, 48, y, 1184, 58)
    d.text((70, y + 16), pool["name"][:26], font=font(19, True), fill=FG)
    d.text((470, y + 16), f"by risk {money(plan['position_by_risk_usd'])}", font=font(18), fill=MUT)
    d.text((680, y + 16), f"by liquidity {money(plan['position_by_liquidity_usd'])}",
           font=font(18), fill=MUT)
    d.text((940, y + 14), f"→ {money(plan['suggested_position_usd'])} ({plan['binding_constraint']})",
           font=font(19, True), fill=GRN if plan["binding_constraint"] == "risk" else AMB)
    y += 70
flagged = [p for p in pools if p["flags"]][:3]
d.text((70, y + 8), "Flags to respect:", font=font(20, True), fill=FG)
y += 44
for pool in flagged:
    d.text((70, y), f"! {pool['name']}: {pool['flags'][0]}"[:118], font=font(17), fill=RED)
    y += 30
img.save("screenshots/03-sizing-flags.png")
print("screenshots done")
