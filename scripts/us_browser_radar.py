"""
GitHub Actions US Browser Radar (Playwright Chromium on US runners, 0% load on Oracle Cloud).
Scans JS-rendered US Sale catalogs (Levi's, Calvin Klein, Joe's New Balance Outlet, Puma, Tommy Hilfiger, and US multi-brand outlets; Gap/Old Navy in Tall DM radar),
auto-detects site-wide & card-level extra promo codes/discounts, computes final prices,
applies the same brand + category sniper + 7-day dedup rules, and posts top deals to Telegram.
"""
import asyncio
import html
import json
import logging
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

import aiohttp
from playwright.async_api import async_playwright
from supabase import create_client

# Reuse brand matching, sniper filter, and helpers from main.py without starting polling
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("us_browser_radar")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("CHANNEL_ID", "").strip()
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()
US_PROXY_URL = os.getenv("US_PROXY_URL", "").strip()
BROWSER_MAX_PER_STORE = int(os.getenv("BROWSER_MAX_PER_STORE", "6"))
BROWSER_MAX_PER_BRAND = int(os.getenv("BROWSER_MAX_PER_BRAND", "6"))
BROWSER_MAX_TOTAL = int(os.getenv("BROWSER_MAX_TOTAL", "18"))
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0") or "0")
TALL_MAX_PRICE_USD = float(os.getenv("TALL_MAX_PRICE_USD", "50"))
TALL_ONLY_BLACK = os.getenv("TALL_ONLY_BLACK", "1") == "1"

if not all([BOT_TOKEN, CHANNEL_ID, SUPABASE_URL, SUPABASE_KEY]):
    logger.warning("⚠️ Не заданы секреты BOT_TOKEN / CHANNEL_ID / SUPABASE_URL / SUPABASE_KEY. Пропускаю запуск.")
    sys.exit(0)

import main as bot_main  # noqa: E402

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def parse_proxy_config(proxy_url: str) -> dict | None:
    if not proxy_url:
        return None
    u = urlparse(proxy_url)
    if not u.hostname or not u.port:
        return None
    cfg: dict = {"server": f"{u.scheme or 'http'}://{u.hostname}:{u.port}"}
    if u.username:
        cfg["username"] = u.username
    if u.password:
        cfg["password"] = u.password
    return cfg


# High-margin US browser targets for personal UA resale (Gap / Old Navy removed from main channel, kept in TALL_BROWSER_TARGETS only)
TARGETS = [
    {
        "store": "Levi.com",
        "prefix": "levis",
        "brand_prefix": "Levi's",
        "promo_key": "levi's",
        "url": "https://www.levi.com/US/en_US/sale/c/levi_clothing_sale_us?sort=price-asc",
        "wait_selector": ".product-cell, [class*='product-cell'], [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "Levi.com",
        "prefix": "levis",
        "brand_prefix": "Levi's",
        "promo_key": "levi's",
        "url": "https://www.levi.com/US/en_US/sale/mens-sale/jeans/c/levi_clothing_men_sale_jeans_us?sort=price-asc",
        "wait_selector": ".product-cell, [class*='product-cell'], [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "Levi.com",
        "prefix": "levis",
        "brand_prefix": "Levi's",
        "promo_key": "levi's",
        "url": "https://www.levi.com/US/en_US/sale/mens-sale/sweaters-sweatshirts/c/levi_clothing_men_sale_sweaters_sweatshirts_us?sort=price-asc",
        "wait_selector": ".product-cell, [class*='product-cell'], [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "Levi.com",
        "prefix": "levis",
        "brand_prefix": "Levi's",
        "promo_key": "levi's",
        "url": "https://www.levi.com/US/en_US/sale/accessories/c/levi_clothing_sale_accessories_us?sort=price-asc",
        "wait_selector": ".product-cell, [class*='product-cell'], [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "Levi.com",
        "prefix": "levis",
        "brand_prefix": "Levi's",
        "promo_key": "levi's",
        "url": "https://www.levi.com/US/en_US/sale/womens-sale/c/levi_clothing_women_sale_us?sort=price-asc",
        "wait_selector": ".product-cell, [class*='product-cell'], [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "CalvinKlein.us",
        "prefix": "calvinklein",
        "brand_prefix": "Calvin Klein",
        "promo_key": "calvin klein",
        "url": "https://www.calvinklein.us/en/sale/men/clothing",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "CalvinKlein.us",
        "prefix": "calvinklein",
        "brand_prefix": "Calvin Klein",
        "promo_key": "calvin klein",
        "url": "https://www.calvinklein.us/en/logo-shop-sale/women",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "CalvinKlein.us",
        "prefix": "calvinklein",
        "brand_prefix": "Calvin Klein",
        "promo_key": "calvin klein",
        "url": "https://www.calvinklein.us/en/sale/women/accessories",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "JoesNewBalanceOutlet.com",
        "prefix": "joesnb",
        "brand_prefix": "New Balance",
        "promo_key": "joesnb",
        "url": "https://www.joesnewbalanceoutlet.com/final-sale/",
        "wait_selector": ".product-tile, [class*='product-tile'], [data-pid], article",
    },
    {
        "store": "JoesNewBalanceOutlet.com",
        "prefix": "joesnb",
        "brand_prefix": "New Balance",
        "promo_key": "joesnb",
        "footwear_only": True,
        "url": "https://www.joesnewbalanceoutlet.com/shoes/lifestyle/",
        "wait_selector": ".product-tile, [class*='product-tile'], [data-pid], article",
    },
    {
        "store": "JoesNewBalanceOutlet.com",
        "prefix": "joesnb",
        "brand_prefix": "New Balance",
        "promo_key": "joesnb",
        "footwear_only": True,
        "url": "https://www.joesnewbalanceoutlet.com/men-under-75/",
        "wait_selector": ".product-tile, [class*='product-tile'], [data-pid], article",
    },
    {
        "store": "JoesNewBalanceOutlet.com",
        "prefix": "joesnb",
        "brand_prefix": "New Balance",
        "promo_key": "joesnb",
        "footwear_only": True,
        "url": "https://www.joesnewbalanceoutlet.com/women-under-75/",
        "wait_selector": ".product-tile, [class*='product-tile'], [data-pid], article",
    },
    {
        "store": "UnderArmour.com",
        "prefix": "underarmour",
        "brand_prefix": "Under Armour",
        "promo_key": "under armour",
        "url": "https://www.underarmour.com/en-us/c/outlet/?srule=price-low-to-high",
        "wait_selector": "[data-testid*='product'], .product-tile, [class*='ProductTile'], article",
    },
    {
        "store": "Lacoste.com",
        "prefix": "lacoste",
        "brand_prefix": "Lacoste",
        "promo_key": "lacoste",
        "url": "https://www.lacoste.com/us/lacoste/sale/",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "ArmaniExchange.com",
        "prefix": "armaniexchange",
        "brand_prefix": "Armani Exchange",
        "promo_key": "armani exchange",
        "url": "https://www.armani.com/en-us/armani-exchange/public-sale/",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "HugoBoss.com",
        "prefix": "hugoboss",
        "brand_prefix": "Hugo Boss",
        "promo_key": "hugo boss",
        "url": "https://www.hugoboss.com/us/sale/",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "UGG.com",
        "prefix": "ugg",
        "brand_prefix": "UGG",
        "promo_key": "ugg",
        "url": "https://www.ugg.com/sale",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "Timberland.com",
        "prefix": "timberland",
        "brand_prefix": "Timberland",
        "promo_key": "timberland",
        "url": "https://www.timberland.com/en-us/c/sale?sort=price-low-to-high",
        "wait_selector": ".product-card, [class*='product-card'], [data-testid*='product'], article",
    },
    {
        "store": "Columbia.com",
        "prefix": "columbia",
        "brand_prefix": "Columbia",
        "promo_key": "columbia",
        "url": "https://www.columbia.com/c/sale/?srule=price-low-to-high",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "KateSpadeOutlet.com",
        "prefix": "katespade",
        "brand_prefix": "Kate Spade",
        "promo_key": "katespade",
        "url": "https://www.katespadeoutlet.com/shop/clearance/view-all?srule=price-low-to-high",
        "wait_selector": "[data-qa='product-tile'], .product-tile, [class*='product-card'], article",
    },
    {
        "store": "Converse.com",
        "prefix": "converse",
        "brand_prefix": "Converse",
        "promo_key": "converse",
        "url": "https://www.converse.com/shop/sale?srule=price-low-to-high",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "Puma.com",
        "prefix": "puma",
        "brand_prefix": "PUMA",
        "promo_key": "puma",
        "url": "https://us.puma.com/us/en/men/sale?sort=price-low-to-high",
        "wait_selector": "[data-test-id='product-list-item'], li[data-test-id]",
    },
    {
        "store": "Puma.com",
        "prefix": "puma",
        "brand_prefix": "PUMA",
        "promo_key": "puma",
        "url": "https://us.puma.com/us/en/women/sale?sort=price-low-to-high",
        "wait_selector": "[data-test-id='product-list-item'], li[data-test-id]",
    },
    # On Running Last Season (Stage 1A free Chromium, verified 69 cards)
    {
        "store": "On.com",
        "prefix": "onrunning",
        "brand_prefix": "On Running",
        "promo_key": "on running",
        "footwear_only": True,
        "url": "https://www.on.com/en-us/shop/classics/mens/shoes",
        "wait_selector": "a[href*='/products/'], article",
    },
    {
        "store": "On.com",
        "prefix": "onrunning",
        "brand_prefix": "On Running",
        "promo_key": "on running",
        "footwear_only": True,
        "url": "https://www.on.com/en-us/shop/classics/womens/shoes",
        "wait_selector": "a[href*='/products/'], article",
    },
    # Tommy Hilfiger (PVH sibling of CalvinKlein.us -> unlocked via Stage 1B Camoufox + US proxy)
    {
        "store": "TommyHilfiger.com",
        "prefix": "tommyhilfiger",
        "brand_prefix": "Tommy Hilfiger",
        "promo_key": "tommy hilfiger",
        "url": "https://usa.tommy.com/en/sale/mens-sale/clothing",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "TommyHilfiger.com",
        "prefix": "tommyhilfiger",
        "brand_prefix": "Tommy Hilfiger",
        "promo_key": "tommy hilfiger",
        "url": "https://usa.tommy.com/en/sale/womens-sale",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    # Backcountry (multi-brand outdoor outlet: TNF, Salomon, Hoka, On Running, Columbia; Stage 1A free Chromium on US runners)
    {
        "store": "Backcountry.com",
        "prefix": "backcountry",
        "brand_prefix": "",
        "promo_key": "backcountry",
        "footwear_only": True,
        "url": "https://www.backcountry.com/rc/mens-footwear-on-sale",
        "wait_selector": "[data-id='PLI'], [data-id='productCard'], [class*='product-card'], [class*='ProductCard'], article",
    },
    {
        "store": "Backcountry.com",
        "prefix": "backcountry",
        "brand_prefix": "",
        "promo_key": "backcountry",
        "footwear_only": True,
        "url": "https://www.backcountry.com/rc/womens-footwear-on-sale",
        "wait_selector": "[data-id='PLI'], [data-id='productCard'], [class*='product-card'], [class*='ProductCard'], article",
    },
    {
        "store": "Backcountry.com",
        "prefix": "backcountry",
        "brand_prefix": "",
        "promo_key": "backcountry",
        "url": "https://www.backcountry.com/rc/shop-all-outlet",
        "wait_selector": "[data-id='PLI'], [data-id='productCard'], [class*='product-card'], [class*='ProductCard'], article",
    },
    # Steep & Cheap (Backcountry's deep-clearance outlet, 50-75% off; Stage 1A free Chromium on US runners, 0 MB proxy)
    {
        "store": "SteepAndCheap.com",
        "prefix": "steepandcheap",
        "brand_prefix": "",
        "promo_key": "steepandcheap",
        "footwear_only": True,
        "url": "https://www.steepandcheap.com/rc/mens-footwear-on-sale",
        "wait_selector": "[data-id='PLI'], [data-id='productCard'], [class*='product-card'], [class*='ProductCard'], article",
    },
    {
        "store": "SteepAndCheap.com",
        "prefix": "steepandcheap",
        "brand_prefix": "",
        "promo_key": "steepandcheap",
        "footwear_only": True,
        "url": "https://www.steepandcheap.com/rc/womens-footwear-on-sale",
        "wait_selector": "[data-id='PLI'], [data-id='productCard'], [class*='product-card'], [class*='ProductCard'], article",
    },
    {
        "store": "SteepAndCheap.com",
        "prefix": "steepandcheap",
        "brand_prefix": "",
        "promo_key": "steepandcheap",
        "url": "https://www.steepandcheap.com/rc/mens-apparel-on-sale",
        "wait_selector": "[data-id='PLI'], [data-id='productCard'], [class*='product-card'], [class*='ProductCard'], article",
    },
    # Al's Sporting Goods (verified 36-42 cards/page, 0% 403, 0 MB proxy)
    {
        "store": "Als.com",
        "prefix": "als",
        "brand_prefix": "",
        "promo_key": "als",
        "url": "https://www.als.com/sale",
        "wait_selector": "article, [class*='product-card'], a[href$='/p']",
    },
    {
        "store": "Als.com",
        "prefix": "als",
        "brand_prefix": "The North Face",
        "promo_key": "the north face",
        "url": "https://www.als.com/the-north-face?map=b",
        "wait_selector": "article, [class*='product-card'], a[href$='/p']",
    },
    {
        "store": "Als.com",
        "prefix": "als",
        "brand_prefix": "Salomon",
        "promo_key": "salomon",
        "url": "https://www.als.com/salomon?map=b",
        "wait_selector": "article, [class*='product-card'], a[href$='/p']",
    },
    {
        "store": "Als.com",
        "prefix": "als",
        "brand_prefix": "Hoka",
        "promo_key": "hoka",
        "footwear_only": True,
        "url": "https://www.als.com/hoka?map=b",
        "wait_selector": "article, [class*='product-card'], a[href$='/p']",
    },
    {
        "store": "Als.com",
        "prefix": "als",
        "brand_prefix": "On Running",
        "promo_key": "on running",
        "footwear_only": True,
        "url": "https://www.als.com/on?map=b",
        "wait_selector": "article, [class*='product-card'], a[href$='/p']",
    },
    {
        "store": "Als.com",
        "prefix": "als",
        "brand_prefix": "Columbia",
        "promo_key": "columbia",
        "url": "https://www.als.com/columbia?map=b",
        "wait_selector": "article, [class*='product-card'], a[href$='/p']",
    },
    # Shoe Carnival (verified 24 cards, 0% 403, 0 MB proxy)
    {
        "store": "ShoeCarnival.com",
        "prefix": "shoecarnival",
        "brand_prefix": "",
        "promo_key": "shoecarnival",
        "footwear_only": True,
        "url": "https://www.shoecarnival.com/clearance",
        "wait_selector": "[data-testid*='product'], [class*='product-card'], article",
    },
    # Foot Locker (multi-brand sneakers; Stage 1A free Chromium on US runners, 0 MB proxy)
    {
        "store": "FootLocker.com",
        "prefix": "footlocker",
        "brand_prefix": "",
        "promo_key": "footlocker",
        "footwear_only": True,
        "url": "https://www.footlocker.com/category/sale/shoes.html",
        "wait_selector": ".ProductCard, [class*='ProductCard'], li.product-container, article",
    },
    # Stage 1A free US-runner probes (0 MB proxy — intentionally excluded from PROXY_ALLOW_RETRY_PREFIXES)
    {
        "store": "TheNorthFace.com",
        "prefix": "thenorthface",
        "brand_prefix": "The North Face",
        "promo_key": "the north face",
        "url": "https://www.thenorthface.com/en-us/c/sale-829803",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "Salomon.com",
        "prefix": "salomon",
        "brand_prefix": "Salomon",
        "promo_key": "salomon",
        "footwear_only": True,
        "url": "https://www.salomon.com/en-us/c/promotions/outlet/shoes",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "ASICS.com",
        "prefix": "asics",
        "brand_prefix": "Asics",
        "promo_key": "asics",
        "footwear_only": True,
        "url": "https://www.asics.com/us/en-us/clearance/c/aa60000000/",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "Hoka.com",
        "prefix": "hoka",
        "brand_prefix": "Hoka",
        "promo_key": "hoka",
        "footwear_only": True,
        "url": "https://www.hoka.com/en/us/sale/",
        "wait_selector": ".product-tile, [class*='product-tile'], [class*='product-card'], article",
    },
    {
        "store": "Sierra.com",
        "prefix": "sierra",
        "brand_prefix": "",
        "promo_key": "sierra",
        "url": "https://www.sierra.com/the-north-face~b~1440/clearance~1/",
        "wait_selector": ".productThumbnailContainer, [class*='product-card'], article",
    },
    {
        "store": "Nordstrom.com",
        "prefix": "nordstrom",
        "brand_prefix": "",
        "promo_key": "nordstrom",
        "url": "https://www.nordstrom.com/browse/sale/all?filterByBrand=nike&filterByBrand=new-balance&filterByBrand=on&filterByBrand=hoka&filterByBrand=the-north-face",
        "wait_selector": "article, [data-element='product-module'], [class*='product-card']",
    },
]

# Personal Men's Tall athletic pants targets (DM only to ADMIN_USER_ID, never posted to public channel)
# Gap Factory has no Men's Tall size grid for pants/joggers; Old Navy & Gap both support Fit=Tall (vid=2)
# and every candidate is PDP-verified for real in-stock M Tall / L Tall before sending.
TALL_BROWSER_TARGETS = [
    {
        "store": "Gap.com",
        "prefix": "tall_gap",
        "brand_prefix": "Gap",
        "promo_key": "gap",
        "url": "https://www.gap.com/browse/men/tall-shop/pants?cid=1026756&style=1026780",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "OldNavy.com",
        "prefix": "tall_oldnavy",
        "brand_prefix": "Old Navy",
        "promo_key": "oldnavy",
        "url": "https://oldnavy.gap.com/browse/men/tall/activewear?cid=3056000&style=3056021",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "OldNavy.com",
        "prefix": "tall_oldnavy",
        "brand_prefix": "Old Navy",
        "promo_key": "oldnavy",
        "url": "https://oldnavy.gap.com/browse/men/tall/sweatshirts-and-sweatpants?cid=3056000&style=3056031",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "OldNavy.com",
        "prefix": "tall_oldnavy",
        "brand_prefix": "Old Navy",
        "promo_key": "oldnavy",
        "url": "https://oldnavy.gap.com/browse/men/tall/pants?cid=3056000&style=3056024",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
]

# Smart Camoufox + US_PROXY_URL mode (bounded MB/run -> keeps residential proxy usage tight at 4 runs/day).
# Priority proxy roster: 1) Levi's, 2) Calvin Klein, 3) Joe's New Balance, 4) Puma, 5) Tommy Hilfiger.
# Michael Kors & Coach disabled everywhere; Hugo Boss removed from proxy (0 deals ever); The North Face stays free Stage 1A only.
PROXY_MAX_MB_PER_RUN = float(os.getenv("PROXY_MAX_MB_PER_RUN", "15"))
PROXY_BLOCKED_DOMAINS: tuple[str, ...] = (
    "google-analytics.com", "googletagmanager.com", "doubleclick.net", "googlesyndication.com",
    "facebook.net", "facebook.com/tr", "connect.facebook.net", "analytics.tiktok.com",
    "pinterest.com/ct", "sc-static.net", "bat.bing.com", "hotjar.com", "clarity.ms",
    "criteo.com", "criteo.net", "adnxs.com", "quantserve.com", "newrelic.com", "nr-data.net",
    "datadoghq.com", "sentry.io", "optimizely.com", "segment.io", "segment.com",
    "braze.com", "klaviyo.com", "bazaarvoice.com", "yotpo.com", "powerreviews.com",
    "youtube.com", "ytimg.com", "vimeo.com", "quantummetric.com", "fullstory.com",
    "contentsquare.net", "medallia.com", "onetrust.com", "cookielaw.org",
)
# Only allow Stage 1B Camoufox proxy retry for top-priority official stores (Levi's, Calvin Klein, Joe's NB, Puma, Tommy Hilfiger).
# Keep TheNorthFace.com excluded from paid proxy retries (free Stage 1A only).
PROXY_ALLOW_RETRY_PREFIXES: set[str] = {
    "levis", "calvinklein", "joesnb", "puma", "tommyhilfiger",
}
PROXY_TARGETS: list[dict] = []

STORE_PROMO_CONFIG = {
    "levi's": {"cf": "levi.com", "cart": "https://www.levi.com/US/en_US/cart"},
    "calvin klein": {"cf": "calvinklein.us", "cart": "https://www.calvinklein.us/en/cart"},
    "joesnb": {"cf": "joesnewbalanceoutlet.com", "cart": "https://www.joesnewbalanceoutlet.com/cart"},
    "tommy hilfiger": {"cf": "usa.tommy.com", "cart": "https://usa.tommy.com/en/cart"},
    "under armour": {"cf": "underarmour.com", "cart": "https://www.underarmour.com/en-us/cart"},
    "lacoste": {"cf": "lacoste.com", "cart": "https://www.lacoste.com/us/cart"},
    "armani exchange": {"cf": "armaniexchange.com", "cart": "https://www.armaniexchange.com/us/cart"},
    "hugo boss": {"cf": "hugoboss.com", "cart": "https://www.hugoboss.com/us/cart"},
    "puma": {"cf": "us.puma.com", "cart": "https://us.puma.com/us/en/cart"},
    "on running": {"cf": "on.com", "cart": "https://www.on.com/en-us/checkout"},
    "backcountry": {"cf": "backcountry.com", "cart": "https://www.backcountry.com/cart"},
    "footlocker": {"cf": "footlocker.com", "cart": "https://www.footlocker.com/cart"},
    "columbia": {"cf": "columbia.com", "cart": "https://www.columbia.com/cart"},
    "timberland": {"cf": "timberland.com", "cart": "https://www.timberland.com/en-us/cart"},
    "converse": {"cf": "converse.com", "cart": "https://www.converse.com/cart"},
    "gap": {"cf": "gap.com", "cart": "https://www.gap.com/shopping-bag"},
    "oldnavy": {"cf": "oldnavy.com", "cart": "https://oldnavy.gap.com/shopping-bag"},
}

EXTRACT_CART_TOTAL_JS = """
() => {
  const txt = (document.body ? (document.body.innerText || "") : "").replace(/\\s+/g, " ");
  const patterns = [
    /(?:estimated\\s+total|order\\s+total|bag\\s+total|subtotal|total)[:\\s]*\\$(\\d+(?:\\.\\d{2})?)/ig,
  ];
  const found = [];
  for (const pat of patterns) {
    let m;
    while ((m = pat.exec(txt)) !== null) {
      const val = parseFloat(m[1]);
      if (val >= 5 && val <= 2000) found.push(val);
    }
  }
  if (found.length) return found[found.length - 1];
  const all = (txt.match(/\\$\\d+\\.\\d{2}/g) || []).map(x => parseFloat(x.slice(1))).filter(v => v >= 5 && v <= 2000);
  return all.length ? Math.max(...all) : null;
}
"""

EXTRACT_COUPONFOLLOW_JS = """
() => {
  const codes = [];
  const seen = new Set();
  const nodes = document.querySelectorAll("[data-clipboard-text], input[readonly][value], .coupon-code, [class*='promo-code' i]");
  for (const el of nodes) {
    const attrVal = el.getAttribute("data-clipboard-text") || el.getAttribute("value") || "";
    const txtVal = (el.innerText || "").trim();
    const raw = (attrVal || txtVal).trim().toUpperCase();
    if (/^[A-Z0-9]{4,16}$/.test(raw) && raw !== "TRUE" && raw !== "FALSE" && !seen.has(raw)) {
      seen.add(raw);
      codes.push(raw);
    }
    if (codes.length >= 6) break;
  }
  const body = (document.body ? (document.body.innerText || "") : "").replace(/\\s+/g, " ").slice(0, 6000);
  return { codes, body };
}
"""

EXTRACT_CARDS_JS = """
() => {
  const results = [];
  const seen = new Set();

  // Collect promo banner text from header / announcement bars / hero banners
  const bannerNodes = document.querySelectorAll(
    "header, [role='banner'], [class*='promo' i], [class*='banner' i], [class*='announcement' i], [data-test-id*='promo' i], [data-testid*='promo' i]"
  );
  const bannerParts = [];
  for (const el of bannerNodes) {
    const t = (el.innerText || "").replace(/\\s+/g, " ").trim();
    if (t && t.length >= 8 && t.length <= 400) bannerParts.push(t);
    if (bannerParts.length >= 12) break;
  }
  const bodyHead = (document.body ? (document.body.innerText || "") : "").replace(/\\s+/g, " ").slice(0, 2500);
  const pagePromoText = (bannerParts.join(" | ") + " | " + bodyHead).slice(0, 4500);

  let cards = Array.from(document.querySelectorAll(
    "li.s-item, .brwrvr__item-card, .productThumbnailContainer, [data-id='PLI'], [data-id='product-card'], [data-id='productCard'], [data-id^='product-tile'], [data-test-id='product-list-item'], [data-testid*='product-card'], [data-auto-id*='product-card'], article, [data-element='product-module'], .ok-card, .product-tile, .product-cell, .product-card, .ProductCard, [class*='product-card'], [class*='ProductCard'], li.product-item"
  ));
  if (cards.length <= 2) {
    const links = document.querySelectorAll("a[href*='/itm/'], a[href*='~p~'], a[href*='/s/'], a[href*='/p/'], a[href$='/p'], a[href*='/p?'], a[href*='/pd/'], a[href*='/prd/'], a[href*='/product/'], a[href*='/products/'], a[href*='product.do'], a[href*='.html']");
    const parents = new Set();
    for (const a of links) {
      const box = a.closest("article, li, section, div");
      if (box) parents.add(box);
    }
    cards = Array.from(parents);
  }
  const isProductHref = (h) => /\\/(?:pd|p|prd|product|products|itm|s)\\/|\\/p(?:\\?|$)|~p~|product\\.do\\?.*pid=|\\/[A-Z0-9]{6}\\.html/i.test(h);
  for (const card of cards) {
    const a = card.querySelector("a[href*='/products/'], a[href*='/product/'], a[href*='/pd/'], a[href*='~p~'], a[href*='/s/'], a[href*='product.do'], a[href*='/itm/']") || card.querySelector("a[href]") || (card.tagName === "A" ? card : null);
    if (!a) continue;
    const href = a.href;
    if (!href || seen.has(href) || href.includes("/itm/123456")) continue;
    if (/Error_Page|rrec=true|[?&]rec=RECO_/i.test(href)) continue;
    if (/\\/category\\/|\\/collections?\\//i.test(href) && !isProductHref(href)) continue;
    const text = (card.innerText || "").replace(/\\s+/g, " ").trim();
    if (!text || text.length < 6 || text.startsWith("Shop on eBay")) continue;
    // Strip bundle/gift/shipping threshold dollar amounts (e.g. "2 for $100", "Under $100", "orders $75+", "$100+") before reading prices
    const priceText = text.replace(
      /(?:(?:\\b\\d+\\s+for\\s+|free\\s+ship(?:ping)?[^$]{0,30}|(?:orders?|spend|over|above|under|below|on|min(?:imum)?|save|up\\s+to)\\s+(?:of\\s+)?)\\$\\d+(?:\\.\\d{2})?\\+?|\\$\\d+(?:\\.\\d{2})?\\+)/ig,
      " "
    );
    const prices = priceText.match(/\\$\\d+(?:\\.\\d{2})?/g) || [];
    if (!prices.length) continue;
    const titleNode = card.querySelector(
      "[class*='product-name' i], [class*='product-title' i], [class*='pdp-link' i] a, [data-testid*='product-title' i], [data-testid*='product-name' i], [data-qa*='product-name' i], h2, h3, h4"
    );
    const rawDomTitle = (
      (titleNode && titleNode.innerText) ||
      a.getAttribute("title") ||
      a.getAttribute("aria-label") ||
      ""
    ).replace(/\\s+/g, " ").trim();
    const domTitle = (rawDomTitle.length >= 4 && rawDomTitle.length <= 140 && !/^\\$?\\d/.test(rawDomTitle)) ? rawDomTitle : "";
    const isGoodImg = (u) => {
      if (!u) return false;
      const s = String(u).trim();
      if (!s) return false;
      const low = s.toLowerCase();
      if (low.startsWith("data:") || low.includes(".svg") || low.includes("spacer") || low.includes("blank.gif") || low.includes("placeholder") || low.includes("1x1")) return false;
      return true;
    };
    const firstFromSrcset = (val) => {
      if (!val) return "";
      return String(val).split(",")[0].trim().split(/\\s+/)[0] || "";
    };
    const img = card.querySelector("img");
    let imgSrc = "";
    const imgCandidates = [];
    if (img) {
      imgCandidates.push(
        img.getAttribute("src"),
        img.getAttribute("data-src"),
        img.getAttribute("data-lazy"),
        img.getAttribute("data-defer-load"),
        firstFromSrcset(img.getAttribute("srcset")),
        firstFromSrcset(img.getAttribute("data-srcset")),
        img.currentSrc
      );
    }
    const sources = card.querySelectorAll("picture source[srcset], picture source[data-srcset]");
    for (const srcEl of sources) {
      imgCandidates.push(
        firstFromSrcset(srcEl.getAttribute("srcset")),
        firstFromSrcset(srcEl.getAttribute("data-srcset"))
      );
    }
    for (const cand of imgCandidates) {
      if (isGoodImg(cand)) {
        imgSrc = String(cand).trim();
        break;
      }
    }
    if (imgSrc.startsWith("//")) {
      imgSrc = "https:" + imgSrc;
    } else if (imgSrc.startsWith("/")) {
      try {
        imgSrc = new URL(imgSrc, window.location.origin).href;
      } catch (e) {}
    }
    const pctMatch = text.match(/(\\d{1,2})%\\s*off/i);
    seen.add(href);
    results.push({
      url: href,
      text: text.slice(0, 300),
      domTitle: domTitle,
      prices: prices.slice(0, 4),
      pct: pctMatch ? parseInt(pctMatch[1], 10) : null,
      image: imgSrc,
    });
    if (results.length >= 80) break;
  }
  return { title: document.title || "", promoText: pagePromoText, cards: results };
}
"""

BAD_PROMO_CODES = {
    "OFF", "SALE", "CODE", "EXTRA", "SAVE", "DEAL", "DEALS", "FREE", "SHIP", "SHIPPING",
    "CART", "BAG", "NOW", "ONLY", "TODAY", "SHOP", "ONLINE", "STORE", "APPLY",
    "APPLIED", "EXCLUSIONS", "DETAILS", "TERMS", "VALID", "MORE", "ALL", "SELECT",
    "ITEMS", "STYLES", "WITH", "PROMO", "COUPON", "COUPONS", "DISCOUNT", "SAVINGS", "CHECKOUT",
    "SEE", "TRUE", "FALSE", "SHOW", "COPY", "GET", "VIEW", "CLICK", "REVEAL", "UNLOCK",
    "NULL", "NONE", "UNDEFINED", "OFFER", "SITEWIDE", "VERIFIED", "POPULAR", "EXCLUSIVE",
    "LIMITED", "PERCENT", "CODES", "HERE", "WORKED", "EXPIRED", "ACTIVE", "COPYCODE",
    "PUMA", "GAP", "OLD", "NAVY", "NIKE", "ADIDAS", "FOOT", "LOCKER", "SAUCONY", "FACTORY",
    "FOR", "COACH", "TOMMY", "ON", "NORTH", "FACE", "BACKCOUNTRY", "ALS", "EVO", "STEEP", "CARNIVAL",
}


def _has_free_shipping_near(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - 80): min(len(text), end + 80)]
    return bool(re.search(r"free\s+(?:standard\s+|ground\s+|us\s+)?(?:ship(?:ping)?|delivery)", window, re.IGNORECASE))


def extract_extra_promo(text: str | None) -> dict | None:
    """Extract extra promo code (e.g. 'EXTRA 20% SAVINGS WITH CODE CHEER'), free-shipping perks, or auto in-cart extra % off."""
    if not text:
        return None
    t = re.sub(r"\s+", " ", text).strip()

    # 1. Explicit % off + promo code (never cross another '%' and ignore 'up to XX%' banner headlines)
    patterns_code = [
        r"(?:extra|additional)\s+(\d{1,2})%\s*(?:off|savings?|discount)[^.|\n%]{0,45}?(?:with\s+)?(?:promo\s+)?code[:\s]+([A-Z0-9]{3,16})\b",
        r"(\d{1,2})%\s*(?:off|savings?|discount)[^.|\n%]{0,45}?(?:with\s+)?(?:promo\s+)?code[:\s]+([A-Z0-9]{3,16})\b",
        r"(?:use\s+)?(?:promo\s+)?code[:\s]+([A-Z0-9]{3,16})\b[^.|\n%]{0,45}?(?:for\s+)?(?:an?\s+)?(?:extra\s+)?(\d{1,2})%\s*(?:off|savings?|discount)",
    ]
    for idx, pat in enumerate(patterns_code):
        for m in re.finditer(pat, t, re.IGNORECASE):
            if idx == 1 and re.search(r"up\s+to\s*$", t[max(0, m.start() - 10): m.start()], re.IGNORECASE):
                continue
            if idx in (0, 1):
                pct_s, code = m.group(1), m.group(2).upper()
            else:
                code, pct_s = m.group(1).upper(), m.group(2)
            pct = int(pct_s)
            if 5 <= pct <= 75 and code not in BAD_PROMO_CODES and not code.isdigit():
                window = t[max(0, m.start() - 40): min(len(t), m.end() + 40)]
                return {
                    "code": code,
                    "pct": pct,
                    "free_shipping": _has_free_shipping_near(t, m.start(), m.end()),
                    "auto_cart": False,
                    "gender_scope": bot_main._detect_promo_gender_scope(code, window),
                }

    # 2. Free shipping promo code (even without % off, e.g. "Free shipping with code GFSHIP")
    m_fs = re.search(
        r"free\s+(?:standard\s+|ground\s+|us\s+)?(?:ship(?:ping)?|delivery)[^.|\n]{0,45}?(?:with\s+)?(?:promo\s+)?code[:\s]+([A-Z0-9]{3,16})\b",
        t,
        re.IGNORECASE,
    )
    if m_fs:
        code = m_fs.group(1).upper()
        if code not in BAD_PROMO_CODES and not code.isdigit():
            window = t[max(0, m_fs.start() - 40): min(len(t), m_fs.end() + 40)]
            return {
                "code": code,
                "pct": None,
                "free_shipping": True,
                "auto_cart": False,
                "gender_scope": bot_main._detect_promo_gender_scope(code, window),
            }

    # 3. Automatic extra % off in cart / at checkout (no code required, e.g. Levi's / Gap Factory "Extra 50% Off Sale Styles! Auto-applied at checkout.")
    m_cart = re.search(
        r"\b(?:extra|additional)\s+(\d{1,2})\s*%\s*off[^<\n\"'%]{0,95}?"
        r"(?:auto(?:matically)?[\s\-]+applied|(?:applied|taken)(?:\s+(?:to|in)\s+(?:your\s+)?(?:cart|bag))?\s+(?:at|in)\s+(?:checkout|cart|bag)|no\s+code\s+(?:needed|required)|(?:at|in)\s+(?:checkout|cart|bag))\b",
        t,
        re.IGNORECASE,
    )
    if m_cart:
        pct = int(m_cart.group(1))
        if 5 <= pct <= 75:
            window = t[max(0, m_cart.start() - 40): min(len(t), m_cart.end() + 40)]
            return {
                "code": None,
                "pct": pct,
                "free_shipping": _has_free_shipping_near(t, m_cart.start(), m_cart.end()),
                "auto_cart": True,
                "gender_scope": bot_main._detect_promo_gender_scope(None, window),
            }

    return None


_CARD_NOISE_PREFIX_RE = re.compile(
    r"^(?:"
    r"new\s+to\s+sale|to\s+sale|further\s+reduced|add\s+to\s+(?:bag|cart)|quick\s+(?:view|add|shop)"
    r"|shop\s+now|shop|final\s+sale|clearance|limited[\s-]?time|just\s+in|trending|sponsored|staff\s+pick"
    r"|selling\s+fast|matching\s+set|top\s+rated|just\s+dropped|new(?:\s+arrival)?|best\s*sell(?:er|ing)"
    r"|online\s+exclusive|limited\s+edition|member\s+exclusive|last\s+season|extra\s+\d+%[^|•]+"
    r"|save\s+\d+%|select\s+colors?|\+\s*\d+\s*(?:more\s+)?(?:colors?|more)?"
    r"|\d+\s+(?:more\s+)?colors?|(?:[1-9]\s+){2,8}[1-9]"
    r")\b[\s\-|•,:]*",
    re.IGNORECASE,
)


def _strip_card_ui_noise(text: str) -> str:
    s = re.sub(r",?\s*(?:current|original)\s+price\b.*", "", text or "", flags=re.IGNORECASE)
    s = re.sub(r"\$\d+(?:\.\d{2})?.*", "", s).strip(" -|•,:")
    # Strip repeated inline promo/CTA buttons anywhere in the title string
    s = re.sub(
        r"\b(?:further\s+reduced|add\s+to\s+(?:bag|cart)|quick\s+(?:view|add|shop)|new\s+to\s+sale|to\s+sale|last\s+season|staff\s+pick)\b",
        " ",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\+\s*\d+\s*(?:more\s+)?(?:colors?|more)\b", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\b\d+\s+more\s+colors?\b", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"(?:^|\s)\+\s*\d+(?=\s|$)", " ", s)
    # Strip swatch/carousel digit runs like "1 2 3 4 5" and star ratings like "4.1 (1250)"
    s = re.sub(r"(?:^|\s)(?:[1-9]\s+){2,8}[1-9](?=\s|$)", " ", s)
    s = re.sub(r"(?:^|\s)\d(?:\.\d)?\s*\(\d[\d,]*\)(?=\s|$)", " ", s)
    s = re.sub(r"\s+", " ", s).strip(" -|•,:")
    for _ in range(6):
        updated = _CARD_NOISE_PREFIX_RE.sub("", s).strip(" -|•,:")
        if updated == s:
            break
        s = updated
    # Strip trailing leftover price labels (e.g. "... Shoulder Bag Was" when "$299.50" was stripped)
    s = re.sub(r"(?:\s+\b(?:was|now|orig(?:inal)?|sale\s+price|sale|reg(?:ular)?|from|save|price\s+reduced(?:\s+to)?|current\s+price|original\s+price)\b)+\s*$", "", s, flags=re.IGNORECASE).strip(" -|•,:")
    # Collapse accidental consecutive duplicate words (e.g. "Crocs Crocs", "Premium Premium")
    s = re.sub(r"\b([A-Za-z][A-Za-z'&-]{1,20})\s+\1\b", r"\1", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip(" -|•,:")
    return s


def clean_card_title(raw_text: str, brand_prefix: str | None, dom_title: str | None = None) -> str:
    clean_t = _strip_card_ui_noise(dom_title or "") if dom_title else ""
    if len(clean_t) < 5 or (brand_prefix and clean_t.lower() == brand_prefix.lower()):
        clean_t = _strip_card_ui_noise(raw_text)
    if len(clean_t) < 5:
        clean_t = _strip_card_ui_noise(raw_text[:120])
    # Reject cards whose title collapsed to just the brand name with no actual product name
    if brand_prefix and re.sub(r"[^a-z0-9]+", "", clean_t.lower()) == re.sub(r"[^a-z0-9]+", "", brand_prefix.lower()):
        return ""
    if brand_prefix and brand_prefix.lower() not in clean_t.lower():
        clean_t = f"{brand_prefix} {clean_t}"
    return clean_t[:140]


def load_active_promos_from_db() -> dict[str, dict]:
    promos: dict[str, dict] = {}
    try:
        rows = supabase.table("active_promos").select("*").execute().data or []
        now = datetime.now(timezone.utc)
        for r in rows:
            bk = (r.get("brand") or "").strip().lower()
            code = (r.get("code") or "").strip().upper()
            exp_raw = r.get("expires_at")
            if not bk or not code:
                continue
            if exp_raw:
                try:
                    exp_dt = datetime.fromisoformat(exp_raw.replace("Z", "+00:00"))
                    if exp_dt < now:
                        continue
                except Exception:
                    pass
            is_auto_cart = (code == "AUTO_CART")
            promos[bk] = {
                "code": None if is_auto_cart else code,
                "pct": r.get("pct"),
                "free_shipping": False,
                "auto_cart": is_auto_cart,
                "verified_in_cart": (r.get("source") or "").lower() == "verified_cart",
                "gender_scope": bot_main._detect_promo_gender_scope(None if is_auto_cart else code),
            }
    except Exception as e:
        logger.warning("active_promos load warning: %s", e)
    return promos


def save_official_promo_to_db(promo_key: str, promo: dict, source: str = "official") -> None:
    if not promo_key or not promo:
        return
    is_auto_cart = bool(promo.get("auto_cart") and promo.get("pct"))
    code = promo.get("code")
    if not code and not is_auto_cart:
        return
    db_code = code if code else "AUTO_CART"
    db_source = source if code else "авто в корзине"
    try:
        now = datetime.now(timezone.utc)
        supabase.table("active_promos").upsert(
            {
                "brand": promo_key.lower(),
                "code": db_code,
                "pct": promo.get("pct"),
                "fixed": None,
                "fixed_cur": None,
                "source": db_source,
                "expires_at": (now + timedelta(seconds=bot_main.PROMO_TTL_SECONDS)).isoformat(),
                "updated_at": now.isoformat(),
            },
            on_conflict="brand",
        ).execute()
    except Exception as e:
        logger.warning("active_promos upsert warning: %s", e)


async def fetch_couponfollow_codes(page, cf_slug: str) -> list[str]:
    """Fetch top candidate promo codes from CouponFollow for a store domain."""
    if not cf_slug:
        return []
    url = f"https://couponfollow.com/site/{cf_slug}"
    codes: list[str] = []
    try:
        resp = await page.goto(url, wait_until="domcontentloaded", timeout=15000)
        if not resp or resp.status >= 400:
            logger.info("🏷 CouponFollow (%s): HTTP %s", cf_slug, resp.status if resp else 0)
            return []
        await page.wait_for_timeout(1500)
        data = await page.evaluate(EXTRACT_COUPONFOLLOW_JS)
        for c in data.get("codes", []):
            if c not in BAD_PROMO_CODES and not c.isdigit() and c not in codes:
                codes.append(c)
        # Also parse explicit "code XYZ" mentions from CouponFollow text
        p = extract_extra_promo(data.get("body", ""))
        if p and p.get("code") and p["code"] not in codes:
            codes.insert(0, p["code"])
        logger.info("🏷 CouponFollow (%s): найдено кандидатов: %s", cf_slug, codes[:3])
    except Exception as e:
        logger.info("🏷 CouponFollow (%s) пропущен: %s", cf_slug, str(e)[:80])
    return codes[:3]


async def verify_promo_in_cart(page, sample_url: str, cart_url: str, candidate_codes: list[str]) -> dict | None:
    """Add 1 test item to cart, apply candidate promo codes, and return the first code that truly lowers the cart total."""
    if not sample_url or not cart_url or not candidate_codes:
        return None
    try:
        resp = await page.goto(sample_url, wait_until="domcontentloaded", timeout=20000)
        if not resp or resp.status >= 400:
            return None
        await page.wait_for_timeout(2000)

        # Select an available size if required (try common size button selectors)
        size_selectors = [
            "button[data-test-id*='size' i]:not([disabled])",
            "[data-testid*='size' i] button:not([disabled])",
            "button[aria-label*='Size' i]:not([disabled])",
            "label[class*='size' i]",
            ".size-selector button:not([disabled])",
        ]
        for sel in size_selectors:
            loc = page.locator(sel)
            if await loc.count() > 0:
                try:
                    await loc.first.click(timeout=2500)
                    await page.wait_for_timeout(500)
                    break
                except Exception:
                    pass

        # Click Add to Cart / Add to Bag
        atc_selectors = [
            "button[data-test-id*='add-to-cart' i]",
            "button[data-testid*='add-to-cart' i]",
            "button[data-testid*='add-to-bag' i]",
            "button:has-text('Add to Cart')",
            "button:has-text('Add to Bag')",
            "button:has-text('ADD TO CART')",
            "button:has-text('ADD TO BAG')",
        ]
        added = False
        for sel in atc_selectors:
            loc = page.locator(sel)
            if await loc.count() > 0:
                try:
                    await loc.first.click(timeout=3000)
                    added = True
                    await page.wait_for_timeout(2500)
                    break
                except Exception:
                    pass
        if not added:
            logger.info("🛒 Cart verify: не удалось нажать Add to Cart на %s", sample_url[:55])
            return None

        await page.goto(cart_url, wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(2500)
        before_total = await page.evaluate(EXTRACT_CART_TOTAL_JS)
        if not before_total:
            logger.info("🛒 Cart verify (%s): не удалось прочитать сумму корзины", cart_url)
            return None

        # Expand promo code input if collapsed behind an accordion/button
        for toggle_sel in [
            "button:has-text('Promo')",
            "button:has-text('Apply a Promo')",
            "summary:has-text('Promo')",
            "button:has-text('Coupon')",
        ]:
            loc = page.locator(toggle_sel)
            if await loc.count() > 0:
                try:
                    await loc.first.click(timeout=2000)
                    await page.wait_for_timeout(500)
                    break
                except Exception:
                    pass

        input_sel = "input[name*='promo' i], input[id*='promo' i], input[placeholder*='promo' i], input[placeholder*='code' i], input[name*='coupon' i], input[id*='coupon' i]"
        promo_input = page.locator(input_sel)
        if await promo_input.count() == 0:
            logger.info("🛒 Cart verify (%s): поле промокода не найдено (сумма $%.2f)", cart_url, before_total)
            return None

        for code in candidate_codes[:3]:
            try:
                await promo_input.first.fill(code, timeout=2500)
                apply_btn = page.locator("button:has-text('Apply'), button:has-text('APPLY'), button[type='submit']:has-text('Apply')")
                if await apply_btn.count() > 0:
                    await apply_btn.first.click(timeout=2500)
                else:
                    await promo_input.first.press("Enter")
                await page.wait_for_timeout(2500)
                after_total = await page.evaluate(EXTRACT_CART_TOTAL_JS)
                if after_total and after_total < before_total - 0.50:
                    pct = int(round((before_total - after_total) / before_total * 100))
                    if 5 <= pct <= 75:
                        logger.info(
                            "✅ Cart verify (%s): код %s СРАБОТАЛ! $%.2f -> $%.2f (-%d%%)",
                            cart_url, code, before_total, after_total, pct,
                        )
                        return {"code": code, "pct": pct, "auto_cart": False, "verified_in_cart": True}
                logger.info("❌ Cart verify (%s): код %s не снизил цену ($%.2f)", cart_url, code, before_total)
            except Exception as e:
                logger.info("⚠️ Cart verify (%s) код %s ошибка: %s", cart_url, code, str(e)[:70])
    except Exception as e:
        logger.info("⚠️ Cart verify (%s) пропущен: %s", cart_url, str(e)[:80])
    return None


async def fetch_rates(session: aiohttp.ClientSession) -> None:
    try:
        async with session.get("https://open.er-api.com/v6/latest/USD", timeout=aiohttp.ClientTimeout(total=10)) as r:
            if r.status == 200:
                data = await r.json()
                if data.get("result") == "success":
                    rates = data["rates"]
                    bot_main.EXCHANGE_RATES = {
                        "USD": 1.0,
                        "GBP": float(rates.get("GBP", 0.79)),
                        "EUR": float(rates.get("EUR", 0.92)),
                        "UAH": float(rates.get("UAH", 41.5)),
                    }
    except Exception as e:
        logger.warning("Rates fetch error: %s", e)


async def get_bot_username(session: aiohttp.ClientSession) -> str | None:
    try:
        async with session.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getMe", timeout=aiohttp.ClientTimeout(total=10)) as r:
            if r.status == 200:
                data = await r.json()
                return (data.get("result") or {}).get("username")
    except Exception:
        pass
    return None


async def send_telegram_deal(
    session: aiohttp.ClientSession,
    text: str,
    image_url: str | None,
    kb: dict,
    silent: bool,
    chat_id: str | int | None = None,
) -> bool:
    target_chat = chat_id if chat_id is not None else CHANNEL_ID
    for _ in range(2):
        if image_url and image_url.startswith("http"):
            payload = {
                "chat_id": target_chat,
                "photo": image_url,
                "caption": text[:1024],
                "parse_mode": "HTML",
                "reply_markup": kb,
                "disable_notification": silent,
            }
            need_byte_fallback = False
            try:
                async with session.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto", json=payload, timeout=aiohttp.ClientTimeout(total=20)) as r:
                    if r.status == 200:
                        return True
                    if r.status == 429:
                        data = await r.json()
                        wait_s = int((data.get("parameters") or {}).get("retry_after", 5)) + 1
                        logger.info("⏳ Telegram 429 — жду %d сек...", wait_s)
                        await asyncio.sleep(wait_s)
                        continue
                    err_txt = (await r.text())[:200]
                    logger.warning("⚠️ Telegram sendPhoto HTTP %s (%s): %s", r.status, image_url[:80], err_txt)
                    need_byte_fallback = True
            except Exception as e:
                logger.warning("⚠️ Telegram sendPhoto fallback (%s): %s", image_url[:80], str(e)[:80])
                need_byte_fallback = True

            if need_byte_fallback:
                try:
                    parsed = urlparse(image_url)
                    dl_headers = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                        "Accept": "image/jpeg,image/png,image/webp,image/*;q=0.8",
                    }
                    if parsed.scheme and parsed.netloc:
                        dl_headers["Referer"] = f"{parsed.scheme}://{parsed.netloc}/"
                    img_bytes = None
                    img_ct = "image/jpeg"
                    img_name = "deal.jpg"
                    async with session.get(image_url, headers=dl_headers, timeout=aiohttp.ClientTimeout(total=12)) as img_resp:
                        ct = (img_resp.headers.get("Content-Type") or "").lower().split(";")[0].strip()
                        if img_resp.status == 200 and ct.startswith("image/") and "svg" not in ct:
                            raw = await img_resp.read()
                            if 1024 <= len(raw) <= 9_500_000:
                                img_bytes = raw
                                img_ct = ct
                                img_name = "deal.png" if "png" in ct else ("deal.webp" if "webp" in ct else "deal.jpg")
                    if img_bytes:
                        form = aiohttp.FormData()
                        form.add_field("chat_id", str(target_chat))
                        form.add_field("caption", text[:1024])
                        form.add_field("parse_mode", "HTML")
                        form.add_field("reply_markup", json.dumps(kb))
                        form.add_field("disable_notification", "true" if silent else "false")
                        form.add_field("photo", img_bytes, filename=img_name, content_type=img_ct)
                        async with session.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto", data=form, timeout=aiohttp.ClientTimeout(total=25)) as up_r:
                            if up_r.status == 200:
                                return True
                            if up_r.status == 429:
                                data = await up_r.json()
                                wait_s = int((data.get("parameters") or {}).get("retry_after", 5)) + 1
                                logger.info("⏳ Telegram 429 — жду %d сек...", wait_s)
                                await asyncio.sleep(wait_s)
                                continue
                            up_err = (await up_r.text())[:200]
                            logger.warning("⚠️ Telegram sendPhoto multipart HTTP %s (%s): %s", up_r.status, image_url[:80], up_err)
                except Exception as e:
                    logger.warning("⚠️ Telegram sendPhoto multipart fallback error (%s): %s", image_url[:80], str(e)[:80])
        payload = {
            "chat_id": target_chat,
            "text": text[:4096],
            "parse_mode": "HTML",
            "reply_markup": kb,
            "disable_web_page_preview": False,
            "disable_notification": silent,
        }
        try:
            async with session.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json=payload, timeout=aiohttp.ClientTimeout(total=20)) as r:
                if r.status == 200:
                    return True
                if r.status == 429:
                    data = await r.json()
                    wait_s = int((data.get("parameters") or {}).get("retry_after", 5)) + 1
                    logger.info("⏳ Telegram 429 — жду %d сек...", wait_s)
                    await asyncio.sleep(wait_s)
                    continue
                return False
        except Exception as e:
            logger.warning("⚠️ Telegram sendMessage error: %s", str(e)[:80])
            await asyncio.sleep(2)
    return False


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    s = str(raw).strip()
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    elif re.search(r"[+-]\d{2}$", s):
        s = s + ":00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def is_already_posted(deal_id: str, title: str, brand: str, url: str, new_price: str) -> tuple[bool, str | None]:
    try:
        now = datetime.now(timezone.utc)
        existing = (
            supabase.table("posted_deals")
            .select("id,title,price,created_at")
            .eq("deal_id", deal_id)
            .limit(1)
            .execute()
            .data
            or []
        )
        if existing:
            row = existing[0]
            row_title = row.get("title") or ""
            dt = _parse_iso_utc(row.get("created_at"))
            age_sec = (now - dt).total_seconds() if dt is not None else None
            if row_title.startswith("[DEAD]"):
                if age_sec is not None and age_sec < 48 * 3600:
                    return True, None
            elif age_sec is None or age_sec < bot_main.DEAL_DEDUP_DAYS * 86400:
                prev_price = bot_main.format_db_price(row.get("price"))
                if bot_main.is_price_drop(prev_price, new_price):
                    return False, prev_price
                return True, None

        since_iso = (now - timedelta(days=bot_main.DEAL_DEDUP_DAYS)).isoformat()
        recent = (
            supabase.table("posted_deals")
            .select("title,url,price")
            .eq("brand", brand)
            .gte("created_at", since_iso)
            .order("created_at", desc=True)
            .limit(150)
            .execute()
            .data
            or []
        )
        norm_u = bot_main.normalize_url_for_dedup(url)
        for row in recent:
            row_title = row.get("title") or ""
            if row_title.startswith("[DEAD]"):
                continue
            same_u = bool(norm_u and row.get("url") and bot_main.normalize_url_for_dedup(row["url"]) == norm_u)
            same_t = bool(row_title and bot_main.is_similar_product(title, row_title, url_a=url, url_b=row.get("url") or ""))
            if same_u or same_t:
                prev_price = bot_main.format_db_price(row.get("price"))
                if bot_main.is_price_drop(prev_price, new_price):
                    return False, prev_price
                return True, None
    except Exception as e:
        logger.warning("is_already_posted warning: %s", e)
    return False, None


def _is_product_sample_url(url: str) -> bool:
    u = (url or "").lower()
    if not u.startswith("http"):
        return False
    if "/category/" in u or "/collections/" in u:
        return False
    return any(tok in u for tok in ("/pd/", "/p/", "/product/", "/products/", "product.do", "/itm/", "~p~", "/s/"))


def _resolve_card_image_url(image_url: str | None, product_url: str) -> str | None:
    """Ensure clean JPEG photo URLs (CalvinKlein.us & TommyHilfiger.com lazy-loaded cards via deterministic Scene7 SKU URLs)."""
    img = (image_url or "").strip()
    img_low = img.lower()
    if img and ("calvinklein.scene7.com" in img_low or "shoptommy.scene7.com" in img_low):
        if "fmt=webp" in img_low:
            img = re.sub(r"fmt=webp", "fmt=jpeg", img, flags=re.IGNORECASE)
        elif "?" not in img:
            img = f"{img}?wid=600&fmt=jpeg"
        return img
    if img:
        return img
    u = (product_url or "").strip()
    u_low = u.lower()
    scene7_host = (
        "https://calvinklein.scene7.com/is/image/CalvinKlein"
        if "calvinklein.us" in u_low
        else ("https://shoptommy.scene7.com/is/image/ShopTommy" if "usa.tommy.com" in u_low else None)
    )
    if scene7_host:
        m_sku = re.search(r"/([A-Z0-9]{4,10})-([A-Z0-9]{2,5})\.html(?:\?|$)", u, re.IGNORECASE)
        if m_sku:
            style_code = m_sku.group(1).upper()
            color_code = m_sku.group(2).upper()
            return f"{scene7_host}/{style_code}_{color_code}_main?wid=600&fmt=jpeg"
    return None


async def _verify_scene7_image_url(session: aiohttp.ClientSession, img_url: str | None) -> str | None:
    """Verify Calvin Klein / Tommy Hilfiger Scene7 image URL and fall back across _main/_alternate1/_alternate2."""
    if not img_url:
        return None
    low = img_url.lower()
    if "calvinklein.scene7.com/is/image/" not in low and "shoptommy.scene7.com/is/image/" not in low:
        return img_url
    base = img_url.split("?", 1)[0]
    candidates = [img_url]
    m_suf = re.match(r"^(.*)_(main|alternate1|alternate2)$", base, re.IGNORECASE)
    if m_suf:
        stem = m_suf.group(1)
        for suf in ("_main", "_alternate1", "_alternate2"):
            cand = f"{stem}{suf}?wid=600&fmt=jpeg"
            if cand.split("?", 1)[0].lower() != base.lower():
                candidates.append(cand)
    for cand in candidates:
        try:
            async with session.head(
                cand,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=aiohttp.ClientTimeout(total=5),
                allow_redirects=True,
            ) as resp:
                if resp.status in (405, 501):
                    if await bot_main._is_valid_scene7_product_image(cand, session):
                        return cand
                    continue
                if resp.status != 200:
                    continue
                ct = (resp.headers.get("Content-Type") or "").lower().split(";", 1)[0].strip()
                cl_raw = (resp.headers.get("Content-Length") or "").strip()
                cl = int(cl_raw) if cl_raw.isdigit() else None
                if ct.startswith("image/") and (cl is None or cl >= 1024):
                    return cand
        except Exception:
            pass
    return None


async def _scan_target_list(
    page,
    target_list: list[dict],
    db_promos: dict[str, dict],
    found_deals: list[dict],
    store_samples: dict[str, str],
    store_banner_promos: dict[str, dict],
    tag: str = "",
    proxy_bytes: list[int] | None = None,
) -> list[dict]:
    failed_targets: list[dict] = []
    blocked_by_prefix: Counter[str] = Counter()
    for target in target_list:
        if proxy_bytes is not None and (proxy_bytes[0] / (1024 * 1024)) >= PROXY_MAX_MB_PER_RUN:
            logger.info("🛑 Достигнут лимит трафика прокси (%.1f МБ) — останавливаю прокси-сканирование.", PROXY_MAX_MB_PER_RUN)
            break
        store = target["store"]
        prefix = target.get("prefix") or store.lower()
        if tag == "[PROXY] " and blocked_by_prefix[prefix] >= 2:
            logger.info("⏭️ %s%s (%s): пропущен (2+ подряд 403/блок для %s)", tag, store, target["url"][:50], prefix)
            continue
        url = target["url"]
        promo_key = target.get("promo_key", "")
        try:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            status = resp.status if resp else 0
            if status in (403, 429, 503):
                logger.info("🌐 %s%s (%s): HTTP %s | пропущен (блок)", tag, store, url[:50], status)
                blocked_by_prefix[prefix] += 1
                failed_targets.append(target)
                continue
            try:
                await page.wait_for_selector(target["wait_selector"], timeout=8000)
            except Exception:
                await page.wait_for_timeout(3000)
            try:
                for scroll_y in (800, 1800, 3000):
                    await page.evaluate(f"window.scrollTo(0, {scroll_y})")
                    await page.wait_for_timeout(600)
            except Exception:
                pass

            extracted = await page.evaluate(EXTRACT_CARDS_JS)
            page_title = extracted.get("title", "")
            raw_cards = extracted.get("cards", [])
            page_promo = extract_extra_promo(extracted.get("promoText", ""))
            if (
                page_promo
                and (page_promo.get("code") or (page_promo.get("auto_cart") and page_promo.get("pct")))
                and promo_key
                and tag != "[TALL] "
                and not page_promo.get("gender_scope")
            ):
                store_banner_promos[promo_key] = page_promo
                save_official_promo_to_db(
                    promo_key,
                    page_promo,
                    source="official" if page_promo.get("code") else "авто в корзине",
                )
            if not page_promo and promo_key and promo_key in db_promos:
                page_promo = db_promos[promo_key]

            if raw_cards and promo_key and promo_key not in store_samples:
                for rc in raw_cards:
                    if _is_product_sample_url(rc.get("url", "")):
                        store_samples[promo_key] = rc["url"]
                        break

            promo_log = (
                f" | 🎟 {page_promo['code']} (-{page_promo['pct']}%)"
                if (page_promo and page_promo.get("code") and page_promo.get("pct"))
                else (
                    f" | 🎟 {page_promo['code']} (🚚 Free Ship)"
                    if (page_promo and page_promo.get("code") and page_promo.get("free_shipping"))
                    else (f" | 🏷 -{page_promo['pct']}% в корзине" if (page_promo and page_promo.get("pct")) else "")
                )
            )
            logger.info(
                "🌐 %s%s (%s): HTTP %s | title=%r | карточек: %d%s",
                tag, store, url[:50], status, page_title[:45], len(raw_cards), promo_log,
            )
            if not raw_cards:
                failed_targets.append(target)
                continue
            blocked_by_prefix[prefix] = 0

            for c in raw_cards:
                prices = c["prices"]
                nums = sorted([(float(x.replace("$", "")), x) for x in prices], key=lambda t: t[0])
                cur_val, cur_str = nums[0]
                orig_val, orig_str = (nums[-1] if len(nums) >= 2 and nums[-1][0] > cur_val else (None, None))

                card_promo = extract_extra_promo(c["text"]) or page_promo
                if card_promo:
                    p_gender = card_promo.get("gender_scope") or bot_main._detect_promo_gender_scope(card_promo.get("code"))
                    if p_gender:
                        item_gender = bot_main._detect_item_gender(
                            c.get("domTitle") or c.get("text") or "",
                            c.get("url") or url,
                        )
                        if item_gender != p_gender:
                            card_promo = None
                final_val = cur_val
                final_str = cur_str
                if card_promo and card_promo.get("pct"):
                    final_val = round(cur_val * (1.0 - card_promo["pct"] / 100.0), 2)
                    final_str = f"${final_val:.2f}"

                disc = c.get("pct")
                if orig_val and orig_val > final_val:
                    disc = int(round((orig_val - final_val) / orig_val * 100))
                elif not disc and card_promo and card_promo.get("pct"):
                    disc = card_promo["pct"]

                clean_t = clean_card_title(c["text"], target.get("brand_prefix"), dom_title=c.get("domTitle"))
                if not clean_t:
                    continue
                url_slug = (c.get("url") or "").replace("-", " ").replace("/", " ")
                if bot_main.STOP_WORDS_REGEX.search(clean_t) or bot_main.STOP_WORDS_REGEX.search(url_slug):
                    continue
                if bot_main.is_youth_or_kids_item(title=clean_t, url=c.get("url") or ""):
                    continue
                if (
                    not str(target.get("prefix") or "").startswith("tall_")
                    and bot_main.detect_deal_category(clean_t, url=c.get("url") or "") == "footwear"
                    and bot_main.is_pure_running_shoe(title=clean_t, url=c.get("url") or "")
                ):
                    continue
                if target.get("footwear_only") and re.search(
                    r"\b(?:jibbitz|charm|charms|sock|socks|bag|tote|backpack|pouch|hat|cap|beanie|lanyard|pack|tee|shirt|hoodie|jacket|shorts|pants|case|wallet)\b",
                    clean_t,
                    re.IGNORECASE,
                ):
                    continue

                brand = bot_main.find_matched_brand(clean_t)
                if not brand:
                    continue

                found_deals.append({
                    "deal_id": f"direct:{target['prefix']}:{bot_main.normalize_url_for_dedup(c['url'])}",
                    "store": store,
                    "promo_key": promo_key,
                    "brand": brand,
                    "title": clean_t,
                    "price": cur_str,
                    "cur_val": cur_val,
                    "orig_val": orig_val,
                    "final_price": final_str if (card_promo and card_promo.get("pct")) else None,
                    "eval_price": final_str,
                    "orig_price": orig_str,
                    "discount_pct": disc,
                    "promo": card_promo,
                    "url": c["url"],
                    "image_url": _resolve_card_image_url(c.get("image"), c["url"]),
                })
        except Exception as e:
            logger.warning("⚠️ Ошибка %s: %s", store, e)
            failed_targets.append(target)
            # Reset page state so SSL/redirect errors never domino-interrupt subsequent targets (incl. Tall radar)
            try:
                await page.goto("about:blank", wait_until="domcontentloaded", timeout=5000)
            except Exception:
                pass
    return failed_targets


DEAD_PAGE_MARKERS = (
    "sorry about that",
    "we couldn't find the page",
    "we could not find the page",
    "can't find the page",
    "cannot find the page",
    "page not found",
    "page you're looking for",
    "page you are looking for",
    "product is no longer available",
    "this item is no longer available",
    "item is no longer available",
    "no longer available",
    "currently unavailable",
    "this item is out of stock",
)

BLOCKED_PAGE_MARKERS = (
    "access denied",
    "attention required",
    "just a moment",
    "verify you are human",
    "reference #",
    "perimeterx",
    "px-captcha",
    "enable javascript and cookies to continue",
    "akamai",
    "forbidden",
)

AKAMAI_FIRST_HOSTS = (
    "finishline.com",
    "jdsports.com",
    "bloomingdales.com",
    "macys.com",
    "famousfootwear.com",
    "nordstrom.com",
    "nordstromrack.com",
)

EXTRACT_LIVE_PDP_JS = """
() => {
  const title = (document.title || "").trim();
  const finalUrl = window.location.href || "";
  const bodyText = (document.body ? (document.body.innerText || "") : "").replace(/\\s+/g, " ").trim().slice(0, 6000);

  // 1. JSON-LD Product offers
  const ldInstock = [];
  const ldAny = [];
  let ldHasInStock = false;
  let ldHasOutOfStock = false;
  for (const sc of document.querySelectorAll("script[type='application/ld+json']")) {
    try {
      const parsed = JSON.parse(sc.textContent || "");
      const stack = Array.isArray(parsed) ? [...parsed] : [parsed];
      while (stack.length) {
        const node = stack.pop();
        if (!node || typeof node !== "object") continue;
        if (Array.isArray(node)) { stack.push(...node); continue; }
        if (Array.isArray(node["@graph"])) stack.push(...node["@graph"]);
        const t = String(node["@type"] || "").toLowerCase();
        if (!t.includes("product")) continue;
        const offers = Array.isArray(node.offers) ? node.offers : (node.offers ? [node.offers] : []);
        for (const off of offers) {
          if (!off || typeof off !== "object") continue;
          const cur = String(off.priceCurrency || "USD").toUpperCase();
          if (cur && cur !== "USD") continue;
          const avail = String(off.availability || "").toLowerCase();
          if (avail.includes("instock")) ldHasInStock = true;
          else if (avail.includes("outofstock")) ldHasOutOfStock = true;
          const rawP = off.price ?? off.lowPrice;
          if (rawP !== undefined && rawP !== null) {
            const val = parseFloat(String(rawP).replace(/[^0-9.]/g, ""));
            if (val >= 1 && val <= 5000) {
              if (avail.includes("instock")) ldInstock.push(val);
              else if (!avail.includes("outofstock")) ldAny.push(val);
            }
          }
        }
      }
    } catch (e) {}
  }

  // 2. Meta price
  let metaPrice = null;
  for (const sel of ["meta[property='product:price:amount']", "meta[property='og:price:amount']", "meta[itemprop='price']"]) {
    const el = document.querySelector(sel);
    if (el) {
      const v = parseFloat(String(el.getAttribute("content") || "").replace(/[^0-9.]/g, ""));
      if (v >= 1 && v <= 5000) { metaPrice = v; break; }
    }
  }

  // 3. Visible non-strikethrough PDP price elements (skip Klarna/Afterpay/free-shipping text)
  const domPrices = [];
  const badCtx = /klarna|afterpay|affirm|zip|sezzle|interest-free|payments?\\s+of|\\/mo|per\\s+month|free\\s+ship|orders?\\s+over|save\\s+\\$|get\\s+\\$/i;
  const priceSelectors = [
    "[data-testid*='price' i]",
    "[data-test-id*='price' i]",
    "[class*='ProductPrice' i]",
    "[class*='product-price' i]",
    "[class*='now-price' i]",
    "[class*='nowPrice' i]",
    "[class*='sale-price' i]",
    "[class*='salePrice' i]",
    "[class*='fullPrice' i]",
    "[class*='current-price' i]",
    "[class*='price-sales' i]",
    "[itemprop='price']"
  ].join(",");

  const priceNodes = document.querySelectorAll(priceSelectors);
  for (const el of priceNodes) {
    if (domPrices.length >= 12) break;
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "del" || tag === "s" || el.closest("del, s, [class*='was' i], [class*='orig' i], [class*='strike' i], [class*='compare' i]")) continue;
    try {
      const st = window.getComputedStyle(el);
      if (st.display === "none" || st.visibility === "hidden") continue;
      if ((st.textDecorationLine || st.textDecoration || "").includes("line-through")) continue;
    } catch (e) {}
    const txt = (el.innerText || el.getAttribute("content") || "").replace(/\\s+/g, " ").trim();
    if (!txt || txt.length > 90 || badCtx.test(txt)) continue;
    const matches = txt.match(/\\$(\\d+(?:\\.\\d{2})?)/g) || [];
    for (const m of matches) {
      const v = parseFloat(m.slice(1));
      if (v >= 1 && v <= 5000) domPrices.push(v);
    }
  }

  // 4. Add to Cart / Bag button presence & enabled state
  let hasEnabledAtc = false;
  let hasDisabledAtc = false;
  const btns = document.querySelectorAll("button, a[role='button'], input[type='submit']");
  for (const b of btns) {
    const txt = (b.innerText || b.value || b.getAttribute("aria-label") || "").replace(/\\s+/g, " ").trim().toLowerCase();
    if (!txt || txt.length > 45) continue;
    if (/^(?:add to (?:cart|bag|basket)|buy now)$/.test(txt) || txt.includes("add to bag") || txt.includes("add to cart")) {
      const isDis = b.disabled || b.getAttribute("aria-disabled") === "true" || /disabled|sold.?out|out.?of.?stock/i.test(b.className || "");
      if (isDis) hasDisabledAtc = true;
      else hasEnabledAtc = true;
    }
  }

  return {
    title,
    finalUrl,
    bodyText,
    ldInstock,
    ldAny,
    ldHasInStock,
    ldHasOutOfStock,
    metaPrice,
    domPrices,
    hasEnabledAtc,
    hasDisabledAtc,
  };
}
"""


async def _inspect_page_live(pg, url: str) -> dict:
    """
    Open a product URL in a Playwright/Camoufox page and return:
      {"status": "live"|"dead"|"blocked", "live_price": float|None, "http": int, "title": str, "reason": str}
    """
    orig_path = (urlparse(url).path or "").strip("/")
    try:
        resp = await pg.goto(url, wait_until="domcontentloaded", timeout=22000)
        http_code = resp.status if resp else 0
        if http_code in (404, 410):
            return {"status": "dead", "live_price": None, "http": http_code, "title": "", "reason": f"HTTP {http_code}"}
        if http_code in (403, 429, 0):
            return {"status": "blocked", "live_price": None, "http": http_code, "title": "", "reason": f"HTTP {http_code}"}

        await pg.wait_for_timeout(2200)
        info = await pg.evaluate(EXTRACT_LIVE_PDP_JS)
        title = info.get("title") or ""
        title_low = title.lower()
        body_low = (info.get("bodyText") or "").lower()
        final_url = info.get("finalUrl") or url
        final_path = (urlparse(final_url).path or "").strip("/").lower()

        if any(bm in title_low for bm in BLOCKED_PAGE_MARKERS) or (len(body_low) < 1200 and any(bm in body_low for bm in BLOCKED_PAGE_MARKERS)):
            return {"status": "blocked", "live_price": None, "http": http_code, "title": title[:60], "reason": "anti-bot page"}

        if any(tok in final_path for tok in ("404", "not-found", "page-not-found")):
            return {"status": "dead", "live_price": None, "http": http_code, "title": title[:60], "reason": "redirected to 404"}
        if orig_path and len(orig_path.split("/")) >= 2 and final_path in ("", "en", "us", "us/en", "en-us", "home"):
            return {"status": "dead", "live_price": None, "http": http_code, "title": title[:60], "reason": "redirected to home"}

        if any(m in body_low for m in DEAD_PAGE_MARKERS) or any(m in title_low for m in ("page not found", "404", "sorry about that")):
            return {"status": "dead", "live_price": None, "http": http_code, "title": title[:60], "reason": "dead marker"}

        if info.get("ldHasOutOfStock") and not info.get("ldHasInStock") and not info.get("hasEnabledAtc"):
            return {"status": "dead", "live_price": None, "http": http_code, "title": title[:60], "reason": "schema OutOfStock"}

        if info.get("hasDisabledAtc") and not info.get("hasEnabledAtc"):
            return {"status": "dead", "live_price": None, "http": http_code, "title": title[:60], "reason": "disabled ATC"}

        if ("sold out" in body_low or "out of stock" in body_low) and not info.get("hasEnabledAtc") and not info.get("ldHasInStock"):
            return {"status": "dead", "live_price": None, "http": http_code, "title": title[:60], "reason": "OOS without ATC"}

        # Pick most reliable live price: JSON-LD InStock -> meta -> JSON-LD any -> DOM non-strikethrough
        live_price = None
        if info.get("ldInstock"):
            live_price = round(min(info["ldInstock"]), 2)
        elif info.get("metaPrice"):
            live_price = round(float(info["metaPrice"]), 2)
        elif info.get("ldAny"):
            live_price = round(min(info["ldAny"]), 2)
        elif info.get("domPrices"):
            live_price = round(min(info["domPrices"]), 2)

        if live_price is not None or info.get("hasEnabledAtc") or info.get("ldHasInStock"):
            return {"status": "live", "live_price": live_price, "http": http_code, "title": title[:60], "reason": "ok", "body_low": body_low}

        return {"status": "blocked", "live_price": None, "http": http_code, "title": title[:60], "reason": "no PDP signal"}
    except Exception as e:
        return {"status": "blocked", "live_price": None, "http": 0, "title": "", "reason": str(e)[:60]}


async def verify_rakuten_url_live(page, stealth_page, raw_url: str) -> dict:
    """Unwrap Rakuten murl= and inspect live availability & price (Camoufox+US proxy for Akamai hosts)."""
    qs = parse_qs(urlparse(raw_url).query)
    real_url = qs.get("murl", [raw_url])[0]
    host = urlparse(real_url).netloc.lower()
    use_stealth_first = stealth_page is not None and any(h in host for h in AKAMAI_FIRST_HOSTS)
    if use_stealth_first:
        return await _inspect_page_live(stealth_page, real_url)
    res = await _inspect_page_live(page, real_url)
    if res["status"] == "blocked" and stealth_page is not None:
        res = await _inspect_page_live(stealth_page, real_url)
    return res


def _interleave_rakuten_by_merchant(deals: list[dict]) -> list[dict]:
    """Sort each merchant's deals by discount desc, then round-robin so one blocked merchant can't starve others."""
    by_merchant: dict[str, list[dict]] = {}
    for d in deals:
        by_merchant.setdefault(d.get("store") or "other", []).append(d)
    for lst in by_merchant.values():
        lst.sort(key=lambda x: (x.get("discount_pct") or 0), reverse=True)
    buckets = list(by_merchant.values())
    out: list[dict] = []
    idx = 0
    while True:
        added = False
        for b in buckets:
            if idx < len(b):
                out.append(b[idx])
                added = True
        if not added:
            break
        idx += 1
    return out


async def _launch_camoufox_context(proxy_cfg: dict | None):
    """Launch Camoufox anti-detect Firefox (preferring virtual Xvfb display on Linux, with graceful fallback)."""
    from camoufox.async_api import AsyncCamoufox  # local import so main bot doesn't require camoufox

    base_kwargs: dict = {"os": "linux", "humanize": True}
    if proxy_cfg:
        base_kwargs["proxy"] = proxy_cfg
        base_kwargs["geoip"] = True

    for mode in (True, "virtual"):
        try:
            cm = AsyncCamoufox(headless=mode, **base_kwargs)
            cf_browser = await cm.__aenter__()
            logger.info("🦊 Camoufox запущен (headless=%r, os='linux', proxy=%s)", mode, bool(proxy_cfg))
            return cm, cf_browser
        except Exception as e:
            logger.warning("⚠️ Camoufox headless=%r не запустился (%s) — пробую fallback...", mode, str(e)[:90])
    return None, None


def _with_gap_tall_vid(url: str) -> str:
    """Ensure Gap / Old Navy PDP URL has vid=2 so the Tall fit tab opens by default."""
    try:
        u = urlparse(url)
        if "product.do" not in (u.path or "").lower():
            return url
        qs = parse_qs(u.query, keep_blank_values=True)
        qs["vid"] = ["2"]
        new_query = urlencode([(k, v) for k, vals in qs.items() for v in vals])
        return urlunparse((u.scheme, u.netloc, u.path, u.params, new_query, u.fragment))
    except Exception:
        return url


def _gapinc_style_key(url: str, promo_key: str) -> str:
    """Collapse Gap Inc. color variant URLs sharing the same 6-digit style ID (pid[:-3])."""
    try:
        qs = parse_qs(urlparse(url).query)
        pid = (qs.get("pid") or [""])[0].strip()
        if pid.isdigit() and len(pid) >= 7:
            return f"{promo_key}:{pid[:-3]}"
    except Exception:
        pass
    return bot_main.normalize_url_for_dedup(url)


EXTRACT_GAPINC_TALL_SIZES_JS = """
() => {
  const tallInput = document.querySelector("input#pdp_variant_TALL, input[id='pdp_variant_TALL']");
  const hasTall = !!tallInput;
  const tallChecked = !!(tallInput && tallInput.checked);

  const blackRe = /\\b(black|blk|noir|onyx|jet|caviar|blackout)\\b/i;

  // Detect currently selected color name
  let selectedColor = "";
  const checkedColorInp = document.querySelector("input[type='radio'][name*='color' i]:checked, input[type='radio'][aria-label*='color' i]:checked");
  if (checkedColorInp) {
    selectedColor = (checkedColorInp.getAttribute("aria-label") || checkedColorInp.value || "").trim();
  }
  if (!selectedColor) {
    const colorEl = document.querySelector("[data-testid*='swatch-label' i], [class*='swatch-label' i], [data-testid*='color-name' i], [class*='color-name' i]");
    if (colorEl) selectedColor = (colorEl.innerText || "").replace(/^color[:\\s]*/i, "").trim();
  }
  if (!selectedColor) {
    const bodyTxt = (document.body ? document.body.innerText : "") || "";
    const m = bodyTxt.match(/Color:\\s*([^\\n]{2,45})/i);
    if (m) selectedColor = m[1].trim();
  }
  const isBlack = blackRe.test(selectedColor);

  const parsePrice = (selector) => {
    const el = document.querySelector(selector);
    if (!el) return null;
    const m = (el.innerText || el.textContent || "").match(/\\$(\\d+(?:\\.\\d{1,2})?)/);
    return m ? parseFloat(m[1]) : null;
  };
  const salePrice = parsePrice('.current-sale-price, .fds__core-web-purchase-price, [data-testid="pdp-title-price-wrapper"]');
  const origPrice = parsePrice('.fds__pdp-price-purchase-strikethrough, [data-testid="pdp-markdown-title-price"]');

  const checkSize = (code) => {
    const inp = document.getElementById("pdp_buybox_dimension_" + code);
    if (!inp) return { exists: false, inStock: false };
    const aria = (inp.getAttribute("aria-label") || "").toLowerCase();
    const disabled = !!inp.disabled || inp.getAttribute("aria-disabled") === "true";
    const oosAria = aria.includes("out of stock") || aria.includes("unavailable") || aria.includes("sold out");
    const lbl = document.querySelector('label[for="pdp_buybox_dimension_' + code + '"]');
    const lblCls = lbl ? (lbl.className || "") : "";
    const lblDis = lbl ? (lbl.getAttribute("aria-disabled") === "true") : false;
    const lblOos = lblCls.includes("fds_selector__label--unavailable") || !!(lbl && lbl.querySelector('[data-testid="selector-swatch-slash"], .fds_selector__slash'));
    return {
      exists: true,
      inStock: !disabled && !oosAria && !lblDis && !lblOos,
    };
  };

  const bcEl = document.querySelector("nav[aria-label*='breadcrumb' i], [class*='breadcrumb' i], [data-testid*='breadcrumb' i]");
  const breadcrumb = bcEl ? (bcEl.innerText || "").replace(/\\s+/g, " ").trim() : "";
  const h1El = document.querySelector("h1");
  const h1 = h1El ? (h1El.innerText || "").replace(/\\s+/g, " ").trim() : "";

  return {
    hasTall,
    tallChecked,
    selectedColor,
    isBlack,
    salePrice,
    origPrice,
    breadcrumb,
    h1,
    m: checkSize("M"),
    l: checkSize("L"),
    finalUrl: location.href,
  };
}
"""


SELECT_GAPINC_BLACK_SWATCH_JS = """
() => {
  const blackRe = /\\b(black|blk|noir|onyx|jet|caviar|blackout)\\b/i;
  const candidates = document.querySelectorAll(
    "input[type='radio'][name*='color' i], input[type='radio'][aria-label], button[aria-label], label[aria-label], [class*='swatch' i] img[alt]"
  );
  for (const el of candidates) {
    const tag = el.tagName.toLowerCase();
    const lbl = (el.getAttribute("aria-label") || el.getAttribute("alt") || el.getAttribute("title") || "").trim();
    if (!lbl || !blackRe.test(lbl)) continue;
    // Skip size/fit inputs
    if (/^(?:size|fit)\\b/i.test(lbl) || (el.id && (el.id.startsWith("pdp_buybox_dimension_") || el.id.startsWith("pdp_variant_")))) continue;
    if (tag === "input" && el.id) {
      const pairLbl = document.querySelector('label[for="' + el.id + '"]');
      if (pairLbl) { pairLbl.click(); return lbl; }
    }
    const target = tag === "img" ? (el.closest("button, label, a") || el) : el;
    target.click();
    return lbl;
  }
  return "";
}
"""


async def verify_gapinc_tall_pdp(page, url: str) -> dict:
    """
    Open a Gap / Old Navy product page with vid=2 and verify that:
      1) Product title/breadcrumb is NOT pajamas/sleepwear/loungewear/jeans/chinos
         (allowing strong athletic h1 items like VintageSoft Joggers even if Gap's breadcrumb includes 'Lounge');
      2) If TALL_ONLY_BLACK is enabled, a Black colorway exists and is selected;
      3) Fit=Tall (#pdp_variant_TALL) actually exists on the PDP;
      4) Under Tall, M Tall and/or L Tall is actually present and in stock.
    """
    tall_url = _with_gap_tall_vid(url)
    try:
        resp = await page.goto(tall_url, wait_until="domcontentloaded", timeout=20000)
        if not resp or resp.status in (404, 410, 403, 429):
            return {"has_tall": False, "sizes": [], "url": tall_url, "reason": f"HTTP {resp.status if resp else 0}"}
        try:
            await page.wait_for_selector("input#pdp_variant_TALL, input[id^='pdp_buybox_dimension_']", timeout=8000)
        except Exception:
            pass
        await page.wait_for_timeout(1200)

        info = await page.evaluate(EXTRACT_GAPINC_TALL_SIZES_JS)
        h1_text = (info.get("h1") or "").strip()
        bc_text = (info.get("breadcrumb") or "").strip()
        if h1_text and bot_main.TALL_PANTS_EXCLUDE_RE.search(h1_text):
            return {"has_tall": False, "sizes": [], "url": tall_url, "reason": "excluded category (title)"}
        if bc_text:
            bc_re = (
                bot_main.TALL_BREADCRUMB_HARD_EXCLUDE_RE
                if (h1_text and bot_main.TALL_PANTS_ATHLETIC_STRONG_RE.search(h1_text))
                else bot_main.TALL_PANTS_EXCLUDE_RE
            )
            if bc_re.search(bc_text):
                return {"has_tall": False, "sizes": [], "url": tall_url, "reason": "excluded category (pajama/lounge/non-athletic)"}
        if not info.get("hasTall"):
            return {"has_tall": False, "sizes": [], "url": tall_url, "reason": "no Tall fit"}

        # If Black-only filter is active and current swatch isn't Black, switch to Black swatch on PDP
        if TALL_ONLY_BLACK and not info.get("isBlack"):
            clicked_lbl = await page.evaluate(SELECT_GAPINC_BLACK_SWATCH_JS)
            if not clicked_lbl:
                return {"has_tall": False, "sizes": [], "url": tall_url, "reason": "no Black colorway"}
            await page.wait_for_timeout(1400)
            info = await page.evaluate(EXTRACT_GAPINC_TALL_SIZES_JS)
            if not info.get("isBlack"):
                return {"has_tall": False, "sizes": [], "url": tall_url, "reason": "Black swatch not active"}
            if not info.get("hasTall"):
                return {"has_tall": False, "sizes": [], "url": tall_url, "reason": "no Tall fit in Black"}

        # If Tall wasn't pre-selected via vid=2 (or reset on color switch), click the Tall label and re-read sizes
        if not info.get("tallChecked"):
            try:
                tall_lbl = page.locator("label[for='pdp_variant_TALL']").first
                if await tall_lbl.count() > 0:
                    await tall_lbl.click(timeout=4000)
                    await page.wait_for_timeout(1400)
                    info = await page.evaluate(EXTRACT_GAPINC_TALL_SIZES_JS)
            except Exception:
                pass
            if not info.get("tallChecked"):
                return {"has_tall": False, "sizes": [], "url": tall_url, "reason": "Tall tab not selectable"}

        sizes: list[str] = []
        if info.get("m", {}).get("inStock"):
            sizes.append("M Tall")
        if info.get("l", {}).get("inStock"):
            sizes.append("L Tall")

        return {
            "has_tall": True,
            "sizes": sizes,
            "color": info.get("selectedColor") or "",
            "sale_price": info.get("salePrice"),
            "orig_price": info.get("origPrice"),
            "url": _with_gap_tall_vid(info.get("finalUrl") or tall_url),
            "reason": "ok" if sizes else "M/L Tall OOS",
        }
    except Exception as e:
        return {"has_tall": False, "sizes": [], "url": tall_url, "reason": str(e)[:60]}


async def scrape_store_cards(db_promos: dict[str, dict], tall_out: list[dict] | None = None) -> list[dict]:
    found_deals: list[dict] = []
    tall_raw: list[dict] = []
    store_samples: dict[str, str] = {}
    store_banner_promos: dict[str, dict] = {}
    proxy_cfg = parse_proxy_config(US_PROXY_URL)
    proxy_bytes = [0]

    def _on_proxy_resp(resp):
        try:
            cl = resp.headers.get("content-length")
            if cl and cl.isdigit():
                proxy_bytes[0] += int(cl)
            else:
                proxy_bytes[0] += 8192  # fallback avg chunked response size
        except Exception:
            pass

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1366, "height": 900},
            locale="en-US",
            timezone_id="America/New_York",
            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        await context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
        page = await context.new_page()

        # Stage 1A: Open US stores (free, no proxy) — track any 403/0-card targets for smart Camoufox proxy retry
        failed_free_targets = await _scan_target_list(page, TARGETS, db_promos, found_deals, store_samples, store_banner_promos)

        # Stage 1A-Tall: Personal Men's Tall athletic pants (Gap, Old Navy) -> DM only (0 MB proxy)
        if tall_out is not None and ADMIN_USER_ID > 0:
            await _scan_target_list(page, TALL_BROWSER_TARGETS, db_promos, tall_raw, store_samples, store_banner_promos, tag="[TALL] ")

        # Stage 1B: Smart Camoufox + US_PROXY_URL — ONLY priority official brands that failed Stage 1A
        proxy_ctx = None
        proxy_page = None
        proxy_queue: list[dict] = []
        seen_proxy_urls: set[str] = set()
        # Exact user priority order: 1) levis, 2) calvinklein, 3) joesnb, 4) puma, 5) tommyhilfiger
        for prio_prefix in ("levis", "calvinklein", "joesnb", "puma", "tommyhilfiger"):
            if prio_prefix not in PROXY_ALLOW_RETRY_PREFIXES:
                continue
            for t in failed_free_targets:
                if t.get("prefix") == prio_prefix and t["url"] not in seen_proxy_urls:
                    proxy_queue.append(t)
                    seen_proxy_urls.add(t["url"])
        # Priority #6: Any explicit PROXY_TARGETS (deduped by URL)
        for t in PROXY_TARGETS:
            if t["url"] not in seen_proxy_urls:
                proxy_queue.append(t)
                seen_proxy_urls.add(t["url"])

        if proxy_cfg and proxy_queue:
            async def _proxy_route_filter(route) -> None:
                req = route.request
                if req.resource_type in ("image", "media", "font"):
                    await route.abort()
                    return
                u_low = (req.url or "").lower()
                if any(dom in u_low for dom in PROXY_BLOCKED_DOMAINS):
                    await route.abort()
                    return
                await route.continue_()

            logger.info(
                "🛡️ Умный прокси (Camoufox + US_PROXY_URL): %d приоритетных целей (%s; лимит %.0f МБ, медиа/трекеры отключены)",
                len(proxy_queue),
                ", ".join(t["store"] for t in proxy_queue),
                PROXY_MAX_MB_PER_RUN,
            )
            cf_1b_cm = None
            try:
                try:
                    cf_1b_cm, cf_1b_browser = await _launch_camoufox_context(proxy_cfg)
                    if cf_1b_browser is not None:
                        proxy_page = await cf_1b_browser.new_page()
                        await proxy_page.route("**/*", _proxy_route_filter)
                        proxy_page.on("response", _on_proxy_resp)
                except Exception as cf_err:
                    logger.warning("⚠️ Camoufox для Stage 1B недоступен (%s) — fallback на Chromium.", str(cf_err)[:90])

                if proxy_page is None:
                    proxy_ctx = await browser.new_context(
                        proxy=proxy_cfg,
                        viewport={"width": 1366, "height": 900},
                        locale="en-US",
                        timezone_id="America/New_York",
                        extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
                        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    )
                    await proxy_ctx.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
                    await proxy_ctx.route("**/*", _proxy_route_filter)
                    proxy_ctx.on("response", _on_proxy_resp)
                    proxy_page = await proxy_ctx.new_page()

                if any(t.get("prefix") == "levis" for t in proxy_queue):
                    try:
                        await proxy_page.goto("https://www.levi.com/US/en_US/", wait_until="domcontentloaded", timeout=20000)
                        await proxy_page.wait_for_timeout(2500)
                    except Exception:
                        pass

                await _scan_target_list(
                    proxy_page,
                    proxy_queue,
                    db_promos,
                    found_deals,
                    store_samples,
                    store_banner_promos,
                    tag="[PROXY] ",
                    proxy_bytes=proxy_bytes,
                )
            finally:
                if cf_1b_cm is not None:
                    try:
                        await cf_1b_cm.__aexit__(None, None, None)
                    except Exception:
                        pass
                    proxy_page = None
        elif not proxy_cfg:
            logger.info("ℹ️ US_PROXY_URL не задан — прокси-режим отключён.")

        # Stage 2: CouponFollow + real cart verification (1 test item per open store)
        verified_by_store: dict[str, dict] = {}
        for promo_key, sample_url in store_samples.items():
            cfg = STORE_PROMO_CONFIG.get(promo_key)
            if not cfg:
                continue
            candidates: list[str] = []
            bp = store_banner_promos.get(promo_key)
            if bp and bp.get("code"):
                candidates.append(bp["code"])
            cf_codes = await fetch_couponfollow_codes(page, cfg["cf"])
            for c_code in cf_codes:
                if c_code not in candidates:
                    candidates.append(c_code)
            if not candidates:
                continue
            verified = await verify_promo_in_cart(page, sample_url, cfg["cart"], candidates[:3])
            if verified:
                verified_by_store[promo_key] = verified
                save_official_promo_to_db(promo_key, verified, source="verified_cart")

        # Stage 3: Rakuten Product Search -> verify live status, stock & real price via Camoufox + US_PROXY_URL before posting
        if bot_main.RAKUTEN_VERIFY_IN_GH and os.getenv("RAKUTEN_CLIENT_ID") and os.getenv("RAKUTEN_CLIENT_SECRET") and os.getenv("RAKUTEN_SID"):
            cf_cm = None
            cf_browser = None
            stealth_page = None
            try:
                now_utc = datetime.now(timezone.utc)
                rot_page = ((now_utc.timetuple().tm_yday * 5 + now_utc.hour * 3 + now_utc.minute // 10) % 16) + 1
                for kw in getattr(bot_main, "RAKUTEN_BRAND_KEYWORDS", ()):
                    bot_main.RAKUTEN_PAGE_CURSOR[kw] = rot_page
                logger.info("🔎 Rakuten Live Verify: стартую со страницы %d", rot_page)
                rakuten_raw = await bot_main.scan_rakuten_api(include_products=True)

                def _select_fresh_candidates(raw_items: list[dict]) -> tuple[list[dict], int, int]:
                    scored: list[tuple[int, dict]] = []
                    sniper_skip = dup_skip = 0
                    for rd in raw_items:
                        flag = f"🇺🇸 [США / US] • {rd['store']}"
                        ev = bot_main.evaluate_resale_deal(
                            title=rd["title"],
                            brand=rd.get("brand"),
                            price_str=rd["price"],
                            orig_price_str=rd.get("orig_price"),
                            discount_pct=rd.get("discount_pct"),
                            flag=flag,
                            sizes=rd.get("sizes"),
                            url=rd["url"],
                            store=rd["store"],
                        )
                        if not ev["ok"]:
                            sniper_skip += 1
                            continue
                        scored.append((ev["score"], rd))
                    scored.sort(key=lambda t: t[0], reverse=True)
                    ordered = _interleave_rakuten_by_merchant([rd for _, rd in scored])
                    fresh: list[dict] = []
                    for rd in ordered:
                        already, _ = is_already_posted(rd["deal_id"], rd["title"], rd["brand"], rd["url"], rd["price"])
                        if already:
                            dup_skip += 1
                            continue
                        fresh.append(rd)
                        if len(fresh) >= 30:
                            break
                    return fresh, sniper_skip, dup_skip

                rakuten_candidates, sn_skip, dp_skip = _select_fresh_candidates(rakuten_raw)
                # If the first page slice was already exhausted, try one deeper page slice
                if len(rakuten_candidates) < 6:
                    alt_page = (rot_page % 16) + 3
                    for kw in getattr(bot_main, "RAKUTEN_BRAND_KEYWORDS", ()):
                        bot_main.RAKUTEN_PAGE_CURSOR[kw] = alt_page
                    logger.info(
                        "🔎 На странице %d мало новых кандидатов (%d; снайпер=%d, дубли=%d) — добираю со стр. %d",
                        rot_page, len(rakuten_candidates), sn_skip, dp_skip, alt_page,
                    )
                    more_raw = await bot_main.scan_rakuten_api(include_products=True)
                    seen_cids = {c["deal_id"] for c in rakuten_candidates}
                    more_fresh, _, _ = _select_fresh_candidates([x for x in more_raw if x["deal_id"] not in seen_cids])
                    rakuten_candidates.extend(more_fresh)

                logger.info(
                    "🔎 Rakuten кандидатов к проверке: %d (из %d в фиде; отфильтровано Resale=%d, уже в БД=%d)",
                    len(rakuten_candidates), len(rakuten_raw), sn_skip, dp_skip,
                )

                # Launch Camoufox anti-detect browser only when we actually have candidates to verify
                if rakuten_candidates:
                    try:
                        cf_cm, cf_browser = await _launch_camoufox_context(proxy_cfg)
                        if cf_browser is not None:
                            stealth_page = await cf_browser.new_page()
                            if proxy_cfg:
                                stealth_page.on("response", _on_proxy_resp)
                    except Exception as cf_err:
                        logger.warning("⚠️ Camoufox недоступен (%s) — использую стандартный Playwright.", str(cf_err)[:90])
                        stealth_page = proxy_page

                checked = live_cnt = dead_cnt = mismatch_cnt = blocked_cnt = skipped_host_cnt = 0
                blocked_hosts: Counter[str] = Counter()
                host_stats: dict[str, Counter[str]] = {}
                for rd in rakuten_candidates:
                    if checked >= 20:
                        break
                    if proxy_cfg and (proxy_bytes[0] / (1024 * 1024)) >= PROXY_MAX_MB_PER_RUN:
                        logger.info("🛑 Достигнут лимит трафика прокси (%.1f МБ) — останавливаю проверку Rakuten.", PROXY_MAX_MB_PER_RUN)
                        break
                    murl_list = parse_qs(urlparse(rd["url"]).query).get("murl")
                    target_host = urlparse(murl_list[0]).netloc.lower() if murl_list else urlparse(rd["url"]).netloc.lower()
                    if target_host and blocked_hosts[target_host] >= 2:
                        skipped_host_cnt += 1
                        continue
                    flag = f"🇺🇸 [США / US] • {rd['store']}"

                    checked += 1
                    res = await verify_rakuten_url_live(page, stealth_page, rd["url"])
                    st = res["status"]
                    hs = host_stats.setdefault(target_host or "unknown", Counter())

                    if st == "live":
                        feed_val = float(rd["price"].replace("$", ""))
                        orig_val = float(rd["orig_price"].replace("$", "")) if rd.get("orig_price") else None
                        live_p = res.get("live_price")
                        final_val = feed_val
                        final_disc = rd.get("discount_pct")
                        suspicious = (final_disc or 0) >= 70 or feed_val <= 10.0 or len(rd.get("sizes") or []) <= 1

                        # Require price confirmation when feed price looks suspiciously low
                        if live_p is None and suspicious:
                            body_low = res.get("body_low") or ""
                            feed_tokens = {f"${feed_val:.2f}", f"${int(feed_val)}" if feed_val.is_integer() else f"${feed_val:.2f}"}
                            if not any(tok in body_low for tok in feed_tokens):
                                mismatch_cnt += 1
                                hs["mismatch"] += 1
                                logger.info(
                                    "💸 Rakuten [%s] цена %s не подтвердилась на странице (%s): %s",
                                    target_host, rd["price"], res.get("title", "")[:35], rd["title"][:50],
                                )
                                continue

                        if live_p is not None and abs(live_p - feed_val) > 0.50:
                            if live_p > feed_val:
                                final_val = live_p
                                if orig_val and orig_val > final_val:
                                    final_disc = int(round((orig_val - final_val) / orig_val * 100))
                                else:
                                    final_disc = 0
                                ok_live, _ = bot_main.evaluate_sniper_deal(rd["title"], f"${final_val:.2f}", final_disc or None, flag)
                                if not ok_live or (orig_val and final_disc < bot_main.MIN_DISCOUNT_PCT):
                                    mismatch_cnt += 1
                                    hs["mismatch"] += 1
                                    logger.info(
                                        "💸 Rakuten [%s] цена устарела: фид %s -> сайт $%.2f (-%s%%) — пропущен: %s",
                                        target_host, rd["price"], live_p, final_disc, rd["title"][:50],
                                    )
                                    try:
                                        supabase.table("posted_deals").upsert(
                                            {
                                                "deal_id": rd["deal_id"],
                                                "title": f"[DEAD] {rd['title'][:120]}",
                                                "brand": rd["brand"],
                                                "created_at": datetime.now(timezone.utc).isoformat(),
                                            },
                                            on_conflict="deal_id",
                                        ).execute()
                                    except Exception:
                                        pass
                                    continue
                                logger.info(
                                    "🔄 Rakuten [%s] скорректирована цена по сайту: %s -> $%.2f (-%s%%)",
                                    target_host, rd["price"], final_val, final_disc,
                                )

                        live_cnt += 1
                        hs["live"] += 1
                        price_str = f"${final_val:.2f}"
                        found_deals.append({
                            "deal_id": rd["deal_id"],
                            "store": rd["store"],
                            "promo_key": "rakuten",
                            "brand": rd["brand"],
                            "title": rd["title"],
                            "price": price_str,
                            "cur_val": final_val,
                            "orig_val": orig_val,
                            "final_price": None,
                            "eval_price": price_str,
                            "orig_price": rd.get("orig_price"),
                            "discount_pct": final_disc,
                            "promo": None,
                            "sizes": rd.get("sizes") or [],
                            "verified_live": True,
                            "url": rd["url"],
                            "image_url": rd.get("image_url"),
                        })
                    elif st == "dead":
                        dead_cnt += 1
                        hs["dead"] += 1
                        logger.info("❌ Rakuten [%s] мёртвый (%s): %s", target_host, res.get("reason"), rd["title"][:50])
                        try:
                            supabase.table("posted_deals").upsert(
                                {
                                    "deal_id": rd["deal_id"],
                                    "title": f"[DEAD] {rd['title'][:120]}",
                                    "brand": rd["brand"],
                                    "created_at": datetime.now(timezone.utc).isoformat(),
                                },
                                on_conflict="deal_id",
                            ).execute()
                        except Exception:
                            pass
                    else:
                        blocked_cnt += 1
                        hs["blocked"] += 1
                        if target_host:
                            blocked_hosts[target_host] += 1
                        logger.info("⛔ Rakuten [%s] блок (%s, HTTP %s): %s", target_host, res.get("reason"), res.get("http"), rd["title"][:45])

                logger.info(
                    "🔎 Rakuten Live Verify: всего в фиде %d | проверено %d (пропущено по блок-хостам: %d) -> ✅ живых: %d | 💸 не та цена: %d | ❌ мёртвых (404/OOS): %d | ⛔ 403/блок: %d",
                    len(rakuten_raw), checked, skipped_host_cnt, live_cnt, mismatch_cnt, dead_cnt, blocked_cnt,
                )
                for h_name, h_cnt in host_stats.items():
                    logger.info("   • %s: %s", h_name, dict(h_cnt))
            except Exception as e:
                logger.warning("⚠️ Rakuten Live Verify ошибка: %s", e)
            finally:
                if cf_cm is not None:
                    try:
                        await cf_cm.__aexit__(None, None, None)
                    except Exception:
                        pass
        elif os.getenv("RAKUTEN_CLIENT_ID") and os.getenv("RAKUTEN_CLIENT_SECRET") and os.getenv("RAKUTEN_SID"):
            logger.info("ℹ️ Rakuten Live Verify отключён (RAKUTEN_VERIFY_IN_GH=0) — трафик прокси используется только для официальных US-брендов.")

        if proxy_ctx is not None:
            await proxy_ctx.close()
        if proxy_cfg and proxy_bytes[0] > 0:
            mb = proxy_bytes[0] / (1024 * 1024)
            est_months = (5120.0 / (mb * 120.0)) if mb > 0.05 else 99.0
            logger.info(
                "📊 Расход прокси за прогон: ~%.2f МБ (при 4 запусках/день 5 ГБ хватит примерно на ~%.1f мес.)",
                mb,
                est_months,
            )

        # Stage 1D: Verify real Fit=Tall + in-stock M Tall / L Tall on Gap / Old Navy PDPs
        if tall_out is not None and tall_raw:
            eligible_tall: list[dict] = []
            for d in tall_raw:
                vp = verified_by_store.get(d.get("promo_key", ""))
                if vp:
                    d["promo"] = vp
                    final_val = round(d["cur_val"] * (1.0 - vp["pct"] / 100.0), 2)
                    d["final_price"] = f"${final_val:.2f}"
                    d["eval_price"] = d["final_price"]
                    if d.get("orig_val") and d["orig_val"] > final_val:
                        d["discount_pct"] = int(round((d["orig_val"] - final_val) / d["orig_val"] * 100))
                    elif not d.get("discount_pct") or vp["pct"] > d["discount_pct"]:
                        d["discount_pct"] = vp["pct"]
                eff_usd = float((d.get("eval_price") or d.get("price") or "$999").replace("$", ""))
                if eff_usd > TALL_MAX_PRICE_USD:
                    continue
                if not bot_main.is_tall_athletic_pants(d.get("title") or "", d.get("url") or ""):
                    continue
                d["eff_usd"] = eff_usd
                eligible_tall.append(d)

            # Prefer Black-looking cards and lowest price before collapsing color variants by 6-digit style ID
            eligible_tall.sort(
                key=lambda x: (
                    0 if bot_main.is_tall_black_color(title=x.get("title") or "", url=x.get("url") or "", only_black=True) else 1,
                    float(x.get("eff_usd") or 999),
                )
            )
            tall_candidates: list[dict] = []
            seen_tall_styles: set[str] = set()
            for d in eligible_tall:
                style_key = _gapinc_style_key(d.get("url") or "", d.get("promo_key", ""))
                if not style_key or style_key in seen_tall_styles:
                    continue
                seen_tall_styles.add(style_key)
                tall_candidates.append(d)

            tall_candidates.sort(key=lambda x: float(x.get("eff_usd") or 999))
            checked_tall = 0
            rejected_tall = 0
            for d in tall_candidates[:22]:
                if len(tall_out) >= 10:
                    break
                checked_tall += 1
                vres = await verify_gapinc_tall_pdp(page, d["url"])
                if vres.get("has_tall") and vres.get("sizes"):
                    # Re-price using active Black colorway price from PDP (swatch switch can change price)
                    pdp_sale = vres.get("sale_price")
                    if pdp_sale is not None:
                        try:
                            pdp_sale_f = float(pdp_sale)
                        except (TypeError, ValueError):
                            pdp_sale_f = 0.0
                        if pdp_sale_f > 3.0:
                            d["cur_val"] = pdp_sale_f
                            d["price"] = f"${pdp_sale_f:.2f}"
                            vp = verified_by_store.get(d.get("promo_key", ""))
                            if vp:
                                d["promo"] = vp
                                final_val = round(pdp_sale_f * (1.0 - vp["pct"] / 100.0), 2)
                                d["final_price"] = f"${final_val:.2f}"
                                d["eval_price"] = d["final_price"]
                                d["eff_usd"] = final_val
                            else:
                                d["final_price"] = None
                                d["eval_price"] = d["price"]
                                d["eff_usd"] = pdp_sale_f
                            if d.get("orig_val") and d["orig_val"] > d["eff_usd"]:
                                d["discount_pct"] = int(round((d["orig_val"] - d["eff_usd"]) / d["orig_val"] * 100))
                            if d["eff_usd"] > TALL_MAX_PRICE_USD:
                                rejected_tall += 1
                                logger.info(
                                    "⏭️ [TALL] %s пропущен (black colorway > $%d: $%.2f): %s",
                                    d.get("store"),
                                    int(TALL_MAX_PRICE_USD),
                                    d["eff_usd"],
                                    (d.get("title") or "")[:55],
                                )
                                continue
                    pdp_orig = vres.get("orig_price")
                    if pdp_orig is not None:
                        try:
                            pdp_orig_f = float(pdp_orig)
                        except (TypeError, ValueError):
                            pdp_orig_f = 0.0
                        if pdp_orig_f > float(d.get("cur_val") or 0):
                            d["orig_val"] = pdp_orig_f
                            d["orig_price"] = f"${pdp_orig_f:.2f}"
                            if pdp_orig_f > float(d.get("eff_usd") or 0):
                                d["discount_pct"] = int(round((pdp_orig_f - float(d["eff_usd"])) / pdp_orig_f * 100))

                    d["confirmed_sizes"] = vres["sizes"]
                    d["url"] = vres["url"]
                    tall_out.append(d)
                else:
                    rejected_tall += 1
                    logger.info(
                        "⏭️ [TALL] %s пропущен (%s): %s",
                        d.get("store"),
                        vres.get("reason") or "no M/L Tall",
                        (d.get("title") or "")[:55],
                    )
            logger.info(
                "📏 Tall PDP Verify (Gap/Old Navy): кандидатов %d (уник. стилей) | проверено %d -> ✅ M/L Tall в наличии: %d | ❌ отсеяно: %d",
                len(tall_candidates),
                checked_tall,
                len(tall_out),
                rejected_tall,
            )

        await browser.close()

    # Apply cart-verified promos & filter by MIN_DISCOUNT_PCT
    final_deals: list[dict] = []
    for d in found_deals:
        vp = verified_by_store.get(d.get("promo_key", ""))
        if vp:
            d["promo"] = vp
            final_val = round(d["cur_val"] * (1.0 - vp["pct"] / 100.0), 2)
            d["final_price"] = f"${final_val:.2f}"
            d["eval_price"] = d["final_price"]
            if d.get("orig_val") and d["orig_val"] > final_val:
                d["discount_pct"] = int(round((d["orig_val"] - final_val) / d["orig_val"] * 100))
            elif not d.get("discount_pct") or vp["pct"] > d["discount_pct"]:
                d["discount_pct"] = vp["pct"]
        if d.get("discount_pct") is not None and d["discount_pct"] < bot_main.MIN_DISCOUNT_PCT:
            continue
        final_deals.append(d)

    return final_deals


def is_tall_browser_seen(deal_key: str, eff_usd: float) -> bool:
    try:
        since_iso = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
        rows = (
            supabase.table("personal_tall_deals")
            .select("price_usd")
            .eq("deal_key", deal_key)
            .gte("created_at", since_iso)
            .limit(1)
            .execute()
            .data
            or []
        )
        if rows:
            prev_db = float(rows[0].get("price_usd") or 0)
            if prev_db > 0 and (eff_usd <= prev_db - 3.0 or eff_usd <= prev_db * 0.90):
                return False
            return True
    except Exception:
        pass
    return False


def mark_tall_browser_seen(deal_key: str, brand: str, title: str, url: str, eff_usd: float) -> None:
    try:
        supabase.table("personal_tall_deals").upsert(
            {
                "deal_key": deal_key,
                "brand": brand,
                "title": title[:160],
                "url": url,
                "price_usd": eff_usd,
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="deal_key",
        ).execute()
    except Exception:
        pass


def save_posted_deal_sync(d: dict, disc: int | None) -> int | None:
    """Upsert into posted_deals preserving image_url/orig_price/price across both TEXT and legacy NUMERIC price columns."""
    price_str = d.get("eval_price") or d.get("price")
    now_iso = datetime.now(timezone.utc).isoformat()
    base_payload = {
        "deal_id": d["deal_id"],
        "title": d["title"],
        "brand": d["brand"],
        "url": d["url"],
        "discount_pct": disc,
        "created_at": now_iso,
    }
    attempts = (
        {**base_payload, "image_url": d.get("image_url"), "price": price_str, "orig_price": d.get("orig_price")},
        {**base_payload, "image_url": d.get("image_url"), "price": bot_main._extract_numeric_price(price_str), "orig_price": d.get("orig_price")},
        base_payload,
        {"deal_id": d["deal_id"], "title": d["title"], "brand": d["brand"], "created_at": now_iso},
    )
    last_err: Exception | None = None
    for payload in attempts:
        try:
            ins = supabase.table("posted_deals").upsert(payload, on_conflict="deal_id").execute()
            if ins.data:
                return ins.data[0].get("id")
            return None
        except Exception as e:
            last_err = e
    if last_err:
        logger.warning("DB upsert warning: %s", last_err)
    return None


async def run() -> None:
    async with aiohttp.ClientSession() as session:
        await fetch_rates(session)
        bot_username = await get_bot_username(session)
        db_promos = load_active_promos_from_db()
        tall_deals: list[dict] = []
        deals = await scrape_store_cards(db_promos, tall_out=tall_deals)
        # Score and rank strictly by UA Resale Score DESC
        scored_deals: list[tuple[int, dict, dict]] = []
        for d in deals:
            if bot_main.is_non_us_deal(d.get("title") or "", d.get("url") or ""):
                continue
            flag = f"🇺🇸 [США / US] • {d['store']}"
            ev = bot_main.evaluate_resale_deal(
                title=d["title"],
                brand=d.get("brand"),
                price_str=d["eval_price"],
                orig_price_str=d.get("orig_price"),
                discount_pct=d.get("discount_pct"),
                flag=flag,
                sizes=d.get("sizes"),
                url=d["url"],
                store=d["store"],
            )
            if ev["ok"]:
                scored_deals.append((ev["score"], d, ev))
        scored_deals.sort(key=lambda t: (t[0], t[1].get("discount_pct") or 0), reverse=True)

        posted = 0
        store_posted: Counter[str] = Counter()
        brand_posted: Counter[str] = Counter()
        for _score, d, resale in scored_deals:
            if posted >= BROWSER_MAX_TOTAL:
                break
            st_key = (d.get("store") or "").lower()
            br_key = (d.get("brand") or "").lower()
            if store_posted[st_key] >= BROWSER_MAX_PER_STORE or brand_posted[br_key] >= BROWSER_MAX_PER_BRAND:
                continue
            flag = f"🇺🇸 [США / US] • {d['store']}"
            disc = d.get("discount_pct")
            already, prev_price = is_already_posted(d["deal_id"], d["title"], d["brand"], d["url"], d["eval_price"])
            if already:
                continue

            eff_usd = bot_main.price_to_usd(d["eval_price"])
            landed = resale.get("landed") or (bot_main.estimate_ua_landed_cost(eff_usd, resale["category"], d["title"]) if eff_usd else None)
            ua_market = await bot_main.lookup_ua_market_price(
                d["brand"], d["title"], d["url"], landed_uah=landed["landed_uah"] if landed else None
            )
            if ua_market and landed and ua_market.get("samples", 0) >= 2:
                prof_usd = float(ua_market.get("profit_usd") or 0)
                mult = float(ua_market.get("mult") or 0)
                if prof_usd < 8.0 and mult < 1.35:
                    logger.info("📉 Пропущен [%s] (слабая маржа в UA: +$%.0f, x%.2f): %s", d["store"], prof_usd, mult, d["title"][:55])
                    continue

            d["image_url"] = await _verify_scene7_image_url(session, d.get("image_url"))
            row_id = save_posted_deal_sync(d, disc)

            price_multi = bot_main.format_price_multi(d["price"])
            orig_part = f" (было {html.escape(d['orig_price'])})" if d.get("orig_price") else ""
            badges_line = f"{' • '.join(resale['badges'])}\n" if resale.get("badges") else ""
            score_tag = f" | ⭐ {resale['score']}/100" if resale.get("score") else ""
            disc_badge = f"🔥 <b>Скидка -{disc}%</b>{score_tag}\n" if (disc and disc > 0) else f"⚡ <b>Resale Score: {resale['score']}/100</b>\n"
            drop_note = f"📉 <b>ЦЕНА СТАЛА ЕЩЁ НИЖЕ (было {html.escape(prev_price)})!</b>\n" if prev_price else ""

            promo_block = ""
            p = d.get("promo")
            if p:
                perks = []
                if p.get("pct"):
                    perks.append(f"-{p['pct']}%")
                if p.get("free_shipping"):
                    perks.append("🚚 Бесплатная доставка по США")
                if p.get("verified_in_cart"):
                    perks.append("✅ проверено в корзине")
                perks_str = f" ({', '.join(perks)})" if perks else ""

                if p.get("code"):
                    promo_block = f"\n🎟 <b>Промокод:</b> <code>{html.escape(p['code'])}</code>{perks_str}"
                    if d.get("final_price") and p.get("pct"):
                        final_multi = bot_main.format_price_multi(d["final_price"])
                        promo_block += f"\n💰 <b>Итого с промокодом:</b> {html.escape(final_multi)}"
                elif p.get("auto_cart") and p.get("pct") and d.get("final_price"):
                    final_multi = bot_main.format_price_multi(d["final_price"])
                    fs_note = " + 🚚 Бесплатная доставка по США" if p.get("free_shipping") else ""
                    promo_block = (
                        f"\n🏷 <b>Доп. скидка в корзине:</b> -{p['pct']}%{fs_note}"
                        f"\n💰 <b>Итого в корзине:</b> {html.escape(final_multi)}"
                    )

            econ_block = bot_main.format_resale_economics_block(eff_usd, resale["category"], d["title"], resale_eval=resale, ua_market=ua_market)
            sizes_block = f"\n{bot_main.format_sizes_block(d['sizes'])}" if d.get("sizes") else ""
            live_note = "\n✅ <i>Проверено на сайте — цена и наличие актуальны</i>" if d.get("verified_live") else ""

            post_text = (
                f"{drop_note}"
                f"{badges_line}"
                f"{disc_badge}"
                f"<b>DROP SIGNAL | {bot_main.brand_to_hashtag(d['brand'])}</b>\n"
                f"{html.escape(flag)}\n\n"
                f"<b>{html.escape(d['title'])}</b>\n"
                f"💳 <b>Цена США:</b> {html.escape(price_multi)}{orig_part}"
                f"{promo_block}"
                f"{econ_block}"
                f"{sizes_block}"
                f"{live_note}"
            )
            first_row = [{"text": "🛒 Купить (1 клик)", "url": d["url"]}]
            if bot_username and row_id:
                first_row.append({"text": "➕ Отслеживать", "url": f"https://t.me/{bot_username}?start=track_{row_id}"})
            buttons = [first_row]
            ua_row = bot_main.build_ua_check_buttons_raw(d["brand"], d["title"], d["url"])
            if ua_row:
                buttons.append(ua_row)
            kb = {"inline_keyboard": buttons}

            if await send_telegram_deal(session, post_text, d.get("image_url"), kb, silent=bot_main.is_quiet_hours()):
                logger.info("✅ Опубликовано [%s] (score=%d): %s (%s, -%s%%)", d["store"], resale["score"], d["title"][:55], d["eval_price"], disc or "?")
                posted += 1
                store_posted[st_key] += 1
                brand_posted[br_key] += 1
                await asyncio.sleep(3.2)

        # Send personal Tall athletic pants (Gap / Old Navy, PDP-verified M Tall / L Tall) directly to ADMIN_USER_ID DM
        tall_sent = 0
        if ADMIN_USER_ID > 0 and tall_deals:
            tall_deals.sort(
                key=lambda x: (
                    0 if "M Tall" in (x.get("confirmed_sizes") or []) else 1,
                    float(x.get("eff_usd") or 999),
                )
            )
            seen_tall_urls: set[str] = set()
            for td in tall_deals:
                if tall_sent >= 8:
                    break
                confirmed_sizes = td.get("confirmed_sizes") or []
                if not confirmed_sizes:
                    continue
                norm_u = bot_main.normalize_url_for_dedup(td.get("url") or "")
                if not norm_u or norm_u in seen_tall_urls:
                    continue
                seen_tall_urls.add(norm_u)
                dkey = f"tall:{td['promo_key']}:{norm_u}"
                eff_usd = float(td["eff_usd"])
                if is_tall_browser_seen(dkey, eff_usd):
                    continue
                p = td.get("promo")
                eff_str = td.get("eval_price") or td.get("price")
                base_str = td.get("price")
                if p and td.get("final_price") and p.get("pct"):
                    if p.get("code"):
                        price_block = (
                            f"💵 <b>На сайте:</b> <s>{html.escape(base_str)}</s>\n"
                            f"🎟 <b>С кодом <code>{html.escape(p['code'])}</code> (-{p['pct']}%):</b> "
                            f"<b>{html.escape(bot_main.format_price_multi(eff_str))}</b>"
                        )
                    else:
                        price_block = (
                            f"💵 <b>На сайте:</b> <s>{html.escape(base_str)}</s>\n"
                            f"🏷 <b>В корзине (-{p['pct']}%):</b> "
                            f"<b>{html.escape(bot_main.format_price_multi(eff_str))}</b>"
                        )
                else:
                    price_block = f"💵 <b>Цена:</b> <b>{html.escape(bot_main.format_price_multi(eff_str))}</b>"
                if td.get("orig_price"):
                    disc_t = td.get("discount_pct")
                    disc_s = f", <b>-{disc_t}%</b>" if disc_t else ""
                    price_block += f" (было <s>{html.escape(td['orig_price'])}</s>{disc_s})"

                has_m_tall = "M Tall" in confirmed_sizes
                header = (
                    "🔥 <b>M TALL В НАЛИЧИИ — СПОРТИВНЫЕ ШТАНЫ</b>"
                    if has_m_tall
                    else "📏 <b>L TALL В НАЛИЧИИ — СПОРТИВНЫЕ ШТАНЫ</b>"
                )
                sizes_str = ", ".join(confirmed_sizes)
                dm_text = (
                    f"{header}\n\n"
                    f"🏷 <b>{html.escape(td['brand'])}</b> — {html.escape(td['title'])}\n"
                    f"🏪 <b>Магазин:</b> {html.escape(td['store'])}\n"
                    f"{price_block}\n"
                    f"✅ <b>В наличии:</b> {html.escape(sizes_str)}"
                )
                dm_kb = {
                    "inline_keyboard": [
                        [{"text": "🛒 Открыть на сайте (Tall)", "url": td["url"]}],
                        [{"text": "➕ Отслеживать (M Tall, L Tall)", "callback_data": "tall_track"}],
                    ]
                }
                if await send_telegram_deal(session, dm_text, td.get("image_url"), dm_kb, silent=bot_main.is_quiet_hours(), chat_id=ADMIN_USER_ID):
                    mark_tall_browser_seen(dkey, td["brand"], td["title"], td["url"], eff_usd)
                    tall_sent += 1
                    await asyncio.sleep(1.0)
            logger.info("📏 Tall Browser Radar (Gap/Old Navy): найдено %d до $%.0f, отправлено в ЛС %d", len(tall_deals), TALL_MAX_PRICE_USD, tall_sent)

        logger.info("🏁 Готово: найдено %d кандидатов, опубликовано %d", len(deals), posted)


if __name__ == "__main__":
    asyncio.run(run())
