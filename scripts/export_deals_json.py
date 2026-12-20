"""
Export latest US-only posted_deals and active US promo codes from Supabase to docs/deals.json
for the public GitHub Pages storefront.
Never writes any secrets or private user data — only public deal title, brand, discount, url, price, and timestamp.
"""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from supabase import create_client

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()

if not SUPABASE_URL or not SUPABASE_KEY:
    print("SUPABASE_URL / SUPABASE_KEY not set, skipping docs/deals.json export.")
    sys.exit(0)

NON_US_TLDS = (
    ".co.uk", ".uk", ".de", ".fr", ".es", ".it", ".pl", ".eu", ".nl", ".be",
    ".at", ".ch", ".ie", ".se", ".dk", ".no", ".cz", ".pt", ".ca", ".com.au", ".au",
)
NON_US_DOMAINS = (
    "hotukdeals.com", "mydealz.de", "chollometro.com", "dealabs.com",
    "pepper.it", "pepper.pl", "zalando.", "idealo.", "picksport.",
    "bestsecret.", "shoop.", "sportspar.", "aboutyou.", "snipes.",
    "asos.com", "endclothing.com", "sportsdirect.com", "mandmdirect.",
    "footasylum.", "size.co.uk", "schuh.co.uk", "johnlewis.com",
    "jdsports.co.uk", "very.co.uk", "flannels.com", "houseoffraser.",
    "amazon.co.uk", "amazon.de", "amazon.fr", "amazon.es", "amazon.it", "amazon.ca",
    "eu.puma.com", "uk.puma.com", "de.puma.com", "ca.puma.com",
    "adidas.co.uk", "adidas.de", "adidas.ca",
    "youtube.com", "youtu.be", "runrepeat.com", "kartenwelt.penny.",
)
NON_US_PATHS = (
    "/en-gb/", "/en_gb/", "/gb/", "/uk/", "/de-de/", "/de_de/", "/de/",
    "/fr-fr/", "/fr_fr/", "/es-es/", "/it-it/", "/pl-pl/", "/nl-nl/",
    "/en-eu/", "/eu/", "/en-ca/", "/en_ca/", "/fr-ca/",
)
NON_US_TITLE_RE = re.compile(
    r"(?:£|€|\[\s*(?:UK|EU|DE|FR|ES|IT|PL|CA|CAN|AU|AUS|CB|BS)\s*\]"
    r"|\b(?:UK|EU|Europe|Canada|Australia)\s+only\b"
    r"|\b(?:GBP|EUR|CAD|AUD|PLN)\b"
    r"|\b(?:Rabatt|Versand|Gutschein|Laufschuhe?|Herrenschuhe|Damenschuhe|Größen|inkl\.|versandkostenfrei|Sofort-Cashback)\b)",
    re.IGNORECASE,
)
JUNK_TITLE_RE = re.compile(
    r"\b(?:reebok|saucony|boba|pearls|strawberry|passion\s+fruit|floor\s+gap|fixer\s+tool|earrings?|necklace|jewelry|jordan\s+craig"
    r"|sunglasses?|eyewear|swimsuit|bikini|swim\s+trunks?|maternity"
    r"|loafers?|oxfords?|derby|brogues?|pumps?|slingback|heels?|stiletto|mules?|wedges?|espadrilles?|moccasins?|boat\s+shoes?"
    r"|cleats?|spikes?|futsal|golf\s+shoes?|firm\s+ground|artificial\s+ground)\b",
    re.IGNORECASE,
)
ZAPPOS_DRESS_BRANDS = {
    "calvin klein", "tommy hilfiger", "guess", "michael kors", "coach", "kate spade",
    "marc jacobs", "hugo boss", "polo ralph lauren", "armani exchange", "emporio armani", "lacoste",
}
NON_DRESS_HINT_RE = re.compile(
    r"\b(?:jacket|coat|puffer|vest|hoodie|fleece|sweatshirt|sweater|shirt|tee|polo|pants|jeans|shorts|joggers|boxer|brief|underwear|sneaker|runner|trainer|slide|clog|boot|bag|handbag|tote|crossbody|satchel|backpack|wallet|clutch|cap|hat|beanie)\b",
    re.IGNORECASE,
)
USD_PRICE_RE = re.compile(r"\$\d+(?:\.\d{1,2})?")


def is_non_us(title: str, url: str, brand: str = "") -> bool:
    if "£" in title or "€" in title or NON_US_TITLE_RE.search(title) or JUNK_TITLE_RE.search(title):
        return True
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    if any(host.endswith(t) for t in NON_US_TLDS):
        return True
    if any(d in host for d in NON_US_DOMAINS) or "saucony.com" in host:
        return True
    if any(m in path for m in NON_US_PATHS):
        return True
    if brand.strip().lower() in ("reebok", "saucony", "old navy", "gap", "zara", "h&m", "mango"):
        return True
    if ("zappos.com" in host or "6pm.com" in host) and brand.strip().lower() in ZAPPOS_DRESS_BRANDS:
        if not NON_DRESS_HINT_RE.search(f"{title} {path.replace('-', ' ')}"):
            return True
    return False


def format_price(raw, title: str) -> str | None:
    if raw is not None:
        if isinstance(raw, (int, float)):
            if raw > 0:
                return f"${raw:.2f}" if (raw % 1) else f"${int(raw)}"
        else:
            s = str(raw).strip()
            if s:
                if re.fullmatch(r"\d+(?:\.\d{1,2})?", s):
                    num = float(s)
                    if num > 0:
                        return f"${num:.2f}" if (num % 1) else f"${int(num)}"
                elif s.startswith("$"):
                    return s
    # Fallback: extract concrete $XX.XX price from title when DB price is NULL
    m = USD_PRICE_RE.search(title)
    if m:
        return m.group(0)
    return None


sb = create_client(SUPABASE_URL, SUPABASE_KEY)
try:
    rows = (
        sb.table("posted_deals")
        .select("id,title,brand,url,discount_pct,image_url,price,orig_price,created_at")
        .not_.is_("url", "null")
        .order("id", desc=True)
        .limit(800)
        .execute()
        .data
        or []
    )
except Exception:
    rows = (
        sb.table("posted_deals")
        .select("id,title,brand,url,discount_pct,created_at")
        .not_.is_("url", "null")
        .order("id", desc=True)
        .limit(800)
        .execute()
        .data
        or []
    )

clean = []
seen = set()
brand_counts: dict[str, int] = {}
MAX_PER_BRAND = 12
for r in rows:
    title = (r.get("title") or "").strip()
    url = (r.get("url") or "").strip()
    brand = (r.get("brand") or "").strip() or "Fashion"
    if not title or not url or not url.startswith("http") or title.startswith("[DEAD]"):
        continue
    if is_non_us(title, url, brand):
        continue
    key = (brand.lower(), title.lower()[:60])
    if key in seen:
        continue
    if brand_counts.get(brand.lower(), 0) >= MAX_PER_BRAND:
        continue
    seen.add(key)
    brand_counts[brand.lower()] = brand_counts.get(brand.lower(), 0) + 1
    img = (r.get("image_url") or "").strip()
    if not img.startswith("http"):
        img = ""
    orig_raw = r.get("orig_price")
    orig_price = str(orig_raw).strip() if orig_raw is not None else ""
    clean.append({
        "id": r.get("id"),
        "title": title,
        "brand": brand,
        "url": url,
        "discount_pct": r.get("discount_pct"),
        "image_url": img or None,
        "price": format_price(r.get("price"), title),
        "orig_price": orig_price or None,
        "created_at": r.get("created_at"),
    })
    if len(clean) >= 90:
        break

promos = []
try:
    now_iso = datetime.now(timezone.utc).isoformat()
    p_rows = (
        sb.table("active_promos")
        .select("brand,code,pct,expires_at")
        .gt("expires_at", now_iso)
        .order("updated_at", desc=True)
        .limit(20)
        .execute()
        .data
        or []
    )
    for pr in p_rows:
        brand_p = (pr.get("brand") or "").strip()
        code_p = (pr.get("code") or "").strip().upper()
        if brand_p and code_p and brand_p.lower() != "asos":
            promos.append({
                "brand": brand_p.title(),
                "code": code_p,
                "pct": pr.get("pct"),
                "expires_at": pr.get("expires_at"),
            })
except Exception:
    pass

out_path = Path(__file__).resolve().parent.parent / "docs" / "deals.json"
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(
    json.dumps(
        {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "count": len(clean),
            "promos": promos,
            "deals": clean,
        },
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)
print(f"Exported {len(clean)} US deals and {len(promos)} active promos to {out_path}")
