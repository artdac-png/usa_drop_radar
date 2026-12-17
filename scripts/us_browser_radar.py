"""
GitHub Actions US Browser Radar (Playwright Chromium on US runners, 0% load on Oracle Cloud).
Scans JS-rendered US Sale catalogs (Puma US, Gap Factory, Gap, Foot Locker),
auto-detects site-wide & card-level extra promo codes/discounts, computes final prices,
applies the same brand + category sniper + 7-day dedup rules, and posts top deals to Telegram.
"""
import asyncio
import html
import logging
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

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
BROWSER_MAX_PER_STORE = int(os.getenv("BROWSER_MAX_PER_STORE", "8"))
BROWSER_MAX_PER_BRAND = int(os.getenv("BROWSER_MAX_PER_BRAND", "10"))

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


TARGETS = [
    {
        "store": "Puma.com",
        "prefix": "puma",
        "brand_prefix": "PUMA",
        "promo_key": "puma",
        "url": "https://us.puma.com/us/en/sale/all-sale?sort=price-low-to-high",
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
    {
        "store": "Puma.com",
        "prefix": "puma",
        "brand_prefix": "PUMA",
        "promo_key": "puma",
        "url": "https://us.puma.com/us/en/men/sale?sort=price-low-to-high",
        "wait_selector": "[data-test-id='product-list-item'], li[data-test-id]",
    },
    {
        "store": "GapFactory.com",
        "prefix": "gapfactory",
        "brand_prefix": "Gap Factory",
        "promo_key": "gapfactory",
        "url": "https://www.gapfactory.com/browse/category.do?cid=1092772",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "GapFactory.com",
        "prefix": "gapfactory",
        "brand_prefix": "Gap Factory",
        "promo_key": "gapfactory",
        "url": "https://www.gapfactory.com/browse/category.do?cid=1092771",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "Gap.com",
        "prefix": "gap",
        "brand_prefix": "Gap",
        "promo_key": "gap",
        "url": "https://www.gap.com/browse/category.do?cid=65179",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "Gap.com",
        "prefix": "gap",
        "brand_prefix": "Gap",
        "promo_key": "gap",
        "url": "https://www.gap.com/browse/category.do?cid=65289",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "OldNavy.com",
        "prefix": "oldnavy",
        "brand_prefix": "Old Navy",
        "promo_key": "oldnavy",
        "url": "https://oldnavy.gap.com/browse/category.do?cid=96964",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "OldNavy.com",
        "prefix": "oldnavy",
        "brand_prefix": "Old Navy",
        "promo_key": "oldnavy",
        "url": "https://oldnavy.gap.com/browse/category.do?cid=97035",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "FootLocker.com",
        "prefix": "footlocker",
        "brand_prefix": None,
        "promo_key": "footlocker",
        "url": "https://www.footlocker.com/category/sale.html?sort=price-asc",
        "wait_selector": ".ProductCard, [class*='ProductCard'], article, a[href*='/product/']",
    },
]

# Protected US outlets scanned via US_PROXY_URL (images/fonts/media aborted to save proxy GBs)
PROXY_MAX_MB_PER_RUN = float(os.getenv("PROXY_MAX_MB_PER_RUN", "25"))
PROXY_TARGETS: list[dict] = [
    {
        "store": "JoesNewBalanceOutlet",
        "prefix": "joesnb",
        "brand_prefix": "New Balance",
        "promo_key": "new balance",
        "url": "https://www.joesnewbalanceoutlet.com/men/shoes/?srule=price-low-to-high",
        "wait_selector": ".product-tile, [class*='product-tile'], a[href*='/pd/']",
    },
    {
        "store": "JoesNewBalanceOutlet",
        "prefix": "joesnb",
        "brand_prefix": "New Balance",
        "promo_key": "new balance",
        "url": "https://www.joesnewbalanceoutlet.com/women/shoes/?srule=price-low-to-high",
        "wait_selector": ".product-tile, [class*='product-tile'], a[href*='/pd/']",
    },
    {
        "store": "Sierra.com",
        "prefix": "sierra",
        "brand_prefix": None,
        "promo_key": "sierra",
        "url": "https://www.sierra.com/clearance~1/shoes~d~4/",
        "wait_selector": ".productThumbnailContainer, .productCard, a[href*='~p~']",
    },
    {
        "store": "Sierra.com",
        "prefix": "sierra",
        "brand_prefix": None,
        "promo_key": "sierra",
        "url": "https://www.sierra.com/clearance~1/clothing~d~5/",
        "wait_selector": ".productThumbnailContainer, .productCard, a[href*='~p~']",
    },
    {
        "store": "SteepAndCheap",
        "prefix": "steepandcheap",
        "brand_prefix": None,
        "promo_key": "steepandcheap",
        "url": "https://www.steepandcheap.com/mens-footwear?sort=%2Bprice",
        "wait_selector": "[data-id*='product'], [data-testid*='product'], .product-listing, article",
    },
    {
        "store": "SteepAndCheap",
        "prefix": "steepandcheap",
        "brand_prefix": None,
        "promo_key": "steepandcheap",
        "url": "https://www.steepandcheap.com/mens-jackets?sort=%2Bprice",
        "wait_selector": "[data-id*='product'], [data-testid*='product'], .product-listing, article",
    },
    {
        "store": "SteepAndCheap",
        "prefix": "steepandcheap",
        "brand_prefix": None,
        "promo_key": "steepandcheap",
        "url": "https://www.steepandcheap.com/womens-footwear?sort=%2Bprice",
        "wait_selector": "[data-id*='product'], [data-testid*='product'], .product-listing, article",
    },
    {
        "store": "NordstromRack",
        "prefix": "nordstromrack",
        "brand_prefix": None,
        "promo_key": "nordstromrack",
        "url": "https://www.nordstromrack.com/clearance/Shoes/Sneakers?sort=PercentOff",
        "wait_selector": "article, [data-element='product-module'], a[href*='/s/']",
    },
    {
        "store": "NordstromRack",
        "prefix": "nordstromrack",
        "brand_prefix": None,
        "promo_key": "nordstromrack",
        "url": "https://www.nordstromrack.com/clearance/Men/Clothing?sort=PercentOff",
        "wait_selector": "article, [data-element='product-module'], a[href*='/s/']",
    },
    {
        "store": "Adidas.com",
        "prefix": "adidas",
        "brand_prefix": "adidas",
        "promo_key": "adidas",
        "url": "https://www.adidas.com/us/men-sale?sort=price-low-to-high",
        "wait_selector": "[data-auto-id='product-card'], [data-testid*='product-card'], article",
    },
    {
        "store": "Adidas.com",
        "prefix": "adidas",
        "brand_prefix": "adidas",
        "promo_key": "adidas",
        "url": "https://www.adidas.com/us/women-sale?sort=price-low-to-high",
        "wait_selector": "[data-auto-id='product-card'], [data-testid*='product-card'], article",
    },
]

STORE_PROMO_CONFIG = {
    "puma": {"cf": "us.puma.com", "cart": "https://us.puma.com/us/en/cart"},
    "gapfactory": {"cf": "gapfactory.com", "cart": "https://www.gapfactory.com/shopping-bag"},
    "gap": {"cf": "gap.com", "cart": "https://www.gap.com/shopping-bag"},
    "oldnavy": {"cf": "oldnavy.com", "cart": "https://oldnavy.gap.com/shopping-bag"},
    "footlocker": {"cf": "footlocker.com", "cart": "https://www.footlocker.com/cart"},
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
    "li.s-item, .brwrvr__item-card, .productThumbnailContainer, [data-id*='product'], [data-test-id='product-list-item'], [data-testid*='product-card'], [data-auto-id*='product-card'], article, [data-element='product-module'], .ok-card, .product-tile, .product-cell, .product-card, .ProductCard, [class*='product-card'], [class*='ProductCard'], li.product-item"
  ));
  if (cards.length === 0) {
    const links = document.querySelectorAll("a[href*='/itm/'], a[href*='~p~'], a[href*='/s/'], a[href*='/p/'], a[href*='/pd/'], a[href*='/prd/'], a[href*='/product/'], a[href*='product.do'], a[href*='.html']");
    const parents = new Set();
    for (const a of links) {
      const box = a.closest("article, li, section, div");
      if (box) parents.add(box);
    }
    cards = Array.from(parents);
  }
  const isProductHref = (h) => /\\/(?:pd|p|prd|product|products|itm|s)\\/|~p~|product\\.do\\?.*pid=|\\/[A-Z0-9]{6}\\.html/i.test(h);
  for (const card of cards) {
    const a = card.querySelector("a[href*='/product/'], a[href*='/pd/'], a[href*='~p~'], a[href*='/s/'], a[href*='product.do'], a[href*='/itm/']") || card.querySelector("a[href]") || (card.tagName === "A" ? card : null);
    if (!a) continue;
    const href = a.href;
    if (!href || seen.has(href) || href.includes("/itm/123456")) continue;
    if (/\\/category\\/|\\/collections?\\//i.test(href) && !isProductHref(href)) continue;
    const text = (card.innerText || "").replace(/\\s+/g, " ").trim();
    if (!text || text.length < 6 || text.startsWith("Shop on eBay")) continue;
    const prices = text.match(/\\$\\d+(?:\\.\\d{2})?/g) || [];
    if (!prices.length) continue;
    const img = card.querySelector("img");
    let imgSrc = "";
    if (img) {
      const srcsetFirst = (img.getAttribute("srcset") || img.getAttribute("data-srcset") || "").split(",")[0].trim().split(" ")[0];
      imgSrc = img.getAttribute("src") || img.getAttribute("data-src") || img.getAttribute("data-defer-load") || srcsetFirst || img.currentSrc || "";
      if (imgSrc.startsWith("//")) imgSrc = "https:" + imgSrc;
      if (imgSrc.startsWith("data:")) imgSrc = img.getAttribute("data-src") || srcsetFirst || "";
    }
    const pctMatch = text.match(/(\\d{1,2})%\\s*off/i);
    seen.add(href);
    results.push({
      url: href,
      text: text.slice(0, 300),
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
    "LIMITED", "PERCENT", "CODES", "HERE",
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
                return {
                    "code": code,
                    "pct": pct,
                    "free_shipping": _has_free_shipping_near(t, m.start(), m.end()),
                    "auto_cart": False,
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
            return {"code": code, "pct": None, "free_shipping": True, "auto_cart": False}

    # 3. Automatic extra % off in cart / at checkout (no code required, e.g. Gap Factory "Extra 50% off at checkout")
    m_cart = re.search(
        r"(?:extra|additional)\s+(\d{1,2})%\s*off\s+(?:in\s+(?:cart|bag)|at\s+checkout)",
        t,
        re.IGNORECASE,
    )
    if m_cart:
        pct = int(m_cart.group(1))
        if 5 <= pct <= 75:
            return {
                "code": None,
                "pct": pct,
                "free_shipping": _has_free_shipping_near(t, m_cart.start(), m_cart.end()),
                "auto_cart": True,
            }

    return None


def clean_card_title(raw_text: str, brand_prefix: str | None) -> str:
    clean_t = re.sub(r"\$\d+(?:\.\d{2})?.*", "", raw_text).strip(" -|•")
    if len(clean_t) < 5:
        clean_t = raw_text[:100]
    # Remove noisy UI badges like "2 COLORS", "1 COLOR", "NEW", "BESTSELLER", "ONLINE EXCLUSIVE"
    clean_t = re.sub(
        r"^(?:\d+\s+colors?|new(?:\s+arrival)?|best\s*seller|online\s+exclusive|limited\s+edition|member\s+exclusive|quick\s+view|extra\s+\d+%[^|•]+)\b[\s\-|•]*",
        "",
        clean_t,
        flags=re.IGNORECASE,
    ).strip(" -|•")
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
            promos[bk] = {
                "code": code,
                "pct": r.get("pct"),
                "free_shipping": False,
                "auto_cart": False,
                "verified_in_cart": (r.get("source") or "").lower() == "verified_cart",
            }
    except Exception as e:
        logger.warning("active_promos load warning: %s", e)
    return promos


def save_official_promo_to_db(promo_key: str, promo: dict, source: str = "official") -> None:
    if not promo_key or not promo.get("code"):
        return
    try:
        now = datetime.now(timezone.utc)
        supabase.table("active_promos").upsert(
            {
                "brand": promo_key.lower(),
                "code": promo["code"],
                "pct": promo.get("pct"),
                "fixed": None,
                "fixed_cur": None,
                "source": source,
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
) -> bool:
    for _ in range(2):
        if image_url and image_url.startswith("http"):
            payload = {
                "chat_id": CHANNEL_ID,
                "photo": image_url,
                "caption": text[:1024],
                "parse_mode": "HTML",
                "reply_markup": kb,
                "disable_notification": silent,
            }
            async with session.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto", json=payload, timeout=aiohttp.ClientTimeout(total=15)) as r:
                if r.status == 200:
                    return True
                if r.status == 429:
                    data = await r.json()
                    wait_s = int((data.get("parameters") or {}).get("retry_after", 5)) + 1
                    logger.info("⏳ Telegram 429 — жду %d сек...", wait_s)
                    await asyncio.sleep(wait_s)
                    continue
        payload = {
            "chat_id": CHANNEL_ID,
            "text": text[:4096],
            "parse_mode": "HTML",
            "reply_markup": kb,
            "disable_web_page_preview": False,
            "disable_notification": silent,
        }
        async with session.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json=payload, timeout=aiohttp.ClientTimeout(total=15)) as r:
            if r.status == 200:
                return True
            if r.status == 429:
                data = await r.json()
                wait_s = int((data.get("parameters") or {}).get("retry_after", 5)) + 1
                logger.info("⏳ Telegram 429 — жду %d сек...", wait_s)
                await asyncio.sleep(wait_s)
                continue
            return False
    return False


def is_already_posted(deal_id: str, title: str, brand: str, url: str, new_price: str) -> tuple[bool, str | None]:
    try:
        if supabase.table("posted_deals").select("id").eq("deal_id", deal_id).limit(1).execute().data:
            return True, None
        since_iso = (datetime.now(timezone.utc) - timedelta(days=bot_main.DEAL_DEDUP_DAYS)).isoformat()
        recent = (
            supabase.table("posted_deals")
            .select("title,url,price")
            .eq("brand", brand)
            .gte("created_at", since_iso)
            .order("id", desc=True)
            .limit(150)
            .execute()
            .data
            or []
        )
        norm_u = bot_main.normalize_url_for_dedup(url)
        for row in recent:
            same_u = bool(norm_u and row.get("url") and bot_main.normalize_url_for_dedup(row["url"]) == norm_u)
            same_t = bool(row.get("title") and bot_main.is_similar_product(title, row["title"]))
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


async def _scan_target_list(
    page,
    target_list: list[dict],
    db_promos: dict[str, dict],
    found_deals: list[dict],
    store_samples: dict[str, str],
    store_banner_promos: dict[str, dict],
    tag: str = "",
    proxy_bytes: list[int] | None = None,
) -> None:
    for target in target_list:
        if proxy_bytes is not None and (proxy_bytes[0] / (1024 * 1024)) >= PROXY_MAX_MB_PER_RUN:
            logger.info("🛑 Достигнут лимит трафика прокси (%.1f МБ) — останавливаю прокси-сканирование.", PROXY_MAX_MB_PER_RUN)
            break
        store = target["store"]
        url = target["url"]
        promo_key = target.get("promo_key", "")
        try:
            resp = await page.goto(url, wait_until="domcontentloaded", timeout=25000)
            status = resp.status if resp else 0
            try:
                await page.wait_for_selector(target["wait_selector"], timeout=8000)
            except Exception:
                await page.wait_for_timeout(3000)
            try:
                await page.evaluate("window.scrollTo(0, 1200)")
                await page.wait_for_timeout(1500)
            except Exception:
                pass

            extracted = await page.evaluate(EXTRACT_CARDS_JS)
            page_title = extracted.get("title", "")
            raw_cards = extracted.get("cards", [])
            page_promo = extract_extra_promo(extracted.get("promoText", ""))
            if page_promo and page_promo.get("code") and promo_key:
                store_banner_promos[promo_key] = page_promo
                save_official_promo_to_db(promo_key, page_promo, source="official")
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

            for c in raw_cards:
                prices = c["prices"]
                nums = sorted([(float(x.replace("$", "")), x) for x in prices], key=lambda t: t[0])
                cur_val, cur_str = nums[0]
                orig_val, orig_str = (nums[-1] if len(nums) >= 2 and nums[-1][0] > cur_val else (None, None))

                card_promo = extract_extra_promo(c["text"]) or page_promo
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

                clean_t = clean_card_title(c["text"], target.get("brand_prefix"))
                url_slug = (c.get("url") or "").replace("-", " ").replace("/", " ")
                if bot_main.STOP_WORDS_REGEX.search(clean_t) or bot_main.STOP_WORDS_REGEX.search(url_slug):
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
                    "image_url": c.get("image") or None,
                })
        except Exception as e:
            logger.warning("⚠️ Ошибка %s: %s", store, e)


DEAD_PAGE_MARKERS = (
    "sorry about that",
    "can't find the page",
    "cannot find the page",
    "page not found",
    "page you're looking for",
    "no longer available",
    "out of stock",
    "currently unavailable",
    "sold out",
)


async def _check_page_live(pg, url: str) -> str:
    """Return 'live', 'dead', or 'blocked' for a single product URL."""
    try:
        resp = await pg.goto(url, wait_until="domcontentloaded", timeout=18000)
        status = resp.status if resp else 0
        if status in (404, 410):
            return "dead"
        if status == 403 or status == 0:
            return "blocked"
        await pg.wait_for_timeout(1500)
        body_text = await pg.evaluate(
            "() => (document.body ? (document.body.innerText || '') : '').slice(0, 6000).toLowerCase()"
        )
        if any(m in body_text for m in DEAD_PAGE_MARKERS):
            return "dead"
        if "$" in body_text or "add to cart" in body_text or "add to bag" in body_text:
            return "live"
        return "blocked"
    except Exception:
        return "blocked"


async def verify_rakuten_url_live(page, proxy_page, raw_url: str) -> str:
    """Unwrap Rakuten murl= and verify via free Playwright first, then proxy_page if 403."""
    qs = parse_qs(urlparse(raw_url).query)
    real_url = qs.get("murl", [raw_url])[0]
    res = await _check_page_live(page, real_url)
    if res == "blocked" and proxy_page is not None:
        res = await _check_page_live(proxy_page, real_url)
    return res


async def scrape_store_cards(db_promos: dict[str, dict]) -> list[dict]:
    found_deals: list[dict] = []
    store_samples: dict[str, str] = {}
    store_banner_promos: dict[str, dict] = {}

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

        # Stage 1A: Open US stores (free, no proxy)
        await _scan_target_list(page, TARGETS, db_promos, found_deals, store_samples, store_banner_promos)

        # Stage 1B: Protected US outlets via US_PROXY_URL (blocks images/fonts/media to save GBs)
        proxy_cfg = parse_proxy_config(US_PROXY_URL)
        proxy_ctx = None
        proxy_page = None
        proxy_bytes = [0]
        if proxy_cfg:
            logger.info(
                "🛡️ US_PROXY_URL активен — сканирую %d защищённых US-сайтов (лимит %.0f МБ/прогон, картинки отключены)",
                len(PROXY_TARGETS),
                PROXY_MAX_MB_PER_RUN,
            )
            proxy_ctx = await browser.new_context(
                proxy=proxy_cfg,
                viewport={"width": 1366, "height": 900},
                locale="en-US",
                timezone_id="America/New_York",
                extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            )
            await proxy_ctx.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
            await proxy_ctx.route(
                "**/*",
                lambda route: route.abort() if route.request.resource_type in ("image", "media", "font") else route.continue_(),
            )

            def _on_proxy_resp(resp):
                try:
                    cl = resp.headers.get("content-length")
                    if cl and cl.isdigit():
                        proxy_bytes[0] += int(cl)
                    else:
                        proxy_bytes[0] += 8192  # fallback avg chunked response size
                except Exception:
                    pass

            proxy_ctx.on("response", _on_proxy_resp)
            proxy_page = await proxy_ctx.new_page()
            await _scan_target_list(
                proxy_page,
                PROXY_TARGETS,
                db_promos,
                found_deals,
                store_samples,
                store_banner_promos,
                tag="[PROXY] ",
                proxy_bytes=proxy_bytes,
            )
        else:
            logger.info("ℹ️ US_PROXY_URL не задан — защищённые сайты (%d) пропущены.", len(PROXY_TARGETS))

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

        # Stage 3: Rakuten Product Search -> verify each new candidate URL live in Playwright before posting
        if os.getenv("RAKUTEN_CLIENT_ID") and os.getenv("RAKUTEN_CLIENT_SECRET") and os.getenv("RAKUTEN_SID"):
            try:
                now_utc = datetime.now(timezone.utc)
                rot_page = ((now_utc.timetuple().tm_yday * 3 + now_utc.hour) % 8) + 2
                for kw in getattr(bot_main, "RAKUTEN_BRAND_KEYWORDS", ()):
                    bot_main.RAKUTEN_PAGE_CURSOR[kw] = rot_page
                logger.info("🔎 Rakuten Live Verify: стартую со страницы %d", rot_page)
                rakuten_raw = await bot_main.scan_rakuten_api(include_products=True)
                rakuten_raw.sort(key=lambda d: (d.get("discount_pct") or 0), reverse=True)
                checked = live_cnt = dead_cnt = blocked_cnt = skipped_host_cnt = 0
                blocked_hosts: Counter[str] = Counter()
                for rd in rakuten_raw:
                    if checked >= 25:
                        break
                    murl_list = parse_qs(urlparse(rd["url"]).query).get("murl")
                    target_host = urlparse(murl_list[0]).netloc.lower() if murl_list else urlparse(rd["url"]).netloc.lower()
                    if target_host and blocked_hosts[target_host] >= 3:
                        skipped_host_cnt += 1
                        continue
                    flag = f"🇺🇸 [США / US] • {rd['store']}"
                    should_post, _ = bot_main.evaluate_sniper_deal(rd["title"], rd["price"], rd.get("discount_pct"), flag)
                    if not should_post:
                        continue
                    already, _ = is_already_posted(rd["deal_id"], rd["title"], rd["brand"], rd["url"], rd["price"])
                    if already:
                        continue
                    checked += 1
                    status_live = await verify_rakuten_url_live(page, proxy_page, rd["url"])
                    if status_live == "live":
                        live_cnt += 1
                        cur_val = float(rd["price"].replace("$", ""))
                        orig_val = float(rd["orig_price"].replace("$", "")) if rd.get("orig_price") else None
                        found_deals.append({
                            "deal_id": rd["deal_id"],
                            "store": rd["store"],
                            "promo_key": "rakuten",
                            "brand": rd["brand"],
                            "title": rd["title"],
                            "price": rd["price"],
                            "cur_val": cur_val,
                            "orig_val": orig_val,
                            "final_price": None,
                            "eval_price": rd["price"],
                            "orig_price": rd.get("orig_price"),
                            "discount_pct": rd.get("discount_pct"),
                            "promo": None,
                            "sizes": rd.get("sizes") or [],
                            "verified_live": True,
                            "url": rd["url"],
                            "image_url": rd.get("image_url"),
                        })
                    elif status_live == "dead":
                        dead_cnt += 1
                        # Remember dead Rakuten deal_id so we never waste time/MBs re-checking it
                        try:
                            supabase.table("posted_deals").insert({
                                "deal_id": rd["deal_id"],
                                "title": f"[DEAD] {rd['title'][:120]}",
                                "brand": rd["brand"],
                            }).execute()
                        except Exception:
                            pass
                    else:
                        blocked_cnt += 1
                        if target_host:
                            blocked_hosts[target_host] += 1
                logger.info(
                    "🔎 Rakuten Live Verify: всего в фиде %d | проверено %d (пропущено по блок-хостам: %d) -> ✅ живых: %d | ❌ мёртвых (404/OOS): %d | ⛔ 403/блок: %d",
                    len(rakuten_raw), checked, skipped_host_cnt, live_cnt, dead_cnt, blocked_cnt,
                )
            except Exception as e:
                logger.warning("⚠️ Rakuten Live Verify ошибка: %s", e)

        if proxy_ctx is not None:
            await proxy_ctx.close()
            mb = proxy_bytes[0] / (1024 * 1024)
            est_months = (5120.0 / (mb * 60.0)) if mb > 0.05 else 99.0
            logger.info(
                "📊 Расход прокси за прогон: ~%.2f МБ (при 2 запусках/день 5 ГБ хватит примерно на ~%.1f мес.)",
                mb,
                est_months,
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


def save_posted_deal_sync(d: dict, disc: int | None) -> int | None:
    """Insert into posted_deals preserving image_url/orig_price/price across both TEXT and legacy NUMERIC price columns."""
    price_str = d.get("eval_price") or d.get("price")
    base_payload = {
        "deal_id": d["deal_id"],
        "title": d["title"],
        "brand": d["brand"],
        "url": d["url"],
        "discount_pct": disc,
    }
    attempts = (
        {**base_payload, "image_url": d.get("image_url"), "price": price_str, "orig_price": d.get("orig_price")},
        {**base_payload, "image_url": d.get("image_url"), "price": bot_main._extract_numeric_price(price_str), "orig_price": d.get("orig_price")},
        base_payload,
        {"deal_id": d["deal_id"], "title": d["title"], "brand": d["brand"]},
    )
    last_err: Exception | None = None
    for payload in attempts:
        try:
            ins = supabase.table("posted_deals").insert(payload).execute()
            if ins.data:
                return ins.data[0].get("id")
            return None
        except Exception as e:
            last_err = e
    if last_err:
        logger.warning("DB insert warning: %s", last_err)
    return None


async def run() -> None:
    async with aiohttp.ClientSession() as session:
        await fetch_rates(session)
        bot_username = await get_bot_username(session)
        db_promos = load_active_promos_from_db()
        deals = await scrape_store_cards(db_promos)
        # Prioritize non-accessories (shoes, outerwear, hoodies, apparel) + deepest discount % first
        deals.sort(
            key=lambda d: (
                0 if bot_main.ACCESSORY_PRIORITY_RE.search(d.get("title") or "") else 1,
                d.get("discount_pct") or 0,
            ),
            reverse=True,
        )

        posted = 0
        store_posted: Counter[str] = Counter()
        brand_posted: Counter[str] = Counter()
        for d in deals:
            if posted >= 40:
                break
            if bot_main.is_non_us_deal(d.get("title") or "", d.get("url") or ""):
                continue
            st_key = (d.get("store") or "").lower()
            br_key = (d.get("brand") or "").lower()
            if store_posted[st_key] >= BROWSER_MAX_PER_STORE or brand_posted[br_key] >= BROWSER_MAX_PER_BRAND:
                continue
            flag = f"🇺🇸 [США / US] • {d['store']}"
            disc = d.get("discount_pct")
            should_post, is_sniper = bot_main.evaluate_sniper_deal(d["title"], d["eval_price"], disc, flag)
            if not should_post:
                continue
            already, prev_price = is_already_posted(d["deal_id"], d["title"], d["brand"], d["url"], d["eval_price"])
            if already:
                continue

            row_id = save_posted_deal_sync(d, disc)

            price_multi = bot_main.format_price_multi(d["price"])
            orig_part = f" (было {html.escape(d['orig_price'])})" if d.get("orig_price") else ""
            disc_badge = f"🔥 <b>Скидка -{disc}%</b>\n" if (disc and disc > 0) else ""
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

            sizes_block = f"\n{bot_main.format_sizes_block(d['sizes'])}" if d.get("sizes") else ""
            live_note = "\n✅ <i>Проверено на сайте — товар активен</i>" if d.get("verified_live") else ""

            post_text = (
                f"{drop_note}"
                f"{disc_badge}"
                f"<b>DROP SIGNAL | {bot_main.brand_to_hashtag(d['brand'])}</b>\n"
                f"{html.escape(flag)}\n\n"
                f"<b>{html.escape(d['title'])}</b>\n"
                f"💳 <b>Цена:</b> {html.escape(price_multi)}{orig_part}"
                f"{promo_block}"
                f"{sizes_block}"
                f"{live_note}"
            )
            buttons = [[{"text": "🛒 Купить (1 клик)", "url": d["url"]}]]
            if bot_username and row_id:
                buttons.append([{"text": "➕ Отслеживать", "url": f"https://t.me/{bot_username}?start=track_{row_id}"}])
            kb = {"inline_keyboard": buttons}

            if await send_telegram_deal(session, post_text, d.get("image_url"), kb, silent=bot_main.is_quiet_hours()):
                logger.info("✅ Опубликовано [%s]: %s (%s, -%s%%)", d["store"], d["title"][:60], d["eval_price"], disc or "?")
                posted += 1
                store_posted[st_key] += 1
                brand_posted[br_key] += 1
                await asyncio.sleep(3.2)

        logger.info("🏁 Готово: найдено %d кандидатов, опубликовано %d", len(deals), posted)


if __name__ == "__main__":
    asyncio.run(run())
