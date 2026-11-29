"""
GitHub Actions US Browser Radar (Playwright Chromium on US runners, 0% load on Oracle Cloud).
Scans JS-rendered US Sale catalogs (Nordstrom Rack, Puma US, Joe's New Balance),
applies the same brand + category sniper + 7-day dedup rules, and posts top deals to Telegram.
"""
import asyncio
import html
import logging
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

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

if not all([BOT_TOKEN, CHANNEL_ID, SUPABASE_URL, SUPABASE_KEY]):
    logger.warning("⚠️ Не заданы секреты BOT_TOKEN / CHANNEL_ID / SUPABASE_URL / SUPABASE_KEY. Пропускаю запуск.")
    sys.exit(0)

import main as bot_main  # noqa: E402

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

TARGETS = [
    {
        "store": "Puma.com",
        "prefix": "puma",
        "brand_prefix": "PUMA",
        "url": "https://us.puma.com/us/en/sale/all-sale?sort=price-low-to-high",
        "wait_selector": "[data-test-id='product-list-item'], li[data-test-id]",
    },
    {
        "store": "Puma.com",
        "prefix": "puma",
        "brand_prefix": "PUMA",
        "url": "https://us.puma.com/us/en/women/sale?sort=price-low-to-high",
        "wait_selector": "[data-test-id='product-list-item'], li[data-test-id]",
    },
    {
        "store": "Puma.com",
        "prefix": "puma",
        "brand_prefix": "PUMA",
        "url": "https://us.puma.com/us/en/men/sale?sort=price-low-to-high",
        "wait_selector": "[data-test-id='product-list-item'], li[data-test-id]",
    },
    {
        "store": "UnderArmour.com",
        "prefix": "underarmour",
        "brand_prefix": "Under Armour",
        "url": "https://www.underarmour.com/en-us/c/outlet/?srule=price-low-to-high",
        "wait_selector": "[data-testid*='product'], article, a[href*='/p/']",
    },
    {
        "store": "Adidas.com",
        "prefix": "adidas",
        "brand_prefix": "Adidas",
        "url": "https://www.adidas.com/us/sale?sort=price-low-to-high",
        "wait_selector": "[data-testid*='product-card'], [data-auto-id*='product-card'], article, a[href*='.html']",
    },
    {
        "store": "Levis.com",
        "prefix": "levis",
        "brand_prefix": "Levi's",
        "url": "https://www.levi.com/US/en_US/sale/c/levi_clothing_sale_us",
        "wait_selector": ".product-cell, [data-testid*='product'], article, a[href*='/p/']",
    },
    {
        "store": "CalvinKlein.us",
        "prefix": "calvinklein",
        "brand_prefix": "Calvin Klein",
        "url": "https://www.calvinklein.us/en/sale",
        "wait_selector": ".product-tile, [data-testid*='product'], article, a[href*='.html']",
    },
    {
        "store": "Lacoste.com",
        "prefix": "lacoste",
        "brand_prefix": "Lacoste",
        "url": "https://www.lacoste.com/us/lacoste/sale/",
        "wait_selector": ".js-product-tile, .product-tile, article, a[href*='.html']",
    },
    {
        "store": "Gap.com",
        "prefix": "gap",
        "brand_prefix": "Gap",
        "url": "https://www.gap.com/browse/sale/women?cid=65179",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "Gap.com",
        "prefix": "gap",
        "brand_prefix": "Gap",
        "url": "https://www.gap.com/browse/sale/men?cid=65289",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "GapFactory.com",
        "prefix": "gapfactory",
        "brand_prefix": "Gap Factory",
        "url": "https://www.gapfactory.com/browse/clearance/women?cid=1092772",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "GapFactory.com",
        "prefix": "gapfactory",
        "brand_prefix": "Gap Factory",
        "url": "https://www.gapfactory.com/browse/clearance/men?cid=1092771",
        "wait_selector": ".product-card, [class*='product-card'], a[href*='product.do']",
    },
    {
        "store": "FootLocker.com",
        "prefix": "footlocker",
        "brand_prefix": None,
        "url": "https://www.footlocker.com/category/sale.html?sort=price-asc",
        "wait_selector": ".ProductCard, [class*='ProductCard'], article, a[href*='/product/']",
    },
    {
        "store": "JDSports.com",
        "prefix": "jdsports",
        "brand_prefix": None,
        "url": "https://www.jdsports.com/store/sale",
        "wait_selector": ".product-card, [class*='product-card'], article, a[href*='/product/']",
    },
    {
        "store": "ASOS.com",
        "prefix": "asos",
        "brand_prefix": None,
        "url": "https://www.asos.com/us/women/sale/cat/?cid=7046&sort=priceasc",
        "wait_selector": "article[data-auto-id='productTile'], article, a[href*='/prd/']",
    },
    {
        "store": "ASOS.com",
        "prefix": "asos",
        "brand_prefix": None,
        "url": "https://www.asos.com/us/men/sale/cat/?cid=8409&sort=priceasc",
        "wait_selector": "article[data-auto-id='productTile'], article, a[href*='/prd/']",
    },
    {
        "store": "Crocs.com",
        "prefix": "crocs",
        "brand_prefix": "Crocs",
        "footwear_only": True,
        "url": "https://www.crocs.com/c/sale/women?srule=price-low-to-high",
        "wait_selector": ".ok-card, .product-tile, [data-testid*='product'], article, a[href*='.html']",
    },
    {
        "store": "Crocs.com",
        "prefix": "crocs",
        "brand_prefix": "Crocs",
        "footwear_only": True,
        "url": "https://www.crocs.com/c/sale/men?srule=price-low-to-high",
        "wait_selector": ".ok-card, .product-tile, [data-testid*='product'], article, a[href*='.html']",
    },
    {
        "store": "NordstromRack.com",
        "prefix": "nordstromrack",
        "brand_prefix": None,
        "url": "https://www.nordstromrack.com/shop/women/shoes?sort=PercentOff",
        "wait_selector": "a[href*='/s/'], article",
    },
    {
        "store": "NordstromRack.com",
        "prefix": "nordstromrack",
        "brand_prefix": None,
        "url": "https://www.nordstromrack.com/shop/men/shoes?sort=PercentOff",
        "wait_selector": "a[href*='/s/'], article",
    },
    {
        "store": "NordstromRack.com",
        "prefix": "nordstromrack",
        "brand_prefix": None,
        "url": "https://www.nordstromrack.com/search?keyword=ugg&sort=PercentOff",
        "wait_selector": "a[href*='/s/'], article",
    },
]

EXTRACT_CARDS_JS = """
() => {
  const results = [];
  const seen = new Set();
  let cards = Array.from(document.querySelectorAll(
    "[data-test-id='product-list-item'], [data-testid*='product-card'], [data-auto-id*='product-card'], article, [data-element='product-module'], .ok-card, .product-tile, .product-cell, .product-card, .ProductCard, [class*='product-card'], [class*='ProductCard'], li.product-item"
  ));
  if (cards.length === 0) {
    // Fallback: locate product links like /s/..., /p/..., /pd/..., /product/..., product.do, or .html and walk up to their card container
    const links = document.querySelectorAll("a[href*='/s/'], a[href*='/p/'], a[href*='/pd/'], a[href*='/prd/'], a[href*='/product/'], a[href*='product.do'], a[href*='.html']");
    const parents = new Set();
    for (const a of links) {
      const box = a.closest("article, li, section, div");
      if (box) parents.add(box);
    }
    cards = Array.from(parents);
  }
  for (const card of cards) {
    const a = card.querySelector("a[href]") || (card.tagName === "A" ? card : null);
    if (!a) continue;
    const href = a.href;
    if (!href || seen.has(href)) continue;
    const text = (card.innerText || "").replace(/\\s+/g, " ").trim();
    if (!text || text.length < 6) continue;
    const prices = text.match(/\\$\\d+(?:\\.\\d{2})?/g) || [];
    if (!prices.length) continue;
    const img = card.querySelector("img");
    const imgSrc = img ? (img.currentSrc || img.src || img.getAttribute("data-src") || "") : "";
    const pctMatch = text.match(/(\\d{1,2})%\\s*off/i);
    seen.add(href);
    results.push({
      url: href,
      text: text.slice(0, 260),
      prices: prices.slice(0, 4),
      pct: pctMatch ? parseInt(pctMatch[1], 10) : null,
      image: imgSrc,
    });
    if (results.length >= 30) break;
  }
  return { title: document.title || "", cards: results };
}
"""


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
    payload = {
        "chat_id": CHANNEL_ID,
        "text": text[:4096],
        "parse_mode": "HTML",
        "reply_markup": kb,
        "disable_web_page_preview": False,
        "disable_notification": silent,
    }
    async with session.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json=payload, timeout=aiohttp.ClientTimeout(total=15)) as r:
        return r.status == 200


def is_already_posted(deal_id: str, title: str, brand: str, url: str, new_price: str) -> tuple[bool, str | None]:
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
            if bot_main.is_price_drop(row.get("price"), new_price):
                return False, row.get("price")
            return True, None
    return False, None


async def scrape_store_cards() -> list[dict]:
    found_deals: list[dict] = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1366, "height": 900},
            locale="en-US",
            timezone_id="America/New_York",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        page = await context.new_page()

        for target in TARGETS:
            store = target["store"]
            url = target["url"]
            try:
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=25000)
                status = resp.status if resp else 0
                try:
                    await page.wait_for_selector(target["wait_selector"], timeout=8000)
                except Exception:
                    await page.wait_for_timeout(3000)

                extracted = await page.evaluate(EXTRACT_CARDS_JS)
                page_title = extracted.get("title", "")
                raw_cards = extracted.get("cards", [])
                logger.info("🌐 %s (%s): HTTP %s | title=%r | карточек: %d", store, url[:50], status, page_title[:45], len(raw_cards))
                if raw_cards:
                    logger.info("   sample: %r | prices=%s", raw_cards[0]["text"][:90], raw_cards[0]["prices"])

                for c in raw_cards:
                    prices = c["prices"]
                    nums = sorted([(float(x.replace("$", "")), x) for x in prices], key=lambda t: t[0])
                    cur_val, cur_str = nums[0]
                    orig_val, orig_str = (nums[-1] if len(nums) >= 2 and nums[-1][0] > cur_val else (None, None))
                    disc = c.get("pct")
                    if not disc and orig_val and orig_val > cur_val:
                        disc = int(round((orig_val - cur_val) / orig_val * 100))
                    # Allow cards that have a valid discount >= 35%, OR a single sale price on /sale/ that passes our sniper cap
                    if disc is not None and disc < bot_main.MIN_DISCOUNT_PCT:
                        continue

                    clean_t = re.sub(r"\$\d+(?:\.\d{2})?.*", "", c["text"]).strip(" -|•")
                    if len(clean_t) < 5:
                        clean_t = c["text"][:100]
                    bp = target.get("brand_prefix")
                    if bp and bp.lower() not in clean_t.lower():
                        clean_t = f"{bp} {clean_t}"

                    if bot_main.STOP_WORDS_REGEX.search(clean_t):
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
                        "brand": brand,
                        "title": clean_t[:140],
                        "price": cur_str,
                        "orig_price": orig_str,
                        "discount_pct": disc,
                        "url": c["url"],
                        "image_url": c.get("image") or None,
                    })
            except Exception as e:
                logger.warning("⚠️ Ошибка %s: %s", store, e)
        await browser.close()
    return found_deals


async def run() -> None:
    async with aiohttp.ClientSession() as session:
        await fetch_rates(session)
        bot_username = await get_bot_username(session)
        deals = await scrape_store_cards()
        deals.sort(key=lambda d: (d.get("discount_pct") or 0), reverse=True)

        posted = 0
        for d in deals:
            if posted >= 8:
                break
            flag = f"🇺🇸 [США / US] • {d['store']}"
            disc = d.get("discount_pct")
            should_post, is_sniper = bot_main.evaluate_sniper_deal(d["title"], d["price"], disc, flag)
            if not should_post:
                continue
            already, prev_price = is_already_posted(d["deal_id"], d["title"], d["brand"], d["url"], d["price"])
            if already:
                continue

            row_id = None
            try:
                ins = (
                    supabase.table("posted_deals")
                    .insert({
                        "deal_id": d["deal_id"],
                        "title": d["title"],
                        "brand": d["brand"],
                        "price": d["price"],
                        "url": d["url"],
                        "discount_pct": disc,
                    })
                    .execute()
                )
                if ins.data:
                    row_id = ins.data[0].get("id")
            except Exception as e:
                logger.warning("DB insert warning: %s", e)

            price_multi = bot_main.format_price_multi(d["price"])
            orig_part = f" (было {html.escape(d['orig_price'])})" if d.get("orig_price") else ""
            sniper_badge = "⚡ <b>СУПЕР-ЦЕНА!</b>\n" if is_sniper else ""
            top_badge = f"🔥🔥🔥 <b>ТОП ДРОП (-{disc}%)</b>\n" if (disc and disc >= 50) else (f"🔥 <b>Скидка -{disc}%</b>\n" if disc else "")
            drop_note = f"📉 <b>ЦЕНА СТАЛА ЕЩЁ НИЖЕ (было {html.escape(prev_price)})!</b>\n" if prev_price else ""

            post_text = (
                f"{sniper_badge}"
                f"{drop_note}"
                f"{top_badge}"
                f"<b>DROP SIGNAL | {bot_main.brand_to_hashtag(d['brand'])}</b>\n"
                f"{html.escape(flag)}\n\n"
                f"<b>{html.escape(d['title'])}</b>\n"
                f"💳 <b>Цена:</b> {html.escape(price_multi)}{orig_part}"
            )
            buttons = [[{"text": "🛒 Купить (1 клик)", "url": d["url"]}]]
            if bot_username and row_id:
                buttons.append([{"text": "➕ Отслеживать", "url": f"https://t.me/{bot_username}?start=track_{row_id}"}])
            kb = {"inline_keyboard": buttons}

            if await send_telegram_deal(session, post_text, d.get("image_url"), kb, silent=bot_main.is_quiet_hours()):
                logger.info("✅ Опубликовано [%s]: %s (%s, -%s%%)", d["store"], d["title"][:60], d["price"], disc or "?")
                posted += 1
                await asyncio.sleep(2)

        logger.info("🏁 Готово: найдено %d кандидатов, опубликовано %d", len(deals), posted)


if __name__ == "__main__":
    asyncio.run(run())
