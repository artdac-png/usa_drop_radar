"""
Export latest US-only posted_deals and active US promo codes from Supabase to docs/deals.json
for the public GitHub Pages storefront.
Never writes any secrets or private user data — only public deal title, brand, discount, url, price, and timestamp.
"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()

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
BLOCKED_AGGREGATOR_DOMAINS = (
    "slickdeals.net", "dealnews.com", "braddeals.com", "reddit.com", "woot.com",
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
    r"\b(?:reebok|saucony|dr\.?\s*martens|doc\s*martens|drmartens|boba|pearls|strawberry|passion\s+fruit|floor\s+gap|fixer\s+tool|earrings?|necklace|jewelry|jordan\s+craig"
    r"|sunglasses?|eyewear|swimsuit|bikini|swim\s+trunks?|maternity"
    r"|hipster\s+bottom|swim\s+bottom|swim\s+top|bralette|becca|racerback\s+bra"
    r"|loafers?|oxfords?|derby|brogues?|pumps?|slingback|heels?|stiletto|mules?|wedges?|espadrilles?|moccasins?|boat\s+shoes?"
    r"|pool\s+slides?|fisherman\s+sandals?"
    r"|cleats?|spikes?|futsal|golf\s+shoes?|firm\s+ground|artificial\s+ground"
    # Basketball shoes & lines
    r"|basketball|hoops|trae\s*(?:young|unlimited|[123])|d\.?o\.?n\.?\s*issue|harden\s*(?:vol|stepback|volume)|dame\s*(?:\d|x|certified)"
    r"|ae\s*1|anthony\s+edwards|fear\s*of\s*god\s*athletics|fog\s*athletics|exhibit\s*(?:select|a|b)|mad\s*iiinfinity|nova\s*iiinfinity|jabbar"
    r"|kyrie|lebron|witness\s*[5-9]|kd\s*(?:1[0-9]|trey)|kevin\s+durant|giannis|zoom\s+freak|immortality\s*[2-5]|ja\s*[123]|luka\s*(?:[1-4]|\.?77)|zion\s*[1-4]|tatum\s*[1-4]|book\s*1|sabrina\s*[1-3]|kobe|g\.?t\.?\s*(?:cut|jump|hustle)"
    r"|mb\.?\s*0[1-5]|lamelo|all-?pro\s*nitro|scoot\s*(?:zero|henderson)|stewie\s*[1-4]|curry\s*(?:\d+|flow|splash)|two\s*wxy|kawhi\s*[1-4]"
    # Niche sport & pure running / outlet weirdos
    r"|tennis|barricade|courtjam|avacourt|ubersonic|soccer|turf|mahomes|dropset|metcon|romaleos|taekwondo|track\s+shoes?|rival\s+sprint|volleyball"
    r"|pickleball|matcontrol|matflex|snapdown|aggressor|dan\s+gable|jb\s+elite|gel-?renma|upcourt|gel-?rocket|gel-?tactic|netburner|sky\s+elite|softball|baseball|sweep\s*\d|wave\s+lightning|wave\s+momentum|suede\s+mayu"
    r"|ski\s+poles?|ski\s+bindings?|snowboards?|snowboard\s+boots?|ski\s+boots?|wakeboards?|surfboards?|wetsuits?|goggles|sleeping\s+bags?|camp\s+stoves?|kayaks?|paddleboards?|cycling\s+shoes?"
    r"|ultra\s*boost\s*(?:light|5x?|2[123])|alphaboost|pureboost|puma\s+transport|transport\s+running"
    r"|yeezy|yzy|qntm|foam\s*r(?:unner|nnr)|knit\s*r(?:unner|nr)|bsktbl"
    r"|mostro|rocket\s+league|cunning|palermo\s+elevata|adifom|superskate|zx\s*750|italia\s*70s|bw\s*army"
    # Cardholders & tiny junk accessories
    r"|card\s*holders?|cardholders?|card\s*cases?|key\s*fobs?|keychains?|key\s*chains?|coin\s*(?:purse|pouch)|lanyards?"
    r"|shoe\s*laces?|shoelaces?|flat\s*laces?|insoles?|leg\s*sleeves?|arm\s*sleeves?|shin\s*guards?|knee\s*pads?|headbands?|wristbands?"
    r"|neck\s*ties?|bow\s*ties?|(?<!no-)(?<!no\s)ties?|tie\s*(?:bar|clip|pin|set)|pocket\s*squares?|cummerbunds?|cufflinks?|ascots?|cravats?|suspenders|handkerchiefs?"
    # NBA / team sports fan merch & novelty
    r"|nba|wnba|nfl|mlb|nhl|ncaa|name\s*&\s*number|name\s+and\s+number|foam\s+finger|swingman|jersey\s+shorts|finals\s+graphic"
    r"|nikola\s+jokic|jokic|kd2|knicks|nuggets|lakers|celtics|warriors|pride"
    # Women's skirts / blouses / tank tops
    r"|skirts?|miniskirts?|skorts?|blouses?|chiffon|camisoles?|bodysuits?|rompers?|jumpsuits?|tunics?|halter|tube\s+top|crop\s+top|tank\s+tops?|rib\s+tank|tie\s+neck|drape\s+neck|cowl\s+neck|matte\s+satin|satin\s+top"
    r")\b",
    re.IGNORECASE,
)
MICRO_SHOE_SIZE_RE = re.compile(r"\bsize\s*[1-5](?:\.5)?\s*[md]\b", re.IGNORECASE)
ZAPPOS_DRESS_BRANDS = {
    "calvin klein", "tommy hilfiger", "guess", "michael kors", "coach", "kate spade",
    "marc jacobs", "hugo boss", "polo ralph lauren", "armani exchange", "emporio armani", "lacoste",
}
NON_DRESS_HINT_RE = re.compile(
    r"\b(?:jacket|coat|puffer|vest|hoodie|fleece|sweatshirt|sweater|shirt|tee|polo|pants|jeans|shorts|joggers|boxer|brief|underwear|sneaker|runner|trainer|slide|clog|boot|bag|handbag|tote|crossbody|satchel|backpack|wallet|clutch|cap|hat|beanie)\b",
    re.IGNORECASE,
)
# Any dress (Dress, Sweaterdress, Shirtdress, Minidress, gowns, Nike "Tank DRS"...) — keep men's dress shirts/pants.
DRESS_TITLE_RE = re.compile(
    r"\b(?:gowns?|(?!(?:ad|un)dress)\w*dress(?:es)?\b"
    r"(?!\s*(?:shirts?|pants?|trousers?|slacks|socks?|belts?|watch(?:es)?|shoes?|boots?|sandals?))"
    r"|(?:tank|rib|knit|jersey|fleece|polo|mesh|midi|mini|maxi|slip|tee|shirt|chill|nsw)\s+drs\b"
    r"|drs(?=\s*\(|\s*$))",
    re.IGNORECASE,
)
YOUTH_EXPORT_RE = re.compile(
    r"\b(?:kids?'?s?|youth|toddlers?|infants?|newborn|little[\s-]?kids?'?|big[\s-]?kids?'?|preschool|pre-school|grade[\s-]?school|boys?'?s?|girls?'?s?|juniors?'?|nkb|nkg|jdb|jdg|baby(?!\s*blue))\b",
    re.IGNORECASE,
)
USD_PRICE_RE = re.compile(r"\$\d+(?:\.\d{1,2})?")
_EXP_SKU_NIKE_RE = re.compile(r"\b([A-Z]{2}\d{4}-\d{3})\b", re.IGNORECASE)
_EXP_SKU_ADIDAS_RE = re.compile(r"\b([A-Z]{2}\d{4})\b", re.IGNORECASE)
_EXP_SKU_PUMA_RE = re.compile(r"\b([34]\d{5}-\d{2}|[34]\d{7})\b")
_EXP_SKU_IGNORE = ("SB", "US", "UK", "EU", "XL", "XS", "XX", "ID")

TITLE_INLINE_NOISE_RE = re.compile(
    r"\b(?:further\s+reduced|add\s+to\s+(?:bag|cart)|quick\s+(?:view|add|shop)|new\s+to\s+sale|to\s+sale"
    r"|shop\s+now|final\s+sale|selling\s+fast|top\s+rated|just\s+dropped|online\s+exclusive|member\s+exclusive)\b",
    re.IGNORECASE,
)
TITLE_COLOR_COUNT_RE = re.compile(r"\+\s*\d+\s*(?:colors?|more)\b", re.IGNORECASE)
TITLE_STANDALONE_PLUS_NUM_RE = re.compile(r"(?:^|\s)\+\s*\d+(?=\s|$)")
TITLE_SWATCH_RUN_RE = re.compile(r"(?:^|\s)(?:[1-9]\s+){2,8}[1-9](?=\s|$)")
TITLE_LEADING_PRICE_RE = re.compile(r"^\$\d+(?:\.\d{1,2})?\s*[:\-–|]\s*")
TITLE_TRAILING_PRICE_LABEL_RE = re.compile(
    r"(?:\s+\b(?:was|now|orig(?:inal)?|sale\s+price|sale|reg(?:ular)?|save|price\s+reduced(?:\s+to)?)\b)+\s*$",
    re.IGNORECASE,
)
TITLE_RATING_RE = re.compile(r"(?:^|\s)\d(?:\.\d)?\s*\(\d[\d,]*\)(?=\s|$)")
TITLE_DUP_WORD_RE = re.compile(r"\b([A-Za-z][A-Za-z'&-]{1,20})\s+\1\b", re.IGNORECASE)


def _extract_export_skus(title: str, url: str) -> set[str]:
    path_slug = urlparse(url.strip()).path.replace("/", " ").replace("_", " ") if url else ""
    blob = f"{title or ''} {path_slug}"
    skus: set[str] = set()
    for m in _EXP_SKU_NIKE_RE.findall(blob):
        skus.add(m.upper())
    for m in _EXP_SKU_ADIDAS_RE.findall(blob):
        c = m.upper()
        if not c.startswith(_EXP_SKU_IGNORE):
            skus.add(c)
    for m in _EXP_SKU_PUMA_RE.findall(blob):
        skus.add(m.replace("-", ""))
    return skus


def _parse_usd_float(raw) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw) if raw > 0 else None
    m = re.search(r"(\d+(?:\.\d{1,2})?)", str(raw).replace(",", ""))
    return float(m.group(1)) if m else None


def clean_deal_title(title: str, brand: str = "") -> str:
    """Strip storefront UI/scraping artifacts so every catalog title looks clean and curated."""
    s = (title or "").strip()
    if not s:
        return ""
    s = TITLE_LEADING_PRICE_RE.sub("", s)
    s = TITLE_INLINE_NOISE_RE.sub(" ", s)
    s = TITLE_COLOR_COUNT_RE.sub(" ", s)
    s = TITLE_STANDALONE_PLUS_NUM_RE.sub(" ", s)
    s = TITLE_SWATCH_RUN_RE.sub(" ", s)
    s = TITLE_RATING_RE.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip(" -|•,:")
    s = TITLE_TRAILING_PRICE_LABEL_RE.sub("", s).strip(" -|•,:")
    s = TITLE_DUP_WORD_RE.sub(r"\1", s)
    # Normalize ALL-CAPS leading brand prefix (e.g. "MICHAEL KORS Nolita..." -> "Michael Kors Nolita...")
    brand_clean = (brand or "").strip()
    if brand_clean and len(brand_clean) >= 3 and s.upper().startswith(brand_clean.upper() + " "):
        lead = s[:len(brand_clean)]
        if lead.isupper() and not brand_clean.isupper():
            s = brand_clean + s[len(brand_clean):]
    s = re.sub(r"\s+", " ", s).strip(" -|•,:")
    return s


def normalize_image_url(raw_img: str | None) -> str:
    """Return a clean http(s) image URL or empty string if missing/placeholder."""
    img = (raw_img or "").strip()
    if not img or not re.match(r"^https?://", img, re.IGNORECASE):
        return ""
    low = img.lower()
    if any(bad in low for bad in (".svg", "spacer", "blank.gif", "placeholder", "1x1")):
        return ""
    if "calvinklein.scene7.com" in low:
        if "fmt=webp" in low:
            img = re.sub(r"fmt=webp", "fmt=jpeg", img, flags=re.IGNORECASE)
        elif "?" not in img:
            img = f"{img}?wid=600&fmt=jpeg"
    return img


def is_non_us(title: str, url: str, brand: str = "", price=None, orig_price=None) -> bool:
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    path = parsed.path.lower()
    slug_text = path.replace("-", " ").replace("/", " ")
    if (
        "£" in title
        or "€" in title
        or NON_US_TITLE_RE.search(title)
        or JUNK_TITLE_RE.search(title)
        or JUNK_TITLE_RE.search(slug_text)
        or DRESS_TITLE_RE.search(title)
        or YOUTH_EXPORT_RE.search(title)
        or YOUTH_EXPORT_RE.search(slug_text)
        or MICRO_SHOE_SIZE_RE.search(title)
    ):
        return True
    if any(host.endswith(t) for t in NON_US_TLDS):
        return True
    if any(d in host for d in NON_US_DOMAINS) or any(d in host for d in BLOCKED_AGGREGATOR_DOMAINS) or "saucony.com" in host or "drmartens.com" in host:
        return True
    if any(host == d or host.endswith("." + d) for d in ("coach.com", "coachoutlet.com", "michaelkors.com")):
        return True
    if path.endswith("/search") or "/search/" in path or "/search?" in url.lower() or "search.php" in path:
        return True
    if "dkny" in url.lower() or re.search(r"\bdkny\b", title, re.IGNORECASE):
        return True
    if any(m in path for m in NON_US_PATHS):
        return True
    brand_low = brand.strip().lower()
    if brand_low in ("reebok", "saucony", "dkny", "donna karan", "dr. martens", "dr martens", "doc martens", "coach", "michael kors", "old navy", "gap", "zara", "h&m", "mango"):
        return True
    if brand_low == "jordan" and re.search(r"\b(?:becca|hipster|bikini|swim|bottom|bra)\b", title, re.IGNORECASE):
        return True
    if brand_low == "crocs" and re.search(r"\b(?:tote|bag|backpack)\b", title, re.IGNORECASE):
        return True
    if ("zappos.com" in host or "6pm.com" in host) and brand_low in ZAPPOS_DRESS_BRANDS:
        if not NON_DRESS_HINT_RE.search(f"{title} {slug_text}"):
            return True
    # Guard against inflated 3P marketplace MSRPs & overpriced non-steals (e.g. $50+ Levi's jeans, $40+ wallets, $90+ regular shoes/bags)
    p_val = _parse_usd_float(price)
    o_val = _parse_usd_float(orig_price)
    if p_val:
        t_low = title.lower()
        if brand_low == "crocs" and p_val > 42.0 and not re.search(r"\b(?:pollex|salehe|mega\s*crush)\b", t_low):
            return True
        if brand_low == "on running" and o_val and o_val > 235.0 and p_val > 125.0:
            return True
        if re.search(r"\b(?:wallets?|wristlets?|clutches?)\b", t_low) and p_val > 32.0:
            return True
        if re.search(r"\b(?:handbags?|tote\s*bags?|totes?|crossbody|shoulder\s*bags?|satchels?|backpacks?|purses?|nolita|tabby|rowan|klare|mercer|jet\s*set)\b", t_low) and p_val > 85.0:
            return True
        if re.search(r"\b(?:tees?|t-?shirts?|polos?|shorts?|jorts?)\b", t_low) and p_val > 28.0:
            return True
        if re.search(r"\b(?:jeans?|denim)\b", t_low) and not re.search(r"\b(?:jacket|coat|trucker|sherpa|shorts?|jorts?)\b", t_low) and p_val > 42.0:
            return True
        if re.search(r"\b(?:hoodies?|sweatshirts?|crewnecks?|joggers?|sweatpants?|track\s*pants?|pants?)\b", t_low) and p_val > 46.0:
            return True
        if re.search(r"\b(?:shoes?|sneakers?|trainers?|boots?|clogs?|runners?|footwear|air\s*force|air\s*max|dunk|shox|samba|campus|forum|superstar|stan\s*smith|mafate|cloudhorizon)\b", t_low) and p_val > 100.0:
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


def main() -> None:
    if not SUPABASE_URL or not SUPABASE_KEY:
        print("SUPABASE_URL / SUPABASE_KEY not set, skipping docs/deals.json export.")
        sys.exit(0)

    from supabase import create_client

    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    try:
        rows = (
            sb.table("posted_deals")
            .select("id,title,brand,url,discount_pct,image_url,price,orig_price,created_at")
            .not_.is_("url", "null")
            .order("created_at", desc=True)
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
            .order("created_at", desc=True)
            .limit(800)
            .execute()
            .data
            or []
        )

    clean = []
    seen = set()
    seen_skus: set[tuple[str, str]] = set()
    brand_counts: dict[str, int] = {}
    MAX_PER_BRAND = 12
    nr_count = 0
    MAX_NORDSTROMRACK = 6
    nr_cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    for r in rows:
        raw_title = (r.get("title") or "").strip()
        url = (r.get("url") or "").strip()
        brand = (r.get("brand") or "").strip() or "Fashion"
        if not raw_title or not url or not url.startswith("http") or raw_title.startswith(("[DEAD]", "[FLASH]")):
            continue
        is_nr = "nordstromrack.com" in url.lower()
        if is_nr:
            if nr_count >= MAX_NORDSTROMRACK:
                continue
            created_raw = (r.get("created_at") or "").strip()
            if created_raw:
                try:
                    created_dt = datetime.fromisoformat(created_raw.replace("Z", "+00:00"))
                    if created_dt.tzinfo is None:
                        created_dt = created_dt.replace(tzinfo=timezone.utc)
                    if created_dt < nr_cutoff:
                        continue
                except ValueError:
                    pass
        if is_non_us(raw_title, url, brand, price=r.get("price"), orig_price=r.get("orig_price")):
            continue
        img = normalize_image_url(r.get("image_url"))
        if not img:
            continue
        title = clean_deal_title(raw_title, brand)
        if len(title) < 4:
            continue
        key = (brand.lower(), title.lower()[:60])
        if key in seen:
            continue
        row_skus = _extract_export_skus(raw_title, url)
        if any((brand.lower(), sk) in seen_skus for sk in row_skus):
            continue
        if brand_counts.get(brand.lower(), 0) >= MAX_PER_BRAND:
            continue
        seen.add(key)
        for sk in row_skus:
            seen_skus.add((brand.lower(), sk))
        brand_counts[brand.lower()] = brand_counts.get(brand.lower(), 0) + 1
        if is_nr:
            nr_count += 1
        orig_raw = r.get("orig_price")
        orig_price = str(orig_raw).strip() if orig_raw is not None else ""
        clean.append({
            "id": r.get("id"),
            "title": title,
            "brand": brand,
            "url": url,
            "discount_pct": r.get("discount_pct"),
            "image_url": img,
            "price": format_price(r.get("price"), raw_title),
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
        EXCLUDED_PROMO_BRANDS = {
            "asos", "oldnavy", "old navy", "gap", "gapfactory", "coach",
            "coachoutlet", "michael kors", "michaelkors", "dr. martens",
            "dr martens", "zara", "h&m", "mango",
        }
        for pr in p_rows:
            brand_p = (pr.get("brand") or "").strip()
            code_p = (pr.get("code") or "").strip().upper()
            brand_key = brand_p.lower()
            if brand_p and code_p and brand_key not in EXCLUDED_PROMO_BRANDS and code_p not in ("CLEAR_THE_RACK", "AUTO_CART"):
                brand_label = f"{brand_p.title()} (Women's)" if re.search(r"WOMEN|WMN|LADIES", code_p) else brand_p.title()
                promos.append({
                    "brand": brand_label,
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


if __name__ == "__main__":
    main()
