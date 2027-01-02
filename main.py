import asyncio
import base64
import calendar
import email
import html
import imaplib
import json
import logging
import os
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter, deque
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from email.header import decode_header
from email.message import Message
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse
try:
    from zoneinfo import ZoneInfo
    KYIV_TZ = ZoneInfo("Europe/Kyiv")
except Exception:
    KYIV_TZ = timezone(timedelta(hours=2))

import aiohttp
import feedparser
from aiogram import Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from aiohttp import web
from curl_cffi.requests import AsyncSession
from dotenv import load_dotenv
from supabase import Client, create_client

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("usa_drop_radar")

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
GAS_PROXY_URL = os.getenv("GAS_PROXY_URL")
EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")
IMAP_HOST = os.getenv("IMAP_HOST", "imap.ukr.net")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
ADMIN_USER_ID = int(os.getenv("ADMIN_USER_ID", "0"))
IMPACT_ACCOUNT_SID = os.getenv("IMPACT_ACCOUNT_SID", "").strip()
IMPACT_AUTH_TOKEN = os.getenv("IMPACT_AUTH_TOKEN", "").strip()
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "").strip()
SERPER_INTERVAL = int(os.getenv("SERPER_INTERVAL", "43200"))
RAKUTEN_CLIENT_ID = os.getenv("RAKUTEN_CLIENT_ID", "").strip()
RAKUTEN_CLIENT_SECRET = os.getenv("RAKUTEN_CLIENT_SECRET", "").strip()
RAKUTEN_SID = os.getenv("RAKUTEN_SID", "").strip()
RAKUTEN_ENABLED = os.getenv("RAKUTEN_ENABLED", "0") == "1"
RAKUTEN_VERIFY_IN_GH = os.getenv("RAKUTEN_VERIFY_IN_GH", "0") == "1"
EBAY_CLIENT_ID = os.getenv("EBAY_CLIENT_ID", "").strip()
EBAY_CLIENT_SECRET = os.getenv("EBAY_CLIENT_SECRET", "").strip()

RADAR_STANDARD_INTERVAL = int(os.getenv("RADAR_STANDARD_INTERVAL", "300"))
RADAR_REDDIT_INTERVAL = int(os.getenv("RADAR_REDDIT_INTERVAL", "900"))
DIRECT_RADAR_INTERVAL = int(os.getenv("DIRECT_RADAR_INTERVAL", "2700"))
FAST_FLASH_INTERVAL = int(os.getenv("FAST_FLASH_INTERVAL", "180"))
FAST_RSS_INTERVAL = int(os.getenv("FAST_RSS_INTERVAL", "360"))
SLICKDEALS_BATCH_SIZE = int(os.getenv("SLICKDEALS_BATCH_SIZE", "5"))
SLICKDEALS_COOLDOWN_SEC = int(os.getenv("SLICKDEALS_COOLDOWN_SEC", "900"))
TRACKER_INTERVAL = int(os.getenv("TRACKER_INTERVAL", "10800"))
CROSS_SEARCH_INTERVAL = int(os.getenv("CROSS_SEARCH_INTERVAL", "21600"))
CROSS_SEARCH_SERPER_TTL = int(os.getenv("CROSS_SEARCH_SERPER_TTL", "86400"))
EMAIL_CHECK_INTERVAL = int(os.getenv("EMAIL_CHECK_INTERVAL", "180"))
MIN_DISCOUNT_PCT = int(os.getenv("MIN_DISCOUNT_PCT", "35"))
MAX_PRICE_NO_DISCOUNT_USD = float(os.getenv("MAX_PRICE_NO_DISCOUNT_USD", "45"))
SNIPER_FILTER_ENABLED = os.getenv("SNIPER_FILTER_ENABLED", "1") == "1"
RESALE_STRICT_MODE = os.getenv("RESALE_STRICT_MODE", "1") == "1"
RESALE_MIN_SCORE = int(os.getenv("RESALE_MIN_SCORE", "54"))
RESALE_LAST_RESORT_MIN_SCORE = int(os.getenv("RESALE_LAST_RESORT_MIN_SCORE", "68"))
RESALE_CUSTOMS_MAX_USD = float(os.getenv("RESALE_CUSTOMS_MAX_USD", "152"))
RESALE_EXPENSIVE_GATE_USD = float(os.getenv("RESALE_EXPENSIVE_GATE_USD", "62"))
UA_AIR_RATE_PER_KG = float(os.getenv("UA_AIR_RATE_PER_KG", "8.19"))
USER_SHOE_SIZE_US = os.getenv("USER_SHOE_SIZE_US", "13").strip()
UA_PRICE_CHECK_ENABLED = os.getenv("UA_PRICE_CHECK_ENABLED", "1") == "1"
UA_PRICE_CHECK_DAILY_LIMIT = int(os.getenv("UA_PRICE_CHECK_DAILY_LIMIT", "25"))
DEAL_DEDUP_DAYS = int(os.getenv("DEAL_DEDUP_DAYS", "7"))
MAX_DIRECT_PER_STORE = int(os.getenv("MAX_DIRECT_PER_STORE", "5"))
MAX_DIRECT_PER_BRAND = int(os.getenv("MAX_DIRECT_PER_BRAND", "5"))
MAX_DIRECT_PER_CYCLE = int(os.getenv("MAX_DIRECT_PER_CYCLE", "18"))
MAX_FAST_PER_CYCLE = int(os.getenv("MAX_FAST_PER_CYCLE", "8"))
MAX_RSS_AGE_DAYS = int(os.getenv("MAX_RSS_AGE_DAYS", "3"))
MIN_ACCESSORY_DISCOUNT_PCT = int(os.getenv("MIN_ACCESSORY_DISCOUNT_PCT", "55"))
STOREFRONT_URL = os.getenv("STOREFRONT_URL", "https://artdac-png.github.io/usa_drop_radar/").strip()
TALL_RADAR_ENABLED = os.getenv("TALL_RADAR_ENABLED", "1") == "1"
TALL_RADAR_INTERVAL = int(os.getenv("TALL_RADAR_INTERVAL", "14400"))
TALL_SERPER_INTERVAL = int(os.getenv("TALL_SERPER_INTERVAL", "43200"))
TALL_MAX_PRICE_USD = float(os.getenv("TALL_MAX_PRICE_USD", "50"))
TALL_ONLY_BLACK = os.getenv("TALL_ONLY_BLACK", "1") == "1"
TALL_TARGET_SIZES: list[str] = ["M Tall", "L Tall"]
TALL_BRANDS: set[str] = {
    "Nike",
    "Jordan",
    "Adidas",
    "Under Armour",
    "Puma",
    "New Balance",
    "The North Face",
    "Columbia",
    "Gap",
    "Old Navy",
}

if not all([BOT_TOKEN, SUPABASE_URL, SUPABASE_KEY]):
    raise RuntimeError("❌ Ошибка: Не заданы переменные окружения (BOT_TOKEN, SUPABASE_URL, SUPABASE_KEY)!")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
http_session: aiohttp.ClientSession | None = None
EXCHANGE_RATES: dict[str, float] = {}
BOT_USERNAME: str | None = None

DEFAULT_PRICE_PLACEHOLDER = "🔥 СМОТРЕТЬ НА САЙТЕ"
RSS_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; USADropRadarBot/2.1; +https://github.com/artdac-png/usa_drop_radar)",
    "Accept": "application/rss+xml, application/xml, application/atom+xml, text/xml;q=0.9, */*;q=0.8",
}

RECENT_CACHE_MAX = 4000
DEAD_DEAL_TTL_SECONDS = 48 * 3600
RECENT_DEAL_IDS: deque[str] = deque(maxlen=RECENT_CACHE_MAX)
RECENT_DEAL_IDS_SET: set[str] = set()
RECENT_TITLES: deque[str] = deque(maxlen=RECENT_CACHE_MAX)
RECENT_TITLES_SET: set[str] = set()
# deal_id / title -> (price_str, timestamp, is_dead)
RECENT_DEAL_CACHE: dict[str, tuple[str | None, float, bool]] = {}
RECENT_TITLE_CACHE: dict[str, tuple[str | None, float, bool]] = {}

# Today's active store/brand promo codes (TTL = 24h), populated from RSS coupon feeds & store pages
PROMO_TTL_SECONDS = 86400
ACTIVE_STORE_PROMOS: dict[str, dict] = {}
_NIKE_OFFICIAL_PROMO_ABSENT_TS: float = 0.0
FLASH_SALE_ALERT_CACHE: dict[str, float] = {}
NOTIFIED_PROMOS: set[tuple[int, str, str]] = set()
_TRACKED_ITEMS_CACHE: dict[str, object] = {"ts": 0.0, "items": []}
NOTIFIED_TRACKED_ALTS: dict[tuple[int, str], tuple[float, float]] = {}
_LAST_SERPER_ITEM_TS: dict[int, float] = {}
_RAKUTEN_TOKEN_CACHE: dict[str, object] = {"token": None, "exp": 0.0}
PENDING_EMAIL_PROMOS: dict[str, dict] = {}
EMAIL_PROMO_SEQ = 0
BOT_START_TS = time.time()
LAST_DIGEST_DATE: str | None = None

QUIET_START_HOUR = int(os.getenv("QUIET_START_HOUR", "23"))
QUIET_END_HOUR = int(os.getenv("QUIET_END_HOUR", "8"))
DIGEST_HOUR = int(os.getenv("DIGEST_HOUR", "20"))

EMAIL_SERVICE_STOP_WORDS = (
    "order confirmation", "your order", "has shipped", "out for delivery",
    "has been delivered", "tracking number", "return label", "refund processed",
    "reset your password", "password reset", "verification code", "verify your email",
    "security alert", "sign-in attempt", "invoice #", "receipt for your",
    "your cart is waiting", "left something in your cart", "left in your cart",
    "still in your bag", "complete your purchase",
)


class BotState(StatesGroup):
    waiting_for_url = State()
    waiting_for_sizes = State()
    waiting_for_alert_keyword = State()
    waiting_for_search_query = State()


BRAND_ALIASES: list[tuple[str, str]] = [
    ("jordan", "Jordan"),
    ("air jordan", "Jordan"),
    ("nike", "Nike"),
    ("adidas", "Adidas"),
    ("puma", "Puma"),
    ("new balance", "New Balance"),
    ("under armour", "Under Armour"),
    ("converse", "Converse"),
    ("lacoste", "Lacoste"),
    ("polo ralph lauren", "Polo Ralph Lauren"),
    ("ralph lauren", "Polo Ralph Lauren"),
    ("tommy hilfiger", "Tommy Hilfiger"),
    ("tommy jeans", "Tommy Hilfiger"),
    ("calvin klein", "Calvin Klein"),
    ("calvin", "Calvin Klein"),
    ("armani exchange", "Armani Exchange"),
    ("a|x armani", "Armani Exchange"),
    ("a|x", "Armani Exchange"),
    ("emporio armani", "Emporio Armani"),
    ("ea7", "Emporio Armani"),
    ("giorgio armani", "Emporio Armani"),
    ("armani", "Armani Exchange"),
    ("guess", "Guess"),
    ("michael kors", "Michael Kors"),
    ("kors", "Michael Kors"),
    ("kate spade", "Kate Spade"),
    ("marc jacobs", "Marc Jacobs"),
    ("karl lagerfeld", "Karl Lagerfeld"),
    ("levi's", "Levi's"),
    ("levis", "Levi's"),
    ("levi", "Levi's"),
    ("hugo boss", "Hugo Boss"),
    ("carhartt wip", "Carhartt"),
    ("carhartt", "Carhartt"),
    ("timberland", "Timberland"),
    ("columbia", "Columbia"),
    ("patagonia", "Patagonia"),
    ("arc'teryx", "Arc'teryx"),
    ("arcteryx", "Arc'teryx"),
    ("dr. martens", "Dr. Martens"),
    ("dr martens", "Dr. Martens"),
    ("doc martens", "Dr. Martens"),
    ("crocs", "Crocs"),
    ("birkenstock", "Birkenstock"),
    ("stussy", "Stussy"),
    ("stüssy", "Stussy"),
    ("fear of god", "Fear of God"),
    ("champion", "Champion"),
    ("vans", "Vans"),
    ("coach", "Coach"),
    ("zara", "Zara"),
    ("mango", "Mango"),
    ("massimo dutti", "Massimo Dutti"),
    ("massimo", "Massimo Dutti"),
    ("h&m", "H&M"),
    ("h m", "H&M"),
    ("hm", "H&M"),
    ("asics", "Asics"),
    ("salomon", "Salomon"),
    ("solomon", "Salomon"),
    ("mizuno", "Mizuno"),
    ("hoka", "Hoka"),
    ("on running", "On Running"),
    ("onrunning", "On Running"),
    ("on-running", "On Running"),
    ("the north face", "The North Face"),
    ("north face", "The North Face"),
    ("tnf", "The North Face"),
    ("ugg", "UGG"),
    ("joes new balance", "New Balance"),
    ("joe's new balance", "New Balance"),
    ("gap", "Gap"),
    ("old navy", "Old Navy"),
]

# Mass-market / unwanted brands with near-zero resale margin in Ukraine after US shipping (Gap/Old Navy still active in personal Tall radar)
RESALE_EXCLUDED_BRANDS: set[str] = {"Old Navy", "Gap", "Zara", "H&M", "Mango", "Dr. Martens", "Coach", "Michael Kors"}

COMPILED_BRANDS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b" + re.escape(alias) + r"\b", re.IGNORECASE), canonical)
    for alias, canonical in BRAND_ALIASES
]

ON_RUNNING_MODEL_RE = re.compile(
    r"\bon\s+(?:(?:men'?s?|women'?s?|wmns|unisex)\s+)?(?:cloud[a-z0-9]*|the\s+roger|roger\s+(?:advantage|spin|pro|centre))\b",
    re.IGNORECASE,
)

EXCLUDE_STOP_WORDS = [
    "reebok", "saucony", "dr. martens", "dr martens", "doc martens", "drmartens",
    "watch", "watches", "chronograph", "timepiece", "smartwatch", "quartz", "dial", "clock",
    "sunglasses", "sunglass", "eyewear", "eyeglasses", "reading glasses", "optical",
    "headphone", "headphones", "earbuds", "earphone", "headset", "speaker",
    "laptop", "tv", "television", "monitor", "phone", "smartphone", "audio",
    "amplifier", "soundbar", "drive", "ssd", "gpu", "cpu",
    "perfume", "fragrance", "cologne", "eau de", "parfum", "toilette", "edp", "edt",
    "giftset", "gift set", "body wash", "shower gel", "deodorant", "shampoo", "lotion", "cream", "soap", "skincare", "beauty",
    "earring", "earrings", "necklace", "bracelet", "jewelry", "jewellery", "jordan craig",
    "swim", "swimsuit", "swimwear", "bikini", "swim trunk", "swim trunks", "boardshort", "boardshorts", "maternity",
    "underwear", "boxer", "boxers", "boxer brief", "boxer briefs", "brief", "briefs", "trunk", "trunks",
    "jockstrap", "jockstraps", "thong", "thongs", "g-string", "panty", "panties", "hipster", "cheeky",
    "boyshort", "boyshorts", "tanga", "lingerie", "intimate", "intimates", "shapewear",
    "bra", "bras", "bralette", "bralettes", "sports bra", "bandeau", "bustier", "corset", "chemise",
    "undershirt", "undershirts", "a-shirt", "long johns", "thermal bottom", "thermal underwear",
    "pajama", "pajamas", "pyjama", "pyjamas", "pj", "pjs", "sleep", "sleepwear", "sleepshirt",
    "sleep shirt", "sleep short", "sleep shorts", "sleep pant", "sleep pants", "sleep jogger",
    "sleep joggers", "sleep tee", "sleep set", "nightgown", "nightshirt", "nightwear", "nightie",
    "robe", "bathrobe", "dressing gown", "housecoat", "loungewear", "lounge pant", "lounge pants",
    "lounge short", "lounge shorts", "lounge jogger", "lounge joggers", "lounge tee", "lounge set",
    "lounge top", "lounge hoodie",
    "kids", "kid's", "kid", "toddler", "toddlers", "infant", "infants", "newborn", "youth",
    "baby", "babygap", "gapkids", "gap kids", "child", "children", "junior", "juniors",
    "boy", "boys", "boy's", "girl", "girls", "girl's", "teen", "teens",
    "little kid", "little kids", "big kid", "big kids", "crib", "2t", "3t", "4t", "5t",
    "gs", "ps", "td", "preschool", "pre-school", "grade school",
    "expired", "dead deal", "sold out", "deal ended", "ended", "no longer available",
    "lokal", "in-store only", "in store only", "ymmv", "free store pickup", "store pickup only", "pickup only", "curbside pickup",
    "keyboard", "wagon", "gaming", "computer", "mouse", "toy", "toys", "tool", "tools", "fixer", "floor", "kitchen", "vacuum", "printer",
    "controller", "nintendo", "switch", "playstation", "ps5", "ps4", "xbox", "mario", "luigi", "lego", "console",
    "coffee", "coffeeware", "nespresso", "starbucks", "espresso", "tea", "boba", "pearls", "strawberry", "passion fruit", "syrup", "juice", "smoothie", "flavor", "flavored", "snack", "snacks", "grocery", "food", "candy", "chocolate",
    "mattress", "pillow", "furniture", "bedding", "blanket", "towel", "luggage", "suitcase",
    "water bottle", "bottle", "hydro flask", "tumbler", "mug", "thermos", "flask",
    "block heel", "heel", "heels", "stiletto", "kitten heel", "platform heel", "western boot", "cowboy",
    "loafer", "loafers", "penny loafer", "oxford", "oxfords", "derby", "brogue", "brogues", "monk strap",
    "dress shoe", "dress shoes", "dress boot", "dress boots", "pump", "pumps", "slingback",
    "ballet flat", "ballet flats", "flats", "mary jane", "mule", "mules", "wedge", "wedges",
    "espadrille", "espadrilles", "peep toe", "pointed toe", "moccasin", "moccasins",
    "boat shoe", "boat shoes", "driving shoe", "driving shoes", "chelsea boot", "chelsea boots",
    "knee high", "thigh high", "ankle strap", "strappy sandal", "dress sandal", "chukka",
    "pool slide", "pool slides", "fisherman sandal", "fisherman sandals",
    "cleat", "cleats", "soccer cleat", "soccer cleats", "football cleat", "football cleats",
    "baseball cleat", "baseball cleats", "lacrosse cleat", "track spike", "track spikes", "spike", "spikes", "cloudspike",
    "golf shoe", "golf shoes", "spikeless golf", "bowling shoe", "cycling shoe", "turf shoe",
    "firm ground", "artificial ground", "indoor soccer", "futsal",
    # Basketball, Yeezy & niche sports footwear/equipment excluded per user preference
    "basketball", "mostro", "yeezy", "yzy", "qntm", "foam runner", "foam rnnr", "knit runner", "knit rnr", "bsktbl",
    "tennis", "barricade", "courtjam", "avacourt", "ubersonic", "defiant speed", "vapor pro", "vapor lite",
    "gp challenge", "court ff", "gel-resolution", "solution speed", "gel-dedicate", "wave exceed", "wave enforce",
    "soccer", "turf", "mahomes", "copa mundial", "copa pure", "predator", "mercurial", "tiempo",
    "phantom gx", "phantom luna", "ultra ultimate", "future ultimate", "king ultimate",
    "dropset", "metcon", "romaleos", "savaleos", "adipower", "powerlift", "taekwondo",
    "wrestling", "boxing", "track shoe", "track shoes", "rival sprint", "rival distance", "rival multi", "volleyball",
    "pickleball", "matcontrol", "matflex", "snapdown", "aggressor", "dan gable", "jb elite", "gel-renma",
    "upcourt", "gel-rocket", "gel-tactic", "netburner", "sky elite", "softball", "baseball",
    "wave lightning", "wave momentum", "wave luminous", "wave dimension", "cyclone speed", "suede mayu",
    # Cardholders & tiny low-resale accessories
    "cardholder", "cardholders", "card holder", "card holders", "card case", "card cases",
    "key fob", "keychain", "key chain", "keyring", "key ring", "coin purse", "coin pouch",
    "id holder", "id case", "badge holder", "lanyard", "lanyards", "bag charm", "bag charms",
    "jibbitz", "shoe charm", "shoe charms", "charms",
    "shoe lace", "shoe laces", "shoelace", "shoelaces", "flat lace", "flat laces", "insole", "insoles", "shoe tree",
    "leg sleeve", "leg sleeves", "arm sleeve", "arm sleeves", "calf sleeve", "compression sleeve",
    "knee pad", "knee pads", "elbow pad", "shin guard", "shin guards", "mouthguard",
    "headband", "wristband", "sweatband", "scrunchie",
    "necktie", "neckties", "neck tie", "neck ties", "bowtie", "bowties", "bow tie", "bow ties",
    "tie bar", "tie clip", "tie pin", "tie set", "pocket square", "pocket squares",
    "cummerbund", "cufflink", "cufflinks", "ascot", "cravat", "suspenders", "handkerchief", "handkerchiefs",
    # NBA / team sports fan merch & low-demand novelty tees
    "nba", "wnba", "nfl", "mlb", "nhl", "ncaa", "name & number", "name and number", "foam finger",
    "swingman", "replica jersey", "game jersey", "player tee", "player t-shirt",
    "nikola jokic", "jokic", "kevin durant", "knicks", "nuggets", "pride",
    # DKNY & women's dresses / skirts / blouses / tank tops (low resale liquidity in UA)
    "dkny", "donna karan",
    "gown", "gowns", "ball gown", "evening gown", "sundress", "sundresses",
    "skirt", "skirts", "miniskirt", "mini skirt", "midi skirt", "maxi skirt", "skort", "skorts",
    "blouse", "blouses", "chiffon", "camisole", "cami", "bodysuit", "bodysuits",
    "romper", "rompers", "jumpsuit", "jumpsuits", "playsuit", "tunic", "peplum",
    "halter", "tube top", "crop top", "cropped top", "tank top", "tank tops", "rib tank", "ribbed tank",
    "tie neck", "drape neck", "cowl neck", "ruffle", "lace trim",
    "satin top", "satin shirt", "satin pant", "satin pants", "wrap top", "wrap skirt",
    "shrug", "bolero", "kimono", "kaftan", "sarong",
    "pet", "dog", "cat", "vitamin", "supplement", "protein", "diaper", "stroller", "tire",
    "battery", "charger", "cable", "router", "digital camera", "security camera", "dash camera", "action camera", "webcam", "camera lens", "lens", "drone", "guitar", "pedal",
    "dehumidifier", "frigidaire", "air filter", "appliance", "heater", "cooler", "fridge", "refrigerator", "washing", "dryer", "microwave", "oven", "blender",
    "ski poles", "ski pole", "ski bindings", "ski binding", "snowboard", "snowboards",
    "snowboard boot", "snowboard boots", "ski boot", "ski boots", "wakeboard", "surfboard",
    "wetsuit", "goggles", "snow goggles", "ski goggles", "sleeping bag", "camp stove",
    "kayak", "paddleboard", "bike frame", "bicycle", "cycling shoe", "cycling shoes",
]

# Any dress (Dress, Dresses, Sweaterdress, Shirtdress, Minidress, Slip Dress, Nike "Tank DRS"...) — but keep men's
# "dress shirt" / "dress pants" / "dress socks" etc. and ignore words like "address".
DRESS_PATTERN = (
    r"(?:(?!(?:ad|un)dress)\w*dress(?:es)?\b"
    r"(?!\s*(?:shirts?|pants?|trousers?|slacks|socks?|belts?|watch(?:es)?|shoes?|boots?|sandals?))"
    r"|(?:tank|rib|knit|jersey|fleece|polo|mesh|midi|mini|maxi|slip|tee|shirt|chill|nsw)\s+drs\b"
    r"|drs(?=\s*\(|\s*$))"
)

TIE_PATTERN = r"(?<!no-)(?<!no\s)ties?"

STOP_WORDS_REGEX = re.compile(
    r"\b(?:" + "|".join(re.escape(w) for w in EXCLUDE_STOP_WORDS) + r"|" + DRESS_PATTERN + r"|" + TIE_PATTERN + r")\b",
    re.IGNORECASE,
)

PRICE_GLITCH_RE = re.compile(
    r"\b(?:price\s*mistake|pricing\s*error|price\s*error|glitch|stackable|stacks?\s+with|double\s+stack|extra\s+(?:50|60|70|75)%)\b",
    re.IGNORECASE,
)

# High-velocity Slickdeals newest + popdeals + price-mistake RSS feeds (polled every FAST_RSS_INTERVAL = 6 min)
FAST_RSS_SOURCES = [
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=popdeals&searcharea=deals&searchin=first&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&forumchoice[]=9&q=shoes&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&forumchoice[]=9&q=jacket&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&forumchoice[]=9&q=price+mistake&rss=1"},
]

# 100% USA RSS sources focused on high-margin sneakers, apparel & bags for UA resale (sort=newest to catch early drops & price mistakes!)
STANDARD_RSS_SOURCES = [
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=shoebacca&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=levis&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=nike&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=jordan&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=calvin+klein&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=new+balance&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=joes+new+balance&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=adidas&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=puma&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=under+armour&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=asics&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=on+running&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=mizuno&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=hoka&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=salomon&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=armani&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=lacoste&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=hugo+boss&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=north+face&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=ugg&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=polo+ralph+lauren&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=timberland&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=columbia&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=crocs&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=patagonia&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=tommy+hilfiger&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=converse&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=6pm&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=shopsimon&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=zappos&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=sierra&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=nordstrom+rack&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://slickdeals.net/newsearch.php?mode=search&searcharea=deals&searchin=first&sort=newest&q=rei&rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://www.dealnews.com/c196/Clothing-Accessories/?rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://www.dealnews.com/c202/Clothing-Accessories/Shoes/?rss=1"},
    {"flag": "🇺🇸 [США / US]", "url": "https://sneakersteal.com/feed/"},
]

REDDIT_RSS_SOURCES = [
    {"flag": "🇺🇸 [США / US]", "url": "https://www.reddit.com/r/frugalmalefashion/.rss"},
    {"flag": "🇺🇸 [США / US]", "url": "https://www.reddit.com/r/frugalfemalefashion/.rss"},
    {"flag": "🇺🇸 [США / US]", "url": "https://www.reddit.com/r/SneakerDeals/.rss"},
]

NON_US_TLDS: tuple[str, ...] = (
    ".co.uk", ".uk", ".de", ".fr", ".es", ".it", ".pl", ".eu", ".nl", ".be",
    ".at", ".ch", ".ie", ".se", ".dk", ".no", ".cz", ".pt", ".ca", ".com.au", ".au",
)
NON_US_DOMAINS: tuple[str, ...] = (
    "hotukdeals.com", "mydealz.de", "chollometro.com", "dealabs.com",
    "pepper.it", "pepper.pl", "zalando.", "idealo.", "picksport.",
    "bestsecret.", "shoop.", "sportspar.", "aboutyou.", "snipes.",
    "asos.com", "endclothing.com", "sportsdirect.com", "mandmdirect.",
    "footasylum.", "size.co.uk", "schuh.co.uk", "johnlewis.com",
    "jdsports.co.uk", "very.co.uk", "flannels.com", "houseoffraser.",
    "debenhams.com", "breuninger.", "engelhorn.", "43einhalb.", "asphaltgold.",
    "amazon.co.uk", "amazon.de", "amazon.fr", "amazon.es", "amazon.it", "amazon.ca",
    "eu.puma.com", "uk.puma.com", "de.puma.com", "ca.puma.com",
    "adidas.co.uk", "adidas.de", "adidas.ca",
)
NON_US_PATH_MARKERS: tuple[str, ...] = (
    "/en-gb/", "/en_gb/", "/gb/", "/uk/", "/de-de/", "/de_de/", "/de/",
    "/fr-fr/", "/fr_fr/", "/es-es/", "/it-it/", "/pl-pl/", "/nl-nl/",
    "/en-eu/", "/eu/", "/en-ca/", "/en_ca/", "/fr-ca/",
)
NON_US_TITLE_RE = re.compile(
    r"(?:£|€|\[\s*(?:UK|EU|DE|FR|ES|IT|PL|CA|CAN|AU|AUS|IE|NL|BE|CH|AT|CB|BS)\s*\]"
    r"|\b(?:UK|EU|Europe|Canada|Australia)\s+only\b"
    r"|\b(?:GBP|EUR|CAD|AUD|PLN)\b"
    r"|\b(?:Rabatt|Versand|Gutschein|Laufschuhe?|Herrenschuhe|Damenschuhe|Größen|inkl\.|versandkostenfrei|Sofort-Cashback)\b)",
    re.IGNORECASE,
)


def is_non_us_deal(title: str, url: str = "", summary: str = "") -> bool:
    """Return True if the deal clearly targets UK, Europe, Canada, or another non-US storefront."""
    t = title or ""
    if "£" in t or "€" in t:
        return True
    if NON_US_TITLE_RE.search(t):
        return True
    if url:
        parsed = urlparse(url.strip())
        host = parsed.netloc.lower()
        path = parsed.path.lower()
        if any(host.endswith(tld) for tld in NON_US_TLDS):
            return True
        if any(dom in host for dom in NON_US_DOMAINS):
            return True
        if any(marker in path for marker in NON_US_PATH_MARKERS):
            return True
    if summary and ("$" not in t and "$" not in summary):
        if "£" in summary or "€" in summary:
            return True
    return False

PROMO_STOP_WORDS = {
    "CODE", "OFF", "FREE", "SHIP", "SHIPPING", "SITE", "SITEWIDE", "ONLY",
    "WITH", "HERE", "MORE", "CART", "DEAL", "SALE", "LINK", "PAGE", "THIS",
    "THAT", "FROM", "YOUR", "SAVE", "EXTRA", "APPLY", "CHECKOUT", "ONLINE",
}

MENU_BUTTONS = {
    "➕ Добавить ссылку",
    "📋 Мой список",
    "🔄 Проверить всё",
    "🔔 Алерты",
    "🏷 Бренды",
    "🔍 Поиск",
    "📏 Tall штаны",
    "💱 Курсы валют",
    "ℹ️ Помощь",
    "❌ Отмена",
}


async def db_exec(fn):
    """Run synchronous Supabase SDK calls in a worker thread to avoid blocking the event loop."""
    return await asyncio.to_thread(fn)


async def safe_update_tracked_item(item_id, fields: dict) -> None:
    """Update tracked_items gracefully; falls back to core columns if new migration columns aren't created yet."""
    try:
        await db_exec(lambda: supabase.table("tracked_items").update(fields).eq("id", item_id).execute())
    except Exception as e:
        core_fields = {k: v for k, v in fields.items() if k in ("last_price", "image_url", "title", "brand")}
        if core_fields and core_fields != fields:
            logger.warning("⚠️ Новые колонки tracked_items ещё не созданы в Supabase (%s). Обновляю базовые поля.", e)
            try:
                await db_exec(lambda: supabase.table("tracked_items").update(core_fields).eq("id", item_id).execute())
            except Exception as e2:
                logger.error("DB fallback update error: %s", e2)
        else:
            logger.error("DB update error: %s", e)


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


def remember_deal(
    deal_id: str,
    title: str,
    price: str | None = None,
    is_dead: bool = False,
    ts: float | None = None,
) -> None:
    entry_ts = float(ts) if ts is not None else time.time()
    for cache, dq, mirror_set, key in (
        (RECENT_DEAL_CACHE, RECENT_DEAL_IDS, RECENT_DEAL_IDS_SET, deal_id),
        (RECENT_TITLE_CACHE, RECENT_TITLES, RECENT_TITLES_SET, title),
    ):
        if not key:
            continue
        prev = cache.pop(key, None)
        kept_price = price if (price is not None or not prev or is_dead != prev[2]) else prev[0]
        cache[key] = (kept_price, entry_ts, bool(is_dead))
        while len(cache) > RECENT_CACHE_MAX:
            oldest_key = next(iter(cache))
            cache.pop(oldest_key, None)
            mirror_set.discard(oldest_key)
        if key not in mirror_set:
            if len(dq) == dq.maxlen:
                oldest = dq.popleft()
                mirror_set.discard(oldest)
            dq.append(key)
            mirror_set.add(key)


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r"&reg;|®|&trade;|™", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def esc(text: str | None) -> str:
    return html.escape(clean_text(text))


def brand_to_hashtag(brand: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", brand.upper())
    return f"#{cleaned}" if cleaned else "#DROP"


def brand_to_slug(brand: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (brand or "").lower())


CANONICAL_BRANDS: list[str] = list(dict.fromkeys(canonical for _alias, canonical in BRAND_ALIASES))
BRAND_SLUG_MAP: dict[str, str] = {}
for _alias, _canonical in BRAND_ALIASES:
    _c_slug = brand_to_slug(_canonical)
    if _c_slug:
        BRAND_SLUG_MAP[_c_slug] = _canonical
    _a_slug = brand_to_slug(_alias)
    if _a_slug:
        BRAND_SLUG_MAP[_a_slug] = _canonical


def resolve_brand_slug(raw: str) -> str | None:
    slug = brand_to_slug(raw)
    if not slug:
        return None
    if slug in BRAND_SLUG_MAP:
        return BRAND_SLUG_MAP[slug]
    raw_low = (raw or "").strip().lower()
    for canonical in CANONICAL_BRANDS:
        if canonical.lower() == raw_low:
            return canonical
    return None


def storefront_brand_url(brand: str | None = None) -> str:
    if not brand:
        return STOREFRONT_URL
    return f"{STOREFRONT_URL.rstrip('/')}/?brand={quote_plus(brand)}"


def find_matched_brand(text: str | None) -> str | None:
    if not text:
        return None
    if STOP_WORDS_REGEX.search(text):
        return None
    for pattern, canonical in COMPILED_BRANDS:
        if canonical == "Coach":
            # Avoid matching garment style 'Coach Jacket' / 'Coaches Jacket' from other brands
            scrubbed = re.sub(r"\bcoach(?:es)?\s+jackets?\b", " ", text, flags=re.IGNORECASE)
            if pattern.search(scrubbed):
                return canonical
        elif pattern.search(text):
            return canonical
    if ON_RUNNING_MODEL_RE.search(text):
        return "On Running"
    text_lower = text.lower()
    if "calvinklein" in text_lower:
        return "Calvin Klein"
    if "levi.com" in text_lower:
        return "Levi's"
    if "armaniexchange" in text_lower:
        return "Armani Exchange"
    if "hugoboss" in text_lower:
        return "Hugo Boss"
    if "underarmour" in text_lower:
        return "Under Armour"
    if "joesnewbalance" in text_lower:
        return "New Balance"
    return None


async def load_exchange_rates() -> None:
    global EXCHANGE_RATES
    if not http_session:
        return
    try:
        async with http_session.get(
            "https://open.er-api.com/v6/latest/USD",
            timeout=aiohttp.ClientTimeout(total=10),
        ) as resp:
            if resp.status == 200:
                data = await resp.json()
                if data.get("result") == "success":
                    rates = data["rates"]
                    EXCHANGE_RATES = {
                        "USD": 1.0,
                        "GBP": float(rates.get("GBP", 0.79)),
                        "EUR": float(rates.get("EUR", 0.92)),
                        "UAH": float(rates.get("UAH", 41.5)),
                    }
                    logger.info(
                        "💱 Курсы валют обновлены: 1 USD = %.2f UAH | %.2f EUR | %.2f GBP",
                        EXCHANGE_RATES["UAH"],
                        EXCHANGE_RATES["EUR"],
                        EXCHANGE_RATES["GBP"],
                    )
    except Exception as e:
        logger.warning("⚠️ Ошибка загрузки курсов валют: %s", e)


def format_db_price(val) -> str | None:
    """Format a price loaded from DB whether stored as TEXT ('$44.00') or NUMERIC (44.0)."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        if val <= 0:
            return None
        return f"${val:.2f}" if (val % 1) else f"${int(val)}"
    s = str(val).strip()
    if not s:
        return None
    if re.fullmatch(r"\d+(?:\.\d{1,2})?", s):
        num = float(s)
        if num <= 0:
            return None
        return f"${num:.2f}" if (num % 1) else f"${int(num)}"
    return s


def parse_price_amount(price_str: str | int | float | None) -> tuple[float | None, str | None]:
    if price_str is None or price_str == "":
        return None, None
    if isinstance(price_str, (int, float)):
        return (float(price_str), "USD") if price_str > 0 else (None, None)
    s = str(price_str).strip()
    match = re.search(r"([$£€])\s*(\d+(?:[.,]\d{1,2})?)|(\d+(?:[.,]\d{1,2})?)\s*([$£€])", s)
    if not match:
        if re.fullmatch(r"\d+(?:\.\d{1,2})?", s):
            val = float(s)
            return (val, "USD") if val > 0 else (None, None)
        return None, None
    symbol = match.group(1) if match.group(1) else match.group(4)
    amount_str = match.group(2) if match.group(1) else match.group(3)
    try:
        amount = float(amount_str.replace(",", "."))
    except ValueError:
        return None, None
    currency_map = {"$": "USD", "£": "GBP", "€": "EUR"}
    return amount, currency_map.get(symbol)


def compute_min_price(old_min: str | None, new_price: str | None) -> str | None:
    if not new_price or new_price == DEFAULT_PRICE_PLACEHOLDER:
        return old_min
    new_val, new_cur = parse_price_amount(new_price)
    if new_val is None or new_val <= 0:
        return old_min
    if not old_min or old_min == DEFAULT_PRICE_PLACEHOLDER:
        return new_price
    old_val, old_cur = parse_price_amount(old_min)
    if old_val is None or old_val <= 0:
        return new_price
    if old_cur == new_cur:
        return new_price if new_val < old_val else old_min
    return old_min


def format_price_multi(price_str: str | int | float | None) -> str:
    formatted = format_db_price(price_str) if not isinstance(price_str, str) else price_str
    if not formatted or not EXCHANGE_RATES:
        return formatted or ""
    amount, base = parse_price_amount(formatted)
    if amount is None or amount <= 0 or not base or base not in EXCHANGE_RATES:
        return formatted
    usd_amount = amount if base == "USD" else amount / EXCHANGE_RATES[base]
    uah_amount = int(round(usd_amount * EXCHANGE_RATES["UAH"]))
    uah_str = f"{uah_amount:,}".replace(",", " ")
    if base == "USD":
        return f"{formatted} (~{uah_str} грн)"
    return f"{formatted} (~${usd_amount:.2f} / ~{uah_str} грн)"


def extract_promo_code(title: str, summary: str) -> str | None:
    """Extract promo/coupon code like 'code EXTRA20', 'w/ code SAVE30', 'promo: FALL25'."""
    text = f"{title} {clean_text(re.sub(r'<[^>]+>', ' ', summary or ''))}"
    patterns = [
        r"(?:promo\s*code|coupon\s*code|use\s*code|w/\s*code|with\s*code|code|промокод)\s*[:#\"']?\s*([A-Z0-9][A-Z0-9_-]{2,19})\b",
    ]
    for pat in patterns:
        for match in re.finditer(pat, text, re.IGNORECASE):
            code = match.group(1).strip().upper()
            if code in PROMO_STOP_WORDS:
                continue
            # Prefer codes that have at least one digit or are explicitly uppercase in the source text
            raw_token = match.group(1)
            if any(ch.isdigit() for ch in code) or raw_token.isupper():
                return code
    return None


def extract_discount_pct(title: str, summary: str) -> int | None:
    clean_summary = clean_text(re.sub(r"<[^>]+>", " ", summary or ""))
    clean_summary = re.sub(r"https?://\S+", " ", clean_summary)
    text = f"{title} {clean_summary}"
    patterns = [
        r"\b(\d{1,2})\s*%\s*(?:off|rabatt|descuento|sconto|r[eé]duction|zni[zż]k|скидк|від|от)\b",
        r"\b(?:extra|save|sparen|rabatt|скидка)\s+(\d{1,2})\s*%",
        r"(?<![A-Za-z0-9])-(\d{1,2})\s*%",
    ]
    pcts = []
    for pat in patterns:
        for m in re.findall(pat, text, re.IGNORECASE):
            val = int(m)
            if 5 <= val <= 85:
                pcts.append(val)
    return max(pcts) if pcts else None


def extract_discount_fixed(title: str, summary: str) -> tuple[float | None, str | None]:
    """Extract fixed discount like '$20 off' or '€15 off'."""
    text = f"{title} {summary}"
    m = re.search(r"([$£€])\s*(\d+(?:\.\d{1,2})?)\s*off\b", text, re.IGNORECASE)
    if m:
        cur_map = {"$": "USD", "£": "GBP", "€": "EUR"}
        return float(m.group(2)), cur_map.get(m.group(1))
    return None, None


def extract_discount_from_compare_price(title: str, summary: str, current_price_str: str) -> int | None:
    """Calculate discount % from reference prices like 'PVG 140€', 'UVP 150€', 'Reg. $120', 'Was $110'."""
    cur_amt, cur_code = parse_price_amount(current_price_str)
    if cur_amt is None or not cur_code or cur_amt <= 0:
        return None
    clean_sum = clean_text(re.sub(r"<[^>]+>", " ", summary or ""))
    text = f"{title} {clean_sum}"
    matches = re.findall(
        r"\b(?:pvg|uvp|reg\.?|list|was|orig\.?|msrp|rrp)\s*[:\-]?\s*([$£€]\s*\d+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?\s*[$£€])",
        text,
        re.IGNORECASE,
    )
    sale_base_matches = re.findall(
        r"\b(?:on\s+sale\s+for|for)\s*(\$\d+(?:\.\d{1,2})?)\s*[-–]\s*(?:\$\d+(?:\.\d{1,2})?\s*off|extra\s+\d{1,2}%\s*off|\d{1,2}%\s*off)",
        text,
        re.IGNORECASE,
    )
    best_pct = None
    for ref_str in matches + sale_base_matches:
        ref_amt, ref_code = parse_price_amount(ref_str)
        if ref_amt and ref_code == cur_code and ref_amt > cur_amt:
            pct = int(round((ref_amt - cur_amt) / ref_amt * 100))
            if 5 <= pct <= 90 and (best_pct is None or pct > best_pct):
                best_pct = pct
    return best_pct


def price_to_usd(price_str: str | None) -> float | None:
    amt, code = parse_price_amount(price_str)
    if amt is None or not code:
        return None
    if code == "USD":
        return amt
    rate = EXCHANGE_RATES.get(code)
    if rate and rate > 0:
        return amt / rate
    fallback = {"EUR": 0.92, "GBP": 0.79}.get(code, 1.0)
    return amt / fallback


CATEGORY_PRICE_RULES: list[tuple[str, re.Pattern[str], float, float, float]] = [
    # (name, regex, sweet_max_usd, super_deal_max_usd, steal_usd)
    # Realistic UA resale buy caps (after $8.19/kg air shipping): real steals only, no $50+ Levi's or $90+ regular sneakers!
    (
        "wallets",
        re.compile(
            r"\b(?:wallets?|wristlets?|clutches?)\b",
            re.I,
        ),
        25.0, 32.0, 16.0,
    ),
    (
        "bags",
        re.compile(
            r"\b(?:handbags?|tote\s*bags?|totes?|crossbody|cross\s*body|shoulder\s*bags?|satchels?|backpacks?"
            r"|duffel\s*bags?|duffle\s*bags?|sling\s*bags?|belt\s*bags?|waistpacks?|fanny\s*packs?|messenger\s*bags?"
            r"|bucket\s*bags?|hobo\s*bags?|purses?|pouches?"
            r"|gym\s*bags?|rucksacks?|borealis|jester|kanken|tabby|nolita|rowan|klare|mercer|jet\s*set|hustle\s*\d)\b",
            re.I,
        ),
        58.0, 85.0, 32.0,
    ),
    (
        "outerwear",
        re.compile(
            r"\b(?:jackets?|puffers?|parkas?|coats?|vests?|windbreakers?|anoraks?|bombers?|outerwear"
            r"|(?:soft|hard|rain|wind|ski|snow|tech|gore-?tex)\s*shells?|shell\s+(?:jacket|coat|parka|anorak|vest|hoodie)"
            r"|trucker|sherpa|down\s+hood|nuptse|mcmurdo|detroit|active\s+jac|chore\s+coat|rain\s+jacket|trench)\b",
            re.I,
        ),
        55.0, 92.0, 32.0,
    ),
    (
        "footwear",
        re.compile(
            r"\b(?:shoes?|sneakers?|trainers?|boots?|slides?|sandals?|clogs?|runners?|footwear"
            r"|air\s*max|air\s*force|af1|dunk|p-?6000|vomero|pegasus|shox|cortez|jordan\s*\d+|janoski|killshot|blazer|field\s*general|acg"
            r"|ultraboost|ultra\s*boost|samba|gazelle|spezial|campus\s*00s?|sl\s*72|superstar|stan\s*smith|forum|tobacco|response\s*cl|terrex|adizero"
            r"|speedcat|palermo|suede\s*(?:xl|classic)|hovr"
            r"|gel-[a-z0-9]+|kayano|gt-?2160|ex89|japan\s*s|skyhand|nimbus|cumulus|novablast|superblast|metaspeed"
            r"|530|550|574|580|610|327|740|480|373|9060|990\w*|991|992|993|996|997\w*|998|204l|471|(?:new\s+balance|nb)\s*1000|u1000\w*|m1000\w*|2002r|1906\w*|t500|rc42|wrpd|1080|fresh\s*foam|fuelcell|hierro"
            r"|wave\s*prophecy|wave\s*mujin|wave\s*rider|wave\s*rebellion|wave\s*sky|wave\s*inspire|sky\s*medal|contender|mxr"
            r"|mafate|tor\s*ultra|kaha|anacapa|hoka\s+transport|hopara|clifton|bondi|speedgoat|xt-?6|xt-?4|acs\s*pro|xt-?pathway|xt-?rush|speedcross|xa\s*pro|x-?ultra"
            r"|cloud\s*\d|cloudtilt|cloudnova|cloudvista|cloudwander|cloudrock|cloudhorizon|cloudmonster|cloudultra|cloudboom|the\s+roger"
            r"|tasman|tazz|ultra\s*mini|classic\s*mini|lowmel|neumel|6-?inch|chuck\s*70|run\s*star|crocs|birkenstock|boston)\b",
            re.I,
        ),
        62.0, 100.0, 36.0,
    ),
    (
        "caps_hats",
        re.compile(
            r"(?<!\w)(?:baseball\s+caps?|trucker\s+caps?|twill\s+caps?|logo\s+caps?|dad\s+hats?|bucket\s+hats?"
            r"|trucker\s+hats?|snapbacks?|beanies?|knit\s+hats?|hats?|caps?(?!\s*(?:sleeve|toe)))(?!\w)",
            re.I,
        ),
        16.0, 22.0, 10.0,
    ),
    (
        "minor_accessories",
        re.compile(r"\b(?:socks?|quarter\s*(?:socks?|pack)|no-?show|crew\s+socks?|ankle\s+socks?|belts?|gloves?|scarf|scarves|\d-?pack\s+(?:quarter|crew|ankle|no-?show))\b", re.I),
        10.0, 13.0, 7.0,
    ),
    (
        "tops_shorts",
        re.compile(r"\b(?:tees?|t-?shirts?|shirts?|polos?|shorts?|jorts?)\b", re.I),
        20.0, 28.0, 12.0,
    ),
    (
        "jeans",
        re.compile(
            r"\b(?:jeans?|denim|501|502|505|510|511|512|514|541|550|555|559|568|578|ribcage|wedgie|baggy\s+dad)\b",
            re.I,
        ),
        32.0, 42.0, 22.0,
    ),
    (
        "hoodie_pants",
        re.compile(
            r"\b(?:hoodies?|hoody|fleece|sweatshirts?|pullovers?|crewnecks?|joggers?|pants?"
            r"|sweatpants?|tracksuits?|track\s*pants?|sweaters?|knits?|cardigans?|chinos|cargo)\b",
            re.I,
        ),
        35.0, 46.0, 20.0,
    ),
]

# Fastest-selling #1 Ukraine resale brands (#1 Levi's, #2 Calvin Klein, #3 New Balance + Nike/Jordan/Puma/Adidas)
SUPER_CORE_UA_BRANDS: set[str] = {
    "Levi's", "Calvin Klein", "Nike", "Jordan", "New Balance", "Adidas", "Puma",
}
TIER1_RESALE_BRANDS: set[str] = {
    "Under Armour", "Asics", "On Running", "Mizuno", "Hoka", "Salomon",
    "Armani Exchange", "Emporio Armani", "Lacoste", "Hugo Boss",
    "The North Face", "UGG", "Polo Ralph Lauren", "Timberland",
    "Patagonia", "Arc'teryx", "Marc Jacobs", "Stussy", "Fear of God", "Birkenstock",
}
TIER2_RESALE_BRANDS: set[str] = {
    "Columbia", "Tommy Hilfiger", "Kate Spade", "Converse", "Crocs", "Karl Lagerfeld",
    "Guess", "Vans", "Champion", "Carhartt",
}
TIER1_BAG_BRANDS: set[str] = {
    "Marc Jacobs", "Kate Spade", "Calvin Klein", "Armani Exchange", "Emporio Armani",
    "The North Face", "Karl Lagerfeld", "Guess", "Tommy Hilfiger", "Levi's", "New Balance", "Nike", "Adidas", "Puma",
    "Under Armour", "Lacoste", "Hugo Boss",
}
BRANDED_CAP_BRANDS: set[str] = {
    "Hugo Boss", "Lacoste", "Armani Exchange", "Emporio Armani", "Calvin Klein",
    "Nike", "Jordan", "New Balance", "Polo Ralph Lauren", "Tommy Hilfiger",
    "Under Armour", "Adidas", "Puma", "The North Face", "Levi's",
}

GORE_CORDURA_RE = re.compile(
    r"\b(?:gore-?tex|gtx|cordura|protection\s*pack|waterproof|ballistic\s*nylon|ripstop)\b",
    re.IGNORECASE,
)

# Lifestyle & Gore-Tex/Cordura trail silhouettes that MUST NOT be blocked by the pure-running filter
LIFESTYLE_SHOE_EXEMPT_RE = re.compile(
    r"\b(?:"
    r"vomero\s*(?:5|roam)|p-?6000|kayano\s*14|gel-?nyc|gel-?1130|gt-?2160|gel-?terrain|gel-?sonoma\s*15-?50|gel-?lyte|gel-?kahana|gel-?quantum"
    r"|wave\s*rider\s*(?:beta|10)|wave\s*mujin\s*tl|wave\s*prophecy|sky\s*medal|contender|mxr"
    r"|project\s*clifton|clifton\s*ls?\b|bondi\s*(?:l|b3ls)\b|mafate\s*(?:speed\s*2|three2)|tor\s*ultra|kaha|anacapa|hoka\s+transport|hopara"
    r"|xt-?[46]|acs\s*pro|xt-?pathway|xt-?rush|xa\s*pro|x-?ultra|speedcross|adizero\s*aruku|response\s*cl|terrex|acg"
    r"|cloud\s*[56]\b|cloudtilt|cloudnova|cloudvista|cloudwander|cloudrock|cloudhorizon|the\s+roger"
    r"|9060|2002r|1906\w*|990\w*|991|992|993|530|550|574|580|610|327|740|480|t500|rc42|wrpd"
    r"|(?:pegasus\s*trail|hierro|speedgoat|trabuco|challenger|supercross|voyage\s*nitro).*(?:gore-?tex|gtx|cordura|waterproof)"
    r"|(?:gore-?tex|gtx|cordura|waterproof).*(?:pegasus\s*trail|hierro|speedgoat|trabuco|challenger|supercross|voyage\s*nitro)"
    r")\b",
    re.IGNORECASE,
)

# Pure road/marathon/carbon-plated running shoes excluded per user preference (lifestyle & GTX/Cordura trail only!)
PURE_RUNNING_SHOE_RE = re.compile(
    r"\b(?:"
    # Nike pure running / marathon
    r"vaporfly|alphafly|streakfly|zoom\s*fly|vomero\s*(?:1[4-9]|plus|premium)|pegasus\s*(?:3\d|4\d|plus|turbo|easyon|trail)"
    r"|invincible\s*\d|infinity\s*r(?:n|un)|structure\s*2\d|winflo|downshifter|revolution\s*\d|quest\s*\d|run\s*swift"
    r"|journey\s*run|interact\s*run|motiva|wildhorse|zegama|kiger|ultrafly|juniper\s*trail|rival\s*fly|dragonfly|victory\s*\d|maxfly"
    # Adidas pure running / marathon
    r"|adizero|adios\s*pro|takumi\s*sen|evo\s*sl|boston\s*1[0-5]|prime\s*x|adistar|supernova|solarglide|solarboost"
    r"|ultra\s*boost\s*(?:light|5x?|2[123])|alphaboost|pureboost|switch\s*fwd|4dfwd|duramo|runfalcon|run\s*falcon|galaxy\s*\d|response\s*(?:super|runner)"
    # Puma pure running
    r"|puma\s+transport|transport\s+running|velocity\s*nitro|deviate\s*nitro|foreverrun|magnify\s*nitro|liberate\s*nitro|electrify\s*nitro|fast-?r\s*nitro|skyrocket\s*lite"
    # New Balance pure running / marathon
    r"|supercomp|sc\s*(?:elite|trainer|pacer)|fuelcell|fresh\s*foam\s*x?\s*(?:1080|880|860|840|more|vongo|tempo|arishi|roav|garoe|kaiha|680|520|411|hierro)"
    r"|rebel\s*v\d|propel\s*v\d|pacer\s*v\d|880\s*v\d+|860\s*v\d+|1080\s*v\d+|more\s*v\d|vongo|arishi|dynasoft|nitrel"
    # ASICS pure running / marathon
    r"|metaspeed|magic\s*speed|superblast|novablast|sonicblast|glideride|evoride|noosa\s*tri|gel-?nimbus|gel-?cumulus"
    r"|gel-?kayano\s*(?:2\d|3\d)|gt-?2000|gt-?1000|gt-?4000|gel-?excite|gel-?contend|gel-?pulse|gel-?ds\s*trainer|gel-?venture"
    r"|dynablast|versablast|hyper\s*speed|trabuco|fujispeed|fujilite"
    # Mizuno pure running / marathon
    r"|wave\s*rebellion|wave\s*sky|wave\s*inspire|wave\s*horizon|wave\s*rider\s*(?:2\d|3\d|tt)|wave\s*equate|wave\s*ultim|wave\s*creation"
    r"|neo\s*vista|neo\s*zen|wave\s*daichi|wave\s*ibuki"
    # On Running marathon / training
    r"|cloudboom|cloudflow|cloudstratus|cloudrunner|cloudsurfer|cloudflyer|cloudgo|cloudpulse|cloud\s*x\s*\d|cloudmonster\s*hyper|cloudultra|cloudspike"
    # Hoka pure road / racing
    r"|cielo\s*x|rocket\s*x|carbon\s*x|mach\s*(?:\d|x)|rincon|arahi|gaviota|skyflow|solimar|kawana|tecton\s*x|zinal|challenger\s*atr"
    r"|clifton\s*(?:[789]|10)|bondi\s*(?:[789]|sr)|speedgoat"
    # Salomon pure road / race
    r"|s/lab\s*phantasm|aero\s*glide|aero\s*blaze|drx\s*bliss|sonic\s*\d|spectur|pulsar"
    # Under Armour pure running
    r"|velociti\s*(?:elite|pro|wind|\d)|infinite\s*(?:pro|elite|\d)|charged\s*(?:assert|pursuit|rogue|bandit|impulse|verssert)|surge\s*\d|flow\s*velociti"
    # Generic marathon / racing copy
    r"|marathon|road\s+running|tempo\s+running|carbon[\s-]?plate|racing\s+flat|stability\s+running|daily\s+trainer"
    r")\b",
    re.IGNORECASE,
)


def is_pure_running_shoe(title: str = "", url: str = "", product_type: str = "") -> bool:
    """Return True if item is a pure road/marathon/carbon running shoe (excluding lifestyle & GTX/Cordura trail models)."""
    blob = f"{title or ''} {product_type or ''} {(url or '').replace('-', ' ').replace('/', ' ')}"
    if LIFESTYLE_SHOE_EXEMPT_RE.search(blob):
        return False
    return bool(PURE_RUNNING_SHOE_RE.search(blob))


# Basketball shoes & signature court lines excluded per user preference (keeps iconic retro lifestyle AJ1/AJ3/AJ4/AF1/Dunk!)
BASKETBALL_SHOE_RE = re.compile(
    r"\b(?:"
    r"basketball|hoops"
    # Adidas basketball
    r"|trae\s*(?:young|unlimited|[123])\b|d\.?o\.?n\.?\s*issue|harden\s*(?:vol|stepback|volume)|dame\s*(?:\d|x|certified|extply)"
    r"|ae\s*1\b|anthony\s+edwards|d\s*rose\b|rose\s+son\s+of\s+chi|fear\s*of\s*god\s*athletics|fog\s*athletics"
    r"|exhibit\s*(?:select|a|b)|mad\s*iiinfinity|nova\s*iiinfinity|crazy\s*(?:iiinfinity|1|8|97|byw)|jabbar\b"
    r"|own\s*the\s*game|cross\s*em\s*up|pro\s*model\s*2g|marquee\s*boost|t-?mac|gil\s*zero|bounce\s*legends"
    # Nike / Jordan performance basketball
    r"|kyrie\b|lebron\s*(?:\d+|xx|xxi|xxii|witness|nxxt|tr)|witness\s*[5-9]\b|kd\s*(?:1[0-9]|trey)\b|kevin\s+durant"
    r"|giannis\b|zoom\s+freak|immortality\s*[2-5]\b|ja\s*[123]\b|luka\s*(?:[1-4]|\.?77)\b|zion\s*[1-4]\b|tatum\s*[1-4]\b"
    r"|book\s*1\b|sabrina\s*[1-3]\b|a['’]one|kobe\b|mamba\s+(?:fury|focus|rage)|pg\s*[456]\b"
    r"|g\.?t\.?\s*(?:cut|jump|hustle)\b|cosmic\s+unity|precision\s*[567]\b|impact\s*[34]\b|elevate\s*[23]\b"
    r"|air\s+deldon|one\s+take\s*[345]\b|why\s+not\b|jumpman\s+two\s+trey|stay\s+loyal|max\s+aura|heir\s+series"
    # Puma basketball
    r"|mb\.?\s*0[1-5]\b|lamelo|all-?pro\s*nitro|scoot\s*(?:zero|henderson)|stewie\s*[1-4]\b|playmaker\s*pro|court\s*rider|clyde\s*all-?pro|rise\s*nitro"
    # Under Armour / NB / Converse basketball
    r"|curry\s*(?:\d+|flow|splash|fox|hovr|series)|jet\s*2[123]\b|lockdown\s*[567]\b|spawn\s*[456]\b|futr\s*x"
    r"|two\s*wxy|hezi\s*low|kawhi\s*[1-4]\b|fresh\s*foam\s*bb|omn1s|all\s*star\s*bb|shai\s*001"
    r")\b",
    re.IGNORECASE,
)


def is_basketball_shoe(title: str = "", url: str = "", product_type: str = "") -> bool:
    """Return True if item is a performance basketball shoe or signature basketball slide/line."""
    blob = f"{title or ''} {product_type or ''} {(url or '').replace('-', ' ').replace('/', ' ')}"
    return bool(BASKETBALL_SHOE_RE.search(blob))


# NBA / sports league fan tees, jerseys & shorts excluded per user preference
NBA_FAN_APPAREL_RE = re.compile(
    r"\b(?:"
    r"nba|wnba|nfl|mlb|nhl|ncaa|name\s*&\s*number|name\s+and\s+number|foam\s+finger|swingman|replica\s+jersey|jersey\s+shorts"
    r"|finals\s+graphic|city\s+edition|statement\s+edition|association\s+edition|icon\s+edition|courtside"
    r"|nikola\s+jokic|jokic|kevin\s+durant|kd2|lebron|giannis|luka\s+doncic|steph\s+curry|jayson\s+tatum|anthony\s+edwards"
    r"|knicks|nuggets|lakers|celtics|warriors|chicago\s+bulls|miami\s+heat|brooklyn\s+nets|76ers|sixers"
    r"|milwaukee\s+bucks|phoenix\s+suns|mavericks|clippers|san\s+antonio\s+spurs|rockets|grizzlies|pelicans"
    r"|timberwolves|oklahoma\s+city\s+thunder|trail\s+blazers|pacers|pistons|hornets|orlando\s+magic|wizards"
    r"|raptors|atlanta\s+hawks|cavaliers|utah\s+jazz|sacramento\s+kings"
    r")\b",
    re.IGNORECASE,
)


def is_nba_fan_apparel(title: str = "", url: str = "") -> bool:
    """Return True if non-footwear item is NBA/sports-team fan merch (player tees, jerseys, team shorts)."""
    blob = f"{title or ''} {(url or '').replace('-', ' ').replace('/', ' ')}"
    return bool(NBA_FAN_APPAREL_RE.search(blob))


YOUTH_TEXT_RE = re.compile(
    r"(?:(?<!\w)(?:kids?'?s?|youth|yth|juniors?'?|jnr|jr\.?|boys?'?s?|girls?'?s?|teens?|tweens?"
    r"|toddlers?|infants?|newborn|child|children|preschool|pre-school|grade[\s-]?school"
    r"|big[\s-]?kids?'?|little[\s-]?kids?'?|older[\s-]?kids?'?|younger[\s-]?kids?'?"
    r"|middle[\s-]?school|school[\s-]?uniform|crib|gs|ps|td|[2-6]t|6x|nkb|nkg|jdb|jdg"
    r"|baby(?:'s|\s+(?:boys?|girls?|shoes?|sneakers?|boots?|set|suit|bodysuit|onesie|romper|clothes|apparel|fleece|hoodie|jacket|socks?)))(?!\w))",
    re.IGNORECASE,
)
YOUTH_URL_RE = re.compile(
    r"(?:/(?:kids?|youth|boys?|girls?|juniors?|toddlers?|infants?|baby|newborn|child|grade[-_ ]?school|big[-_ ]?kids?|little[-_ ]?kids?|preschool|pre-school|teen|nkb|nkg|jdb|jdg)(?:/|-|_|\?|$)"
    r"|[-_](?:gs|ps|td|yth|youth|kids?|boys?|girls?|toddlers?|infants?|baby|newborn|child|juniors?|preschool|pre-school|grade-school|little-kids?|big-kids?|teen|nkb|nkg|jdb|jdg)(?:[-_/.?]|$))",
    re.IGNORECASE,
)
YOUTH_APPAREL_RANGE_RE = re.compile(
    r"\b(?:4-7|4-6x|7-16|8-20|8-16|10-12|14-16)\b",
    re.IGNORECASE,
)
# Unambiguous youth sizes (excludes Women's M (8-10) / L (12-14) / XL (16-18) and adult shoe widths like "9 M" / "8 C")
YOUTH_SIZE_TOKEN_RE = re.compile(
    r"(?:^\s*(?:yxxs|yxs|ys|ym|yl|yxl|yxxl|y/[sml]|youth\s*(?:xs|s|m|l|xl)|[2-6]t|6x)\s*$"
    r"|\b[1-7](?:\.5)?\s*y\b"
    r"|\b(?:[1-9]|1[0-3])(?:\.5)?[ck]\b"
    r"|\b(?:xxs|xs)\s*\(\s*(?:4|5|6|6x|4-5|6-7)\s*\)"
    r"|\bs\s*\(\s*(?:7|8|7-8)\s*\)"
    r"|\bm\s*\(\s*10-12\s*\)"
    r"|\bl\s*\(\s*14-16\s*\)"
    r"|\bxl\s*\(\s*18-20\s*\)"
    r"|\b(?:0-3|3-6|6-9|6-12|12-18|18-24|3|6|9|12|18|24)\s*(?:mo|mos|months?)\b)",
    re.IGNORECASE,
)
YOUTH_MONTH_APPAREL_RE = re.compile(
    r"^\s*(?:0-3|3-6|6-9|6-12|12-18|18-24|3|6|9|12|18|24)\s*m\s*$",
    re.IGNORECASE,
)


def is_youth_or_kids_item(
    title: str = "",
    url: str = "",
    sizes: list[str] | None = None,
    extra_text: str = "",
    category: str = "apparel",
) -> bool:
    """Strictly block ALL kids, toddler, junior, teen & youth (GS/4Y-7Y/YS-YXL/8-20) clothes & shoes."""
    text_blob = f"{title or ''} {extra_text or ''}".strip()
    if text_blob and YOUTH_TEXT_RE.search(text_blob):
        return True
    if url and YOUTH_URL_RE.search(url):
        return True
    if category != "footwear" and text_blob and YOUTH_APPAREL_RANGE_RE.search(text_blob):
        return True
    if sizes:
        youth_hits = 0
        non_empty = 0
        for sz in sizes:
            s = str(sz or "").strip()
            if not s:
                continue
            non_empty += 1
            if YOUTH_SIZE_TOKEN_RE.search(s) or YOUTH_TEXT_RE.search(s):
                youth_hits += 1
            elif category != "footwear" and (YOUTH_APPAREL_RANGE_RE.search(s) or YOUTH_MONTH_APPAREL_RE.search(s)):
                youth_hits += 1
        # If any explicit youth size is found (e.g. 5Y, YS, M (10-12)), reject the item!
        if non_empty > 0 and youth_hits > 0:
            return True
    return False


HYPE_MODEL_RE = re.compile(
    r"\b(?:"
    # Nike & Jordan (Lifestyle + ACG / Gore-Tex Trail — NO basketball performance models!)
    r"dunk|air\s*force\s*1|af1|vomero\s*(?:5|roam)|p-?6000|air\s*max\s*(?:1|90|95|97|98|plus|tn|dn|270)|shox|cortez|killshot|blazer\s*mid|field\s*general|club\s*fleece|phoenix\s*fleece"
    r"|tech\s*fleece|air\s*jordan|jordan\s*(?:1|3|4|5|6|11|12)\b|retro|sb\s*dunk|janoski|acg"
    # New Balance (Lifestyle & Gore-Tex/Cordura Trail ONLY — pure running excluded!)
    r"|9060|2002r|1906\w*|990\w*|991|992|993|996|997\w*|998|204l|471|(?:new\s+balance|nb)\s*1000|u1000\w*|m1000\w*|530|550|574|580|610|327|740|480|t500|rc42|wrpd|made\s+in\s+(?:usa|uk)"
    # Adidas Originals & Terrex Trail-Lifestyle
    r"|samba|gazelle|spezial|campus\s*00s?|campus|sl\s*72|sl72|superstar|stan\s*smith|forum\w*|tobacco|rivalry\s*low|ozweego|adimatic|ultraboost\s*1\.0|response\s*cl"
    r"|bad\s*bunny|fear\s*of\s*god\s+essentials|wales\s*bonner|terrex"
    # Under Armour top lifestyle/training apparel & bags
    r"|project\s*rock|heatgear|coldgear|armour\s*fleece|rival\s*fleece|unstoppable|hustle\s*\d"
    # ASICS / Mizuno / Salomon / Hoka / On Running (LIFESTYLE & TRAIL-LIFESTYLE ONLY!)
    r"|kayano\s*14|gel-?nyc|gel-?1130|gt-?2160|gel-?quantum|gel-?terrain|gel-?sonoma\s*15-?50|gel-?lyte|gel-?kahana|ex89|japan\s*s"
    r"|wave\s*prophecy|wave\s*mujin\s*tl|wave\s*rider\s*(?:beta|10)|sky\s*medal|contender|mxr"
    r"|xt-?6|xt-?4|acs\s*pro|xt-?pathway|xt-?rush|speedcross|xa\s*pro|x-?ultra"
    r"|mafate|tor\s*ultra|kaha|anacapa|hoka\s+transport|project\s*clifton|clifton\s*ls?\b|bondi\s*(?:l|b3ls)\b|hopara"
    r"|cloud\s*[56]\b|cloudtilt|cloudnova|cloudvista|cloudwander|cloudrock|cloudhorizon|the\s+roger"
    # Gore-Tex / Cordura / Protection Pack universal hits
    r"|gore-?tex|gtx|cordura|protection\s*pack"
    # UGG / Timberland / Converse / Crocs / Birkenstock (Dr. Martens excluded)
    r"|tasman|tazz|ultra\s*mini|classic\s*(?:mini|maxi|ultra|short|tall)|lowmel|neumel|disquette|funkette|goldenstar|6-?inch|premium\s*boot|field\s*boot|euro\s*sprint"
    r"|chuck\s*70|run\s*star|echo\s*clog|mega\s*crush|pollex|salehe|classic\s*clog|literide|boston|arizona"
    # Puma hype only (NO Mostro, NO basketball MB.01-04)
    r"|speedcat|palermo(?!\s+elevata)|suede\s*(?:xl|classic)|voyage\s*nitro|fenty"
    # Levi's iconic fits & jackets
    r"|501|502|505|510|511|512|514|541|550|555|559|568|578|ribcage|wedgie|baggy\s+dad|sherpa|trucker"
    # Calvin Klein / Armani / Lacoste / Hugo Boss hits (apparel, bags, caps — NO underwear!)
    r"|monogram|ck\s+one|pique\s*polo|classic\s*fit\s*polo|crocodile|ea7|icon\s+logo|logo\s+(?:tee|t-?shirt|polo|hoodie|cap|hat|sweatshirt|jacket)"
    # Outerwear / Apparel / Bags cash-cows
    r"|nuptse|mcmurdo|denali|borealis|jester|hydrenalite|mountain\s*jacket|antora|detroit|active\s*jac|double\s*knee|chore\s*coat|wip"
    r"|better\s*sweater|nano\s*puff|torrentshell|down\s*sweater|cable-?knit|polo\s*bear|oxford"
    r"|tabby|teri|nolita|rowan|klare|brooklyn|empire|tote\s*bag|jet\s*set|mercer|marilyn|(?:3|5|7)-?pack\s+(?:tee|t-?shirt)"
    r")\b",
    re.IGNORECASE,
)

ADIDAS_ORIGINALS_RE = re.compile(
    r"\b(?:originals?|samba|gazelle|spezial|campus|sl\s*72|superstar|stan\s*smith|forum\w*|tobacco|rivalry\s*low|ozweego|adimatic|ultraboost\s*1\.0|response\s*cl|bad\s*bunny|wales\s*bonner|terrex)\b",
    re.IGNORECASE,
)

PUMA_HYPE_RE = re.compile(
    r"\b(?:speedcat|palermo(?!\s+elevata)|suede(?:\s+(?:xl|classic))?|rs-?x|clyde|ca\s*pro|easy\s*rider|slipstream|mayze|army\s*trainer|inhale|velophasis|puma[\s-]?180|cali(?:\s+dream)?|salehe|fenty|scuderia\s*ferrari|porsche|bmw)\b",
    re.IGNORECASE,
)

ASICS_LIFESTYLE_RE = re.compile(
    r"\b(?:kayano\s*(?:14|5|20)|gel-?nyc|gel-?1130|gt-?2160|gel-?quantum|gel-?terrain|gel-?sonoma|gel-?lyte|gel-?kahana|ex89|japan\s*s|skyhand|ub\d)\b",
    re.IGNORECASE,
)

MIZUNO_LIFESTYLE_RE = re.compile(
    r"\b(?:wave\s*prophecy|wave\s*mujin|wave\s*rider\s*(?:beta|10)|sky\s*medal|contender|mxr)\b",
    re.IGNORECASE,
)

# High-MSRP ($160+) icons allowed in the $62-$88 footwear tier at >=50% off
PREMIUM_HIGH_MSRP_FOOTWEAR_RE = re.compile(
    r"\b(?:990\w*|991|992|993|996|997\w*|998|204l|471|(?:new\s+balance|nb)\s*1000|u1000\w*|m1000\w*|9060|2002r|1906\w*|made\s+in\s+(?:usa|uk)"
    r"|xt-?6|xt-?4|acs\s*pro|mafate|tor\s*ultra|kaha|anacapa|cloudtilt|cloudhorizon|cloudrock"
    r"|kayano\s*14|gel-?nyc|wave\s*prophecy|wave\s*mujin|tasman|tazz|ultra\s*mini|lowmel|6-?inch"
    r"|air\s*max\s*95|vomero\s*(?:5|roam)|jordan\s*(?:1|3|4|11)\b|air\s*jordan\s*(?:1|3|4|11)\b)\b",
    re.IGNORECASE,
)

PREMIUM_APPAREL_BRANDS: set[str] = {
    "Polo Ralph Lauren", "Lacoste", "Hugo Boss", "Armani Exchange", "Emporio Armani",
    "The North Face", "Patagonia", "Arc'teryx", "Carhartt", "Fear of God", "Stussy",
}

OUTLET_TRASH_RE = re.compile(
    r"\b(?:"
    r"runfalcon|run\s*falcon|galaxy\s*[567]|galaxy\s*og|lite\s*racer|grand\s*court|duramo|tensaur|advantage"
    r"|spiritain|intimidation|questar|breaknet|hoops\s*[34]|vl\s*court|swift\s*run|response\s*runner|coreracer|supernova\s*ease|starglide|technochaos"
    r"|adifom|superskate|zx\s*750|italia\s*70s|bw\s*army"
    r"|mostro|rocket\s*league|cunning|palermo\s*elevata|contempt\s*demi|electron|twitch\s*runner|court\s*lally|softride|enzo|viz\s*runner|rebound|caven|st\s*activate|fluff\s*flip|flip\s*flop|smash\s*v[23]|carina|vikky|tazon|flex\s*focus|replicatch|maxima\s*pro"
    r"|downshifter|revolution\s*[567]|flex\s*experience|wearallday|quest\s*[45]|winflo|run\s*swift|charged\s*assert|charged\s*pursuit|surge\s*[34]"
    r"|capri|capris|crop\s*tank|sports\s*bra|maternity|leggings?"
    r")\b",
    re.IGNORECASE,
)

GOOD_COLOR_RE = re.compile(
    r"\b(?:black|white|grey|gray|beige|cream|sail|bone|tan|sand|navy|olive|khaki|brown|taupe|burgundy|charcoal|silver|triple\s*black|core\s*black|graphite|slate|stone|oatmeal|espresso|chocolate)\b",
    re.IGNORECASE,
)
HARD_COLOR_RE = re.compile(
    r"\b(?:neon|volt|hot\s*pink|lime|bright\s*yellow|magenta|fuchsia|tie-?dye|leopard|zebra|glitter|sequin|rainbow|floral|fluorescent)\b",
    re.IGNORECASE,
)

TITLE_SINGLE_SIZE_RE = re.compile(
    r"\b(?:size|sz\.?)\s*[:#]?\s*(XXS|XS|S|M|L|XL|XXL|2XL|3XL|4XL|5XL|\d{1,2}(?:\.\d)?)\s*(?:([MWD]|2E|4E|AA|2A|N|Narrow|Wide)\b)?",
    re.IGNORECASE,
)
WOMEN_HINT_RE = re.compile(r"\b(?:women'?s?|wmns|ladies|female)\b|/women(?:/|-|$)", re.IGNORECASE)
MEN_HINT_RE = re.compile(r"\b(?:men'?s?|mens|male)\b|/men(?:/|-|$)", re.IGNORECASE)
NARROW_SIZE_RE = re.compile(r"\b(?:narrow|aa|2a|2n|n\s*-\s*narrow)\b", re.IGNORECASE)


def detect_deal_category(title: str, url: str = "", product_type: str = "") -> str:
    """Classify a deal into bags, outerwear, footwear, hoodie_pants, caps_hats, minor_accessories, tops_shorts, or apparel."""
    blob = f"{title or ''} {product_type or ''} {(url or '').replace('-', ' ').replace('/', ' ')}"
    for cat_name, pat, _cap, _cap_super, _steal in CATEGORY_PRICE_RULES:
        if pat.search(title or ""):
            return cat_name
    for cat_name, pat, _cap, _cap_super, _steal in CATEGORY_PRICE_RULES:
        if pat.search(blob):
            return cat_name
    return "apparel"


def _parse_shoe_size_num(label: str, is_women: bool = False) -> float | None:
    """Extract numeric US shoe size from labels like 'US 13', '13', 'M 13 / W 14.5', '10.5 D - Medium'."""
    s = (label or "").strip().upper()
    if not s:
        return None
    # Handle Nike dual-gender label 'M 13 / W 14.5'
    m_dual = re.search(r"\bM\s*(\d{1,2}(?:\.\d)?)\s*/\s*W\s*(\d{1,2}(?:\.\d)?)", s)
    if m_dual:
        return float(m_dual.group(2) if is_women else m_dual.group(1))
    # Ignore EU-only numbers >= 35 unless US is explicitly present; parse 1.0..18.0 so kids/micro sizes (e.g. "Size 3 M") get caught by dead_size_only!
    m_us = re.search(r"\b(?:US\s*)?(\d{1,2}(?:\.5)?)\b", s)
    if not m_us:
        return None
    val = float(m_us.group(1))
    if 1.0 <= val <= 18.0:
        return val
    return None


def analyze_resale_sizes(
    sizes: list[str] | None,
    title: str = "",
    category: str = "apparel",
    url: str = "",
) -> dict:
    """
    Analyze size liquidity for UA resale:
    - Bags/accessories have zero size risk.
    - Men's footwear US 8–15 (especially SCARCE BIG SIZES US 13, 13.5, 14, 15 + user's exact US 13!) are VALUABLE.
    - Rejects ONLY dead micro-sizes (e.g., men's-only <= 7.0, women's-only <= 5.5, narrow-only AA/2A, apparel-only XXS/3XL+).
    """
    norm_sizes = normalize_size_list(sizes) if sizes else []
    title_low = f"{title or ''} {url or ''}"
    is_women = bool(WOMEN_HINT_RE.search(title_low)) and not bool(MEN_HINT_RE.search(title_low))

    if category in ("bags", "wallets", "caps_hats", "minor_accessories"):
        return {
            "has_sizes": bool(norm_sizes),
            "good_count": max(1, len(norm_sizes)),
            "total_count": len(norm_sizes),
            "has_user_us13": False,
            "big_sizes": [],
            "dead_size_only": False,
            "no_size_risk": True,
        }

    # If no explicit size array, check if title explicitly names a single size (common on eBay closeouts)
    inferred_from_title = False
    if not norm_sizes and title:
        m_sz = TITLE_SINGLE_SIZE_RE.search(title)
        if m_sz:
            tok = m_sz.group(1).strip().upper()
            width = (m_sz.group(2) or "").strip().upper()
            norm_sizes = [f"{tok} {width}".strip()]
            inferred_from_title = True

    if not norm_sizes:
        return {
            "has_sizes": False,
            "good_count": 0,
            "total_count": 0,
            "has_user_us13": False,
            "big_sizes": [],
            "dead_size_only": False,
            "no_size_risk": False,
        }

    if category == "footwear":
        # Check narrow-only
        non_narrow = [sz for sz in norm_sizes if not NARROW_SIZE_RE.search(sz)]
        if not non_narrow:
            return {
                "has_sizes": True,
                "good_count": 0,
                "total_count": len(norm_sizes),
                "has_user_us13": False,
                "big_sizes": [],
                "dead_size_only": True,
                "no_size_risk": False,
            }

        user_sz_num = None
        try:
            user_sz_num = float(USER_SHOE_SIZE_US)
        except ValueError:
            user_sz_num = 13.0

        parsed_nums: list[float] = []
        good_nums: list[float] = []
        big_sizes: list[str] = []
        has_user_us13 = False

        for sz in non_narrow:
            num = _parse_shoe_size_num(sz, is_women=is_women)
            if num is None:
                continue
            parsed_nums.append(num)
            if is_women:
                if 6.0 <= num <= 10.5:
                    good_nums.append(num)
            else:
                # Men's / Unisex: 8.0..15.0 are liquid in UA (13–15 are scarce high-demand big sizes!)
                if 8.0 <= num <= 15.0:
                    good_nums.append(num)
                if 13.0 <= num <= 15.0:
                    lbl = f"{int(num)}" if num.is_integer() else f"{num:.1f}"
                    if lbl not in big_sizes:
                        big_sizes.append(lbl)
                if user_sz_num is not None and abs(num - user_sz_num) < 0.05:
                    has_user_us13 = True

        # Allow 7.5 men's if paired with other sizes, reject if ONLY micro sizes <= 7.5
        dead_only = bool(parsed_nums) and len(good_nums) == 0
        return {
            "has_sizes": True,
            "good_count": len(good_nums),
            "total_count": len(norm_sizes),
            "has_user_us13": has_user_us13,
            "big_sizes": big_sizes,
            "dead_size_only": dead_only,
            "no_size_risk": False,
            "inferred_from_title": inferred_from_title,
        }

    # Apparel sizes
    good_apparel = 0
    recognized = 0
    for sz in norm_sizes:
        u = re.sub(r"\s+", " ", sz.strip().upper())
        if u in ("ONE SIZE", "OS", "OSFA", "O/S", "DEFAULT TITLE"):
            return {
                "has_sizes": True,
                "good_count": 1,
                "total_count": 1,
                "has_user_us13": False,
                "big_sizes": [],
                "dead_size_only": False,
                "no_size_risk": True,
            }
        if re.search(r"\b(?:XXS|2XS|3XL|XXXL|4XL|5XL|00)\b", u):
            recognized += 1
            continue
        if re.fullmatch(r"XS", u) and not is_women:
            recognized += 1
            continue
        if re.search(r"\b(?:XS|S|SM|SMALL|M|MD|MED|MEDIUM|L|LG|LARGE|XL|X-?LARGE|XXL|2XL|2X|MT|LT|XLT|TALL)\b", u):
            recognized += 1
            good_apparel += 1
            continue
        # Jeans waist sizes 24–48 (good resale range 28–38, e.g. 32x32, W34, 32); ignore small numbers like shoe/dress sizes 10–15
        m_w = re.search(r"\bW?(\d{2})(?:X\d{2})?\b", u)
        if m_w:
            w_val = int(m_w.group(1))
            if 24 <= w_val <= 48:
                recognized += 1
                if 28 <= w_val <= 38:
                    good_apparel += 1

    dead_only = recognized > 0 and good_apparel == 0
    return {
        "has_sizes": True,
        "good_count": good_apparel,
        "total_count": len(norm_sizes),
        "has_user_us13": False,
        "big_sizes": [],
        "dead_size_only": dead_only,
        "no_size_risk": False,
        "inferred_from_title": inferred_from_title,
    }


def estimate_item_weight_kg(category: str, title: str = "") -> float:
    """Estimate realistic parcel weight in kg (user's air tariff is $8.19/kg billed by exact weight, no minimum)."""
    t_low = (title or "").lower()
    if category == "footwear":
        if any(k in t_low for k in ("slide", "sandal", "clog", "crocs", "slipper", "flip")):
            return 0.55
        if any(k in t_low for k in ("timberland", "6-inch", "6 inch", "field boot", "1460", "jadon", "dr. martens", "doc martens", "snow boot", "winter boot")):
            return 1.35
        if any(k in t_low for k in ("tasman", "tazz", "ultra mini", "lowmel")):
            return 0.85
        # Standard lifestyle / trail sneakers — user confirmed ~1.0 kg!
        return 1.00
    if category == "caps_hats":
        return 0.18
    if category == "minor_accessories":
        return 0.20
    if category == "tops_shorts":
        if re.search(r"\b(?:3|4|5|6|7)-?pack\b|\bpack\b", t_low):
            return 0.45
        if any(k in t_low for k in ("polo", "oxford", "button", "flannel", "jersey", "shorts")):
            return 0.32
        return 0.25
    if category == "jeans":
        return 0.65
    if category == "hoodie_pants":
        if any(k in t_low for k in ("shorts", "crop", "bralette", "tank")):
            return 0.30
        if any(k in t_low for k in ("jeans", "denim", "501", "502", "505", "510", "511", "512", "514", "541", "550", "555", "559", "568", "578", "ribcage", "wedgie")):
            return 0.65
        return 0.60
    if category == "outerwear":
        if any(k in t_low for k in ("vest", "windbreaker", "shell", "anorak", "rain")):
            return 0.50
        if any(k in t_low for k in ("puffer", "down", "parka", "nuptse", "mcmurdo", "winter", "coat")):
            return 1.20
        return 0.90
    if category == "wallets":
        return 0.25
    if category == "bags":
        if any(k in t_low for k in ("wallet", "cardholder", "card holder", "wristlet", "clutch", "pouch", "belt bag", "fanny", "waistpack")):
            return 0.25
        if any(k in t_low for k in ("crossbody", "cross body", "shoulder", "sling", "mini")):
            return 0.50
        return 0.75
    return 0.45


BLOCKED_PAID_SHIPPING_DOMAINS: tuple[str, ...] = (
    "sneakerpolitics.com", "bdgastore.com", "extrabutterny.com", "packershoes.com",
    "undefeated.com", "a-ma-maniere.com", "socialstatuspgh.com", "apbstore.com",
    "lapstoneandhammer.com", "corporategotem.com", "crsvr.com", "privatesneakers.com",
    "millenniumshoes.com", "cncpts.com", "shopnicekicks.com", "culturekings.com",
    "dtlr.com", "shoepalace.com", "proozy.com", "bluefly.com", "shopwss.com",
    "fit2run.com", "runpacers.com", "heartbreak.run", "runningwarehouse.com",
)


def _infer_store_shipping_policy(store: str = "", url: str = "", price_usd: float = 0.0) -> tuple[float, bool]:
    """Return (domestic_us_shipping_usd, is_last_resort_store) for stores with paid US shipping."""
    blob = f"{store or ''} {url or ''}".lower()
    if "bhfo" in blob:
        return 7.0, True
    if "relaygoods" in blob:
        return (7.95 if price_usd < 75.0 else 0.0), True
    return 0.0, False


def estimate_ua_landed_cost(price_usd: float, category: str, title: str = "", us_ship_usd: float = 0.0) -> dict:
    """Estimate total landed cost in Ukraine using user's exact $8.19/kg air rate (no minimum weight) + optional US domestic ship."""
    weight_kg = estimate_item_weight_kg(category, title)
    air_ship_usd = round(weight_kg * UA_AIR_RATE_PER_KG, 2)
    us_ship = round(max(0.0, float(us_ship_usd or 0.0)), 2)
    ship_usd = round(air_ship_usd + us_ship, 2)
    landed_usd = round(price_usd + ship_usd, 2)
    uah_rate = float(EXCHANGE_RATES.get("UAH") or 41.5)
    landed_uah = int(round(landed_usd * uah_rate))
    return {
        "weight_kg": weight_kg,
        "air_ship_usd": air_ship_usd,
        "us_ship_usd": us_ship,
        "ship_usd": ship_usd,
        "landed_usd": landed_usd,
        "landed_uah": landed_uah,
        "over_customs": price_usd > RESALE_CUSTOMS_MAX_USD,
        "near_customs": price_usd >= 135.0,
    }


REALISTIC_MAX_FOOTWEAR_MSRP: dict[str, float] = {
    "Crocs": 85.0,
    "Vans": 115.0,
    "Converse": 115.0,
    "Puma": 160.0,
    "On Running": 210.0,
    "Hoka": 210.0,
    "Nike": 235.0,
    "Jordan": 235.0,
    "Adidas": 235.0,
    "New Balance": 235.0,
    "Asics": 235.0,
    "Mizuno": 235.0,
    "Salomon": 235.0,
    "Under Armour": 210.0,
}

GENERIC_SLIDE_SANDAL_RE = re.compile(r"\b(?:slides?|sandals?|flip[\s-]?flops?)\b", re.IGNORECASE)
HYPE_SLIDE_RE = re.compile(r"\b(?:adilette\s*22|calm|recovery|ora|hopara)\b", re.IGNORECASE)


def evaluate_resale_deal(
    title: str,
    brand: str | None,
    price_str: str,
    orig_price_str: str | None = None,
    discount_pct: int | None = None,
    flag: str = "",
    sizes: list[str] | None = None,
    url: str = "",
    store: str = "",
    product_type: str = "",
    extra_text: str = "",
    last_resort: bool = False,
    us_ship_usd: float | None = None,
    ranking_mode: bool = False,
    is_rss_deal: bool = False,
) -> dict:
    """
    Comprehensive UA Resale Sniper evaluator.
    Returns dict: {ok, score, category, badges, reason, is_hype, is_steal, size_info, landed}.
    """
    b_canon = (brand or "").strip()
    if not b_canon:
        b_canon = find_matched_brand(title) or ""

    cat = detect_deal_category(title, url=url, product_type=product_type)
    size_info = analyze_resale_sizes(sizes, title=title, category=cat, url=url)

    def _reject(reason: str, score: int = 0) -> dict:
        return {
            "ok": False,
            "score": score,
            "category": cat,
            "badges": [],
            "reason": reason,
            "is_hype": False,
            "is_steal": False,
            "size_info": size_info,
            "landed": None,
        }

    # 0a. Global stop words (Dr. Martens, basketball, NBA, cardholders, tiny junk, niche sport shoes, skirts/blouses/dresses)
    if STOP_WORDS_REGEX.search(f"{title or ''} {product_type or ''}"):
        return _reject("stop_word")

    # 0. Strictly block ALL youth / teen / kids items (titles, URLs, Shopify tags & sizes like YS-YXL / 4Y-7Y / 8-20)
    if is_youth_or_kids_item(title=title, url=url, sizes=sizes, extra_text=f"{product_type} {extra_text}", category=cat):
        return _reject("youth_or_kids")

    # 0b. Strictly block basketball shoes/slides, NBA/league fan apparel & pure road/marathon/carbon running shoes
    if is_basketball_shoe(title=title, url=url, product_type=product_type):
        return _reject("basketball_shoe")
    if cat != "footwear" and is_nba_fan_apparel(title=title, url=url):
        return _reject("nba_fan_merch")
    if cat == "footwear" and is_pure_running_shoe(title=title, url=url, product_type=product_type):
        return _reject("pure_running_shoe")

    # 0c. Block paid-shipping / $150+-threshold boutiques & pure-running stores in strict resale mode
    if RESALE_STRICT_MODE and (url or store):
        u_low = f"{url or ''} {store or ''}".lower()
        if any(dom in u_low for dom in BLOCKED_PAID_SHIPPING_DOMAINS):
            return _reject("blocked_paid_shipping_store")

    # 1. Exclude low-margin / unwanted brands in strict personal resale mode
    if RESALE_STRICT_MODE and b_canon in RESALE_EXCLUDED_BRANDS:
        return _reject("excluded_brand")

    usd_val = price_to_usd(price_str)
    if usd_val is None or usd_val <= 1.0:
        if is_rss_deal and b_canon and b_canon not in RESALE_EXCLUDED_BRANDS:
            core_sitewide = ("Levi's", "Calvin Klein", "Nike", "Jordan", "Puma", "Adidas", "New Balance")
            is_allowed_brand = (b_canon in core_sitewide) or (b_canon in TIER1_RESALE_BRANDS)
            disc_ok = discount_pct is not None and (
                discount_pct >= 40
                or (
                    discount_pct >= 25
                    and bool(re.search(r"extra\s+\d{1,2}%\s*off.*(?:sale|clearance|outlet|markdown)", title or "", re.I))
                )
            )
            trusted_domains = (
                "6pm.com", "zappos.com", "nordstromrack.com", "shop.simon.com",
                "shoebacca.com", "footlocker.com", "backcountry.com", "evo.com",
                "joesnewbalanceoutlet.com", "slickdeals.net",
            )
            u_host = urlparse(url or "").netloc.lower()
            is_trusted_url = is_official_brand_url(b_canon, url) or any(
                u_host == d or u_host.endswith("." + d) for d in trusted_domains
            )
            if is_allowed_brand and disc_ok and is_trusted_url:
                sitewide_score = 64 if b_canon in core_sitewide else 58
                return {
                    "ok": True,
                    "score": sitewide_score,
                    "category": cat,
                    "badges": ["🔥 МАСШТАБНЫЙ СЕЙЛ / СТЕК ПРОМО"],
                    "reason": "official_sitewide_sale",
                    "is_hype": False,
                    "is_steal": False,
                    "size_info": size_info,
                    "landed": None,
                }
        # In strict personal resale mode, skip generic percentage-only banners with no real item price
        if RESALE_STRICT_MODE:
            return _reject("no_concrete_price")
        is_us = ("США" in flag) or ("US" in flag)
        if is_us and discount_pct is not None and discount_pct >= MIN_DISCOUNT_PCT:
            return {
                "ok": True, "score": 50, "category": cat, "badges": [], "reason": "general_sale",
                "is_hype": False, "is_steal": False, "size_info": size_info, "landed": None,
            }
        return _reject("no_concrete_price")

    inferred_ship, inferred_lr = _infer_store_shipping_policy(store=store or flag, url=url, price_usd=usd_val)
    eff_us_ship = float(us_ship_usd) if us_ship_usd is not None else inferred_ship
    is_last_resort = bool(last_resort or inferred_lr)
    eff_buy_usd = round(usd_val + eff_us_ship, 2)

    # Compute effective discount from orig_price & clamp inflated 3P marketplace MSRPs (e.g. ShopSimon $311 On / $173 Crocs)
    orig_usd = price_to_usd(orig_price_str) if orig_price_str else None
    eff_disc = discount_pct
    max_msrp = REALISTIC_MAX_FOOTWEAR_MSRP.get(b_canon) if cat == "footwear" else None
    if max_msrp and orig_usd and orig_usd > max_msrp * 1.12:
        clamped_orig = max_msrp
        eff_disc = int(round((clamped_orig - usd_val) / clamped_orig * 100)) if clamped_orig > usd_val else 0
    elif (eff_disc is None or eff_disc <= 0) and orig_usd and orig_usd > usd_val:
        eff_disc = int(round((orig_usd - usd_val) / orig_usd * 100))

    # 2. Hard customs ceiling (~€150 Ukraine duty-free limit)
    if usd_val > RESALE_CUSTOMS_MAX_USD:
        return _reject("over_customs_limit")

    # 3. Dead-size-only rejection (keep US 13, 14, 15 — only reject micro/narrow/3XL+ leftovers!)
    if size_info.get("dead_size_only"):
        return _reject("dead_size_only")

    # 4. Lookup category price rules
    sweet_max, super_max, steal_usd = 25.0, 35.0, 14.0
    for c_name, _pat, s_max, sup_max, st_usd in CATEGORY_PRICE_RULES:
        if c_name == cat:
            sweet_max, super_max, steal_usd = s_max, sup_max, st_usd
            break

    is_steal = eff_buy_usd <= steal_usd
    is_hype = bool(HYPE_MODEL_RE.search(title or ""))
    is_gore_cordura = bool(GORE_CORDURA_RE.search(f"{title or ''} {url or ''}"))
    is_trash = bool(OUTLET_TRASH_RE.search(title or ""))

    if RESALE_STRICT_MODE and is_trash:
        return _reject("outlet_trash")

    # Strict footwear & brand-category quality gates in personal resale mode
    if RESALE_STRICT_MODE and cat == "footwear":
        if b_canon == "Puma" and not (PUMA_HYPE_RE.search(title or "") or is_gore_cordura):
            return _reject("puma_non_hype_footwear")
        if b_canon == "Adidas" and not (ADIDAS_ORIGINALS_RE.search(title or "") or is_hype or is_gore_cordura):
            return _reject("adidas_non_originals_footwear")
        if b_canon == "Asics" and not (ASICS_LIFESTYLE_RE.search(title or "") or is_gore_cordura):
            return _reject("asics_non_lifestyle_footwear")
        if b_canon == "Mizuno" and not (MIZUNO_LIFESTYLE_RE.search(title or "") or is_gore_cordura):
            return _reject("mizuno_non_lifestyle_footwear")
        if b_canon == "Crocs" and eff_buy_usd > 42.0 and not re.search(r"\b(?:pollex|salehe|mega\s*crush)\b", title or "", re.I):
            return _reject("crocs_overpriced")
        if GENERIC_SLIDE_SANDAL_RE.search(title or ""):
            if b_canon not in ("Crocs", "Birkenstock", "UGG") and not HYPE_SLIDE_RE.search(title or ""):
                return _reject("generic_slide_sandal")
    if RESALE_STRICT_MODE and cat in ("bags", "wallets") and b_canon == "Crocs":
        return _reject("crocs_non_footwear")

    # On RSS (Slickdeals/Reddit), a low % (<35%) usually means an extra promo/card discount on top of clearance
    # (e.g. "extra 25% off already included", "5% off w/ RedCard"), NOT total discount off MSRP.
    if is_rss_deal and eff_disc is not None and eff_disc < MIN_DISCOUNT_PCT:
        if is_steal or eff_buy_usd <= sweet_max or (cat == "footwear" and (is_hype or is_gore_cordura) and eff_buy_usd <= 82.0):
            eff_disc = None

    st_low = (store or "").lower()
    is_official_outlet_no_msrp = (
        eff_disc is None
        and not is_last_resort
        and ("joe's nb" in st_low or "joesnewbalance" in st_low or st_low.startswith("ebay • "))
    )

    # Explicit discount below threshold is rejected (unless ultra-steal price like $2–$10 brand tee or $15–$26 sneakers without MSRP)
    if eff_disc is not None and eff_disc < MIN_DISCOUNT_PCT:
        if not (is_steal and eff_disc >= 25):
            return _reject("discount_too_low")
    if eff_disc is None and not is_steal:
        if is_rss_deal or is_official_outlet_no_msrp:
            rss_no_disc_cap = min(super_max, 82.0) if (cat == "footwear" and (is_hype or is_gore_cordura)) else max(MAX_PRICE_NO_DISCOUNT_USD, sweet_max)
            if eff_buy_usd > rss_no_disc_cap:
                return _reject("no_discount_too_pricey")
        elif eff_buy_usd > MAX_PRICE_NO_DISCOUNT_USD:
            return _reject("no_discount_too_pricey")

    # Branded caps/hats (Hugo Boss, Lacoste, Armani, CK, Nike, NB, UA, Puma, Polo...) — easy one-size UA flip at <=$22 w/ >=45-50% off or <=$9 steal
    if cat == "caps_hats":
        if b_canon not in BRANDED_CAP_BRANDS:
            return _reject("cap_non_priority_brand")
        if (eff_disc is None or eff_disc < 45) and eff_buy_usd > 9.0:
            return _reject("cap_low_discount")

    # Minor accessories (socks/belts/gloves) require >=55% off OR ultra-steal <= $7 on priority brand
    if cat == "minor_accessories":
        if (eff_disc is None or eff_disc < MIN_ACCESSORY_DISCOUNT_PCT) and not (
            eff_buy_usd <= 7.0 and (b_canon in SUPER_CORE_UA_BRANDS or b_canon in TIER1_RESALE_BRANDS)
        ):
            return _reject("minor_accessory_low_discount")

    # Category upper price cap
    if eff_buy_usd > super_max:
        return _reject("over_category_super_cap")

    # Above sweet_max or expensive gate ($62+): strict category-aware super-deal gates
    if eff_buy_usd > RESALE_EXPENSIVE_GATE_USD or eff_buy_usd > sweet_max:
        d_req = eff_disc or 0
        if cat == "jeans":
            super_ok = (d_req >= 55)
        elif cat == "tops_shorts":
            super_ok = (d_req >= 55) and (
                b_canon in PREMIUM_APPAREL_BRANDS
                or b_canon in ("Levi's", "Calvin Klein", "Nike", "Jordan", "Puma", "Adidas", "New Balance", "Tommy Hilfiger")
            )
        elif cat == "hoodie_pants":
            super_ok = (d_req >= 55) and (
                is_hype
                or b_canon in PREMIUM_APPAREL_BRANDS
                or b_canon in ("Levi's", "Calvin Klein", "Nike", "Jordan", "Puma", "Adidas", "New Balance", "Tommy Hilfiger")
            )
        elif cat == "caps_hats":
            super_ok = (d_req >= 50)
        elif cat == "wallets":
            super_ok = (b_canon in TIER1_BAG_BRANDS) and (d_req >= 60)
        elif cat == "bags":
            super_ok = (b_canon in TIER1_BAG_BRANDS) and (d_req >= 60)
        elif cat == "outerwear":
            is_prem_outer = is_gore_cordura or bool(re.search(r"\b(?:nuptse|mcmurdo|down\s+sweater|nano\s+puff|puffer|parka)\b", title or "", re.I))
            super_ok = (d_req >= 60) or (is_prem_outer and d_req >= 55)
        elif cat == "footwear":
            is_prem_shoe = is_gore_cordura or bool(PREMIUM_HIGH_MSRP_FOOTWEAR_RE.search(title or ""))
            super_ok = (
                (d_req >= 45 and (is_hype or is_gore_cordura or is_prem_shoe))
                or (d_req >= 50 and b_canon in ("Nike", "Jordan", "Adidas", "Puma", "New Balance", "Asics", "Hoka", "On Running", "Salomon", "UGG", "Timberland", "Converse"))
                or ((is_rss_deal or is_official_outlet_no_msrp) and eff_disc is None and (is_hype or is_gore_cordura) and eff_buy_usd <= 82.0)
            )
        else:
            super_ok = d_req >= 65
        if not super_ok:
            return _reject("expensive_not_super_deal")

    # 5. Compute UA Resale Score (0..100)
    score = 0
    # Brand tier aligned with fastest-moving UA resale demand
    if b_canon == "Levi's":
        score += 28
    elif b_canon in ("Calvin Klein", "New Balance"):
        score += 26
    elif b_canon in ("Nike", "Jordan"):
        score += 24
    elif b_canon == "Adidas":
        score += 24 if (ADIDAS_ORIGINALS_RE.search(title or "") or cat != "footwear") else 20
    elif b_canon == "Puma":
        if cat != "footwear" or PUMA_HYPE_RE.search(title or "") or is_gore_cordura:
            score += 24
        else:
            score += 18
    elif b_canon == "The North Face":
        score += 14
    elif b_canon in TIER1_RESALE_BRANDS:
        score += 18
    elif b_canon in TIER2_RESALE_BRANDS:
        score += 11
    else:
        score += 3

    # Hype / Cash-cow silhouette + Gore-Tex/Cordura bonus vs outlet-trash penalty
    if is_hype:
        score += 26
    if is_gore_cordura and cat in ("footwear", "outerwear"):
        score += 14
    if is_trash:
        score -= 30

    # Discount depth
    d_val = eff_disc or 0
    if eff_disc is None and (is_rss_deal or is_official_outlet_no_msrp):
        if is_steal:
            score += 16
        elif eff_buy_usd <= sweet_max:
            score += 10
        elif is_hype or is_gore_cordura:
            score += 12
    elif d_val >= 70:
        score += 24
    elif d_val >= 60:
        score += 18
    elif d_val >= 50:
        score += 12
    elif d_val >= 40:
        score += 7
    elif d_val >= 35:
        score += 3

    # ROI / Low-entry-cost bonus (user loves low investment + high % profit, e.g. $2-$10 tees, $15-$25 jeans, $25-$45 shoes/bags!)
    if is_steal:
        score += 20
    elif eff_buy_usd <= sweet_max:
        score += 10
    elif eff_buy_usd > RESALE_EXPENSIVE_GATE_USD:
        score -= 6

    # Paid US domestic shipping penalty (discourage paid-ship last-resort stores unless truly massive steal)
    if eff_us_ship >= 6.0:
        score -= 8

    # Size liquidity + Big-size (US 13-15) bonus + No-size-risk bag/cap bonus
    # In ranking_mode, cap pre-loaded Shopify size bonuses so Nike/6pm/Zappos/Levi's (whose sizes load on PDP verify) aren't buried!
    size_bonus = 0
    if cat == "bags":
        score += 12
    elif cat in ("wallets", "caps_hats"):
        score += 10
    elif size_info.get("has_user_us13"):
        size_bonus += 14
    elif size_info.get("big_sizes"):
        size_bonus += 10

    if cat not in ("bags", "wallets", "caps_hats"):
        gc = int(size_info.get("good_count") or 0)
        if gc >= 4:
            size_bonus += 10
        elif gc >= 2:
            size_bonus += 5

    score += min(4, size_bonus) if ranking_mode else size_bonus

    # Colorway sellability
    if GOOD_COLOR_RE.search(title or ""):
        score += 6
    if HARD_COLOR_RE.search(title or "") and not is_steal:
        score -= 10

    score = max(0, min(100, score))

    # Build badges for clear visual scanning in Telegram
    badges: list[str] = []
    if score >= 76:
        badges.append("💎 ТОП ФЛИП")
    elif is_steal and score >= RESALE_MIN_SCORE:
        badges.append("🔥 СУПЕР-ЦЕНА (ВЫСОКИЙ ROI)")
    if is_gore_cordura and cat in ("footwear", "outerwear"):
        badges.append("🌧 GORE-TEX / CORDURA")
    if size_info.get("has_user_us13"):
        badges.append(f"🎯 ЕСТЬ ТВОЙ US {USER_SHOE_SIZE_US}")
    elif size_info.get("big_sizes"):
        badges.append(f"👟 BIG SIZE (US {', '.join(size_info['big_sizes'][:3])})")
    if cat == "bags":
        badges.append("👜 СУМКА/РЮКЗАК (БЕЗ РАЗМЕРОВ)")
    elif cat == "wallets":
        badges.append("👛 КОШЕЛЁК (БЕЗ РАЗМЕРОВ)")
    elif cat == "caps_hats":
        badges.append("🧢 КЕПКА/ШАПКА (ONE SIZE)")

    landed = estimate_ua_landed_cost(usd_val, cat, title, us_ship_usd=eff_us_ship)
    min_req_score = RESALE_LAST_RESORT_MIN_SCORE if is_last_resort else RESALE_MIN_SCORE
    ok = (not RESALE_STRICT_MODE) or (score >= min_req_score)
    return {
        "ok": ok,
        "score": score,
        "category": cat,
        "badges": badges,
        "reason": "ok" if ok else f"low_score:{score}",
        "is_hype": is_hype,
        "is_steal": is_steal,
        "size_info": size_info,
        "landed": landed,
    }


def evaluate_sniper_deal(
    title: str,
    price_str: str,
    effective_discount: int | None,
    flag: str,
    brand: str | None = None,
    sizes: list[str] | None = None,
    url: str = "",
) -> tuple[bool, bool]:
    """Backwards-compatible wrapper over evaluate_resale_deal() returning (should_post, is_sniper_hit)."""
    if not SNIPER_FILTER_ENABLED:
        usd_val = price_to_usd(price_str)
        if usd_val is not None and effective_discount is None and usd_val > MAX_PRICE_NO_DISCOUNT_USD:
            return False, False
        return True, False
    res = evaluate_resale_deal(
        title=title,
        brand=brand,
        price_str=price_str,
        discount_pct=effective_discount,
        flag=flag,
        sizes=sizes,
        url=url,
    )
    return res["ok"], bool(res["ok"] and (res["score"] >= 72 or res["is_steal"]))


# --- Automatic UA Market Price Lookup (Serper gl=ua) & Resale Card Helpers ---

_UA_PRICE_CACHE: dict[str, tuple[float, dict | None]] = {}
_UA_PRICE_DAILY_COUNTER: dict[str, object] = {"date": "", "count": 0}

UA_PRICE_UAH_RE = re.compile(
    r"(?:(?<!\d)(\d{1,2}[\s\u00a0.,]?\d{3}|\d{3,5})\s*(?:грн\.?|₴|uah)\b|\b(?:грн\.?|₴|uah)\s*(\d{1,2}[\s\u00a0.,]?\d{3}|\d{3,5})(?!\d))",
    re.IGNORECASE,
)


def _build_ua_search_query(brand: str, title: str, url: str = "") -> str:
    """Build a crisp Ukrainian Google/OLX/Shafa search query prioritizing SKU when available."""
    sku = extract_item_sku(url or "", title or "") if "extract_item_sku" in globals() else None
    if sku and len(sku) >= 5:
        return f"{brand} {sku}".strip()
    cleaned = clean_text(title or "")
    # Remove noisy filler phrases & store suffixes
    cleaned = re.sub(r"\b(?:men'?s?|women'?s?|unisex|adults?|casual|athletic|running|training|shoes?|sneakers?|price|sale|lower price|new)\b", " ", cleaned, flags=re.I)
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"[^A-Za-z0-9'\-\s]", " ", cleaned)
    words = [w for w in cleaned.split() if len(w) >= 2]
    # Ensure brand is present once at the start
    b_low = (brand or "").lower()
    if b_low and not (words and words[0].lower() in b_low):
        words = (brand or "").split() + words
    return " ".join(words[:6]).strip()


def build_ua_check_buttons(brand: str, title: str, url: str = "") -> list[InlineKeyboardButton]:
    """Return 1-click Ukrainian market check buttons (OLX, Shafa, Google UA)."""
    q = _build_ua_search_query(brand, title, url)
    if not q:
        return []
    q_enc = quote_plus(q)
    olx_slug = re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")
    return [
        InlineKeyboardButton(text="🇺🇦 OLX", url=f"https://www.olx.ua/uk/list/q-{olx_slug}/"),
        InlineKeyboardButton(text="🇺🇦 Shafa", url=f"https://shafa.ua/uk/search?search_text={q_enc}"),
        InlineKeyboardButton(text="🔎 Цены UA", url=f"https://www.google.com.ua/search?q={quote_plus(q + ' купити ціна грн')}"),
    ]


def build_ua_check_buttons_raw(brand: str, title: str, url: str = "") -> list[dict]:
    """Dict-format version of build_ua_check_buttons for raw Telegram Bot API JSON (us_browser_radar.py)."""
    q = _build_ua_search_query(brand, title, url)
    if not q:
        return []
    q_enc = quote_plus(q)
    olx_slug = re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")
    return [
        {"text": "🇺🇦 OLX", "url": f"https://www.olx.ua/uk/list/q-{olx_slug}/"},
        {"text": "🇺🇦 Shafa", "url": f"https://shafa.ua/uk/search?search_text={q_enc}"},
        {"text": "🔎 Цены UA", "url": f"https://www.google.com.ua/search?q={quote_plus(q + ' купити ціна грн')}"},
    ]


async def lookup_ua_market_price(brand: str, title: str, url: str = "", landed_uah: int | None = None) -> dict | None:
    """
    Query Google UA via Serper (gl=ua, hl=uk) to estimate real Ukrainian selling prices (UAH).
    Uses a 24h in-memory cache and strict daily budget (UA_PRICE_CHECK_DAILY_LIMIT) so credits never burn out.
    """
    if not (UA_PRICE_CHECK_ENABLED and SERPER_API_KEY):
        return None
    q_base = _build_ua_search_query(brand, title, url)
    if not q_base or len(q_base) < 4:
        return None
    cache_key = q_base.lower()
    now = time.time()
    cached = _UA_PRICE_CACHE.get(cache_key)
    if cached and (now - cached[0]) < 86400:
        return cached[1]

    today_str = datetime.now(KYIV_TZ).strftime("%Y-%m-%d")
    if _UA_PRICE_DAILY_COUNTER["date"] != today_str:
        _UA_PRICE_DAILY_COUNTER["date"] = today_str
        _UA_PRICE_DAILY_COUNTER["count"] = 0
    if int(_UA_PRICE_DAILY_COUNTER["count"]) >= UA_PRICE_CHECK_DAILY_LIMIT:
        return None

    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    try:
        _UA_PRICE_DAILY_COUNTER["count"] = int(_UA_PRICE_DAILY_COUNTER["count"]) + 1
        payload = {"q": f"{q_base} купити ціна грн", "gl": "ua", "hl": "uk", "num": 8}
        async with sess.post(
            "https://google.serper.dev/search",
            json=payload,
            headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
            timeout=aiohttp.ClientTimeout(total=12),
        ) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()

        prices: list[int] = []
        for item in (data.get("organic") or []):
            blob = f"{item.get('title') or ''} {item.get('snippet') or ''}"
            if item.get("priceRange"):
                blob += f" {item['priceRange']}"
            for m in UA_PRICE_UAH_RE.finditer(blob):
                raw_num = (m.group(1) or m.group(2) or "").replace(" ", "").replace("\u00a0", "").replace(",", "").replace(".", "")
                if not raw_num.isdigit():
                    continue
                val = int(raw_num)
                if 350 <= val <= 45000:
                    prices.append(val)

        if not prices:
            _UA_PRICE_CACHE[cache_key] = (now, None)
            return None

        prices.sort()
        # Trim extreme outliers if enough samples
        if len(prices) >= 4:
            prices = prices[1:-1]
        median_uah = prices[len(prices) // 2]
        low_uah = prices[0]
        high_uah = prices[-1]
        result = {
            "query": q_base,
            "samples": len(prices),
            "low_uah": low_uah,
            "median_uah": median_uah,
            "high_uah": high_uah,
        }
        if landed_uah and landed_uah > 0:
            uah_rate = float(EXCHANGE_RATES.get("UAH") or 41.5)
            profit_uah = median_uah - landed_uah
            result["profit_uah"] = profit_uah
            result["profit_usd"] = round(profit_uah / uah_rate, 1)
            result["mult"] = round(median_uah / landed_uah, 2)
        _UA_PRICE_CACHE[cache_key] = (now, result)
        return result
    except Exception as e:
        logger.debug("UA price lookup error (%s): %s", q_base, e)
        return None
    finally:
        if close_after:
            await sess.close()


def format_resale_economics_block(
    price_usd: float | None,
    category: str,
    title: str,
    resale_eval: dict | None = None,
    ua_market: dict | None = None,
) -> str:
    """Format Landed Cost in Ukraine (exact weight × $8.19/kg, no min) + UA Market comparison block for Telegram cards."""
    if not price_usd or price_usd <= 0:
        return ""
    landed = (resale_eval or {}).get("landed") or estimate_ua_landed_cost(price_usd, category, title)
    l_uah_str = f"{landed['landed_uah']:,}".replace(",", " ")
    customs_tag = " ⚠️ близко к €150" if landed.get("near_customs") else " ✅ без пошлины"
    w_kg = float(landed.get("weight_kg") or 0.5)
    w_str = f"{w_kg:.1f}" if round(w_kg * 10, 4) % 1 == 0 else f"{w_kg:.2f}"
    air_usd = float(landed.get("air_ship_usd") or landed.get("ship_usd") or 0.0)
    us_ship = float(landed.get("us_ship_usd") or 0.0)
    if us_ship > 0:
        ship_desc = f"~{w_str} кг × ${UA_AIR_RATE_PER_KG:.2f} = +${air_usd:.2f} + шип США ${us_ship:.2f}"
    else:
        ship_desc = f"~{w_str} кг × ${UA_AIR_RATE_PER_KG:.2f} = +${air_usd:.2f}"
    lines = [
        f"✈️ <b>В Украине ({ship_desc}):</b> <code>~${landed['landed_usd']:.2f} (~{l_uah_str} грн)</code>{customs_tag}"
    ]
    if ua_market and ua_market.get("median_uah"):
        lo_s = f"{ua_market['low_uah']:,}".replace(",", " ")
        hi_s = f"{ua_market['high_uah']:,}".replace(",", " ")
        med_s = f"{ua_market['median_uah']:,}".replace(",", " ")
        rng = f"~{lo_s}–{hi_s} грн" if ua_market["low_uah"] != ua_market["high_uah"] else f"~{med_s} грн"
        lines.append(f"🇺🇦 <b>Рынок UA:</b> {rng}")
        uah_rate = float(EXCHANGE_RATES.get("UAH") or 41.5)
        prof_uah = ua_market["median_uah"] - landed["landed_uah"]
        prof_usd = prof_uah / uah_rate
        mult = ua_market["median_uah"] / max(1, landed["landed_uah"])
        if prof_uah > 0:
            p_str = f"{prof_uah:,}".replace(",", " ")
            lines.append(f"💰 <b>Оценка профита:</b> <code>+{p_str} грн (+${prof_usd:.0f} | x{mult:.1f})</code>")
    return "\n" + "\n".join(lines)


def extract_page_promo(page_html: str) -> dict | None:
    """Extract an active store promo code + discount from visible text on a product page."""
    if not page_html:
        return None
    visible = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", page_html, flags=re.S | re.I)
    visible = clean_text(re.sub(r"<[^>]+>", " ", visible))
    patterns = [
        r"(?:extra\s+|take\s+|get\s+|save\s+)?(\d{1,2})\s*%\s*(?:off)?\s*.{0,50}?(?:use\s+|with\s+|w/\s*)?(?:promo\s+|coupon\s+)?code[:\s\"']+([A-Z0-9][A-Z0-9_-]{2,18})\b",
        r"(?:extra\s+|take\s+|get\s+|save\s+)(\d{1,2})\s*%\s*(?:off\s+)?(?:with|w/)\s+([A-Z0-9][A-Z0-9_-]{3,18})\b",
        r"(?:use\s+|with\s+|w/\s*)?(?:promo\s+|coupon\s+)?code[:\s\"']+([A-Z0-9][A-Z0-9_-]{2,18})\b.{0,70}?(?:for\s+|to\s+get\s+|to\s+save\s+)?(?:extra\s+)?(\d{1,2})\s*%\s*off",
    ]
    for idx, pat in enumerate(patterns):
        for match in re.finditer(pat, visible, re.IGNORECASE):
            if idx in (0, 1):
                pct = int(match.group(1))
                raw_code = match.group(2)
            else:
                raw_code = match.group(1)
                pct = int(match.group(2))
            code = raw_code.strip().upper()
            if code in PROMO_STOP_WORDS or not (5 <= pct <= 80):
                continue
            if any(ch.isdigit() for ch in code) or raw_code.isupper():
                return {"code": code, "pct": pct, "fixed": None, "fixed_cur": None, "source": "сайт магазина", "ts": time.time()}
    return None


def is_quiet_hours() -> bool:
    """Return True during Kyiv night quiet hours (default 23:00–08:00)."""
    hour = datetime.now(KYIV_TZ).hour
    if QUIET_START_HOUR > QUIET_END_HOUR:
        return hour >= QUIET_START_HOUR or hour < QUIET_END_HOUR
    return QUIET_START_HOUR <= hour < QUIET_END_HOUR


def _detect_promo_gender_scope(code: str | None, text: str = "") -> str | None:
    """Detect whether a promo code/banner applies only to women or men."""
    code_s = (code or "").strip().upper()
    if code_s:
        if re.search(r"WOMEN|WMN|LADIES", code_s):
            return "women"
        if re.search(r"(?<!WO)MENS?(?![A-Z])", code_s):
            return "men"
    t = (text or "").lower()
    if t and not re.search(r"\b(?:sitewide|everything|all\s+styles?|all\s+items?|men\s*(?:&|and|/)\s*women)\b", t):
        has_w = bool(re.search(r"\b(?:women'?s?|womens|ladies)\b", t))
        has_m = bool(re.search(r"(?<!wo)\b(?:men'?s?|mens)\b", t))
        if has_w and not has_m:
            return "women"
        if has_m and not has_w:
            return "men"
    return None


def _detect_item_gender(title: str = "", url: str = "") -> str | None:
    """Detect explicit item gender ('women' or 'men') from product title and URL path."""
    path = urlparse(url or "").path.lower() if url else ""
    blob = f"{title or ''} {path}".lower()
    has_w = bool(re.search(r"/(?:women|womens)(?:/|-|$)|\b(?:women'?s?|womens)\b", blob))
    has_m = bool(re.search(r"/(?:men|mens)(?:/|-|$)|(?<!wo)\b(?:men'?s?|mens)\b", blob))
    if has_w and not has_m:
        return "women"
    if has_m and not has_w:
        return "men"
    return None


async def load_active_promos_from_db() -> None:
    """Load non-expired store promos from Supabase on startup so promos survive restarts without re-notifying."""
    try:
        now_iso = datetime.now(timezone.utc).isoformat()
        res = await db_exec(
            lambda: supabase.table("active_promos").select("*").gt("expires_at", now_iso).execute()
        )
        loaded = 0
        for row in res.data or []:
            key = (row.get("brand") or "").strip().lower()
            code = (row.get("code") or "").strip().upper()
            if not key or not code:
                continue
            exp_ts = time.time() + PROMO_TTL_SECONDS
            try:
                exp_dt = datetime.fromisoformat(str(row["expires_at"]).replace("Z", "+00:00"))
                exp_ts = exp_dt.timestamp()
            except Exception:
                pass
            ACTIVE_STORE_PROMOS[key] = {
                "code": code,
                "pct": row.get("pct"),
                "fixed": row.get("fixed"),
                "fixed_cur": row.get("fixed_cur"),
                "source": row.get("source") or "DB",
                "ts": exp_ts - PROMO_TTL_SECONDS,
                "gender_scope": _detect_promo_gender_scope(code),
            }
            loaded += 1
        if loaded:
            logger.info("🎟 Загружено %d активных промокодов из Supabase.", loaded)
    except Exception as e:
        logger.debug("active_promos load skipped (table may not exist yet): %s", e)


def _schedule_promo_persist(brand_key: str, promo: dict) -> None:
    async def _save():
        try:
            expires_iso = datetime.fromtimestamp(promo["ts"] + PROMO_TTL_SECONDS, tz=timezone.utc).isoformat()
            await db_exec(
                lambda: supabase.table("active_promos")
                .upsert({
                    "brand": brand_key,
                    "code": promo["code"],
                    "pct": promo.get("pct"),
                    "fixed": promo.get("fixed"),
                    "fixed_cur": promo.get("fixed_cur"),
                    "source": promo.get("source") or "RSS",
                    "expires_at": expires_iso,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }, on_conflict="brand")
                .execute()
            )
        except Exception as e:
            logger.debug("active_promos save skipped: %s", e)

    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_save())
    except RuntimeError:
        pass


async def delete_promo_from_db(brand_key: str) -> None:
    try:
        await db_exec(lambda: supabase.table("active_promos").delete().eq("brand", brand_key).execute())
    except Exception:
        pass


OFFICIAL_BRAND_DOMAINS: dict[str, tuple[str, ...]] = {
    "nike": ("nike.com",),
    "jordan": ("nike.com",),
    "adidas": ("adidas.",),
    "puma": ("puma.com",),
    "new balance": ("newbalance.com", "joesnewbalanceoutlet.com"),
    "under armour": ("underarmour.",),
    "converse": ("converse.com",),
    "lacoste": ("lacoste.com",),
    "polo ralph lauren": ("ralphlauren.com",),
    "tommy hilfiger": ("tommy.com",),
    "calvin klein": ("calvinklein.",),
    "levi's": ("levi.com",),
    "hugo boss": ("hugoboss.com",),
    "armani exchange": ("armaniexchange.com",),
    "emporio armani": ("armani.com",),
    "asics": ("asics.com",),
    "mizuno": ("mizunousa.com",),
    "salomon": ("salomon.com",),
    "hoka": ("hoka.com",),
    "on running": ("on.com", "on-running.com"),
    "the north face": ("thenorthface.com",),
    "columbia": ("columbia.com",),
    "timberland": ("timberland.com",),
    "carhartt": ("carhartt.com", "carhartt-wip.com"),
    "patagonia": ("patagonia.com",),
    "crocs": ("crocs.com",),
    "coach": ("coach.com", "coachoutlet.com"),
    "michael kors": ("michaelkors.com",),
    "kate spade": ("katespade.com", "katespadeoutlet.com"),
    "marc jacobs": ("marcjacobs.com",),
    "gap": ("gap.com", "gapfactory.com"),
    "old navy": ("oldnavy.gap.com", "oldnavy.com"),
    "ugg": ("ugg.com",),
}


def is_official_brand_url(brand: str, url: str) -> bool:
    host = urlparse(url or "").netloc.lower()
    if not host:
        return False
    domains = OFFICIAL_BRAND_DOMAINS.get(brand.strip().lower())
    if not domains:
        return False
    return any(d in host for d in domains)


def _promo_source_priority(source: str | None) -> int:
    s = (source or "").lower()
    if s in ("вручную", "почта", "verified_cart"):
        return 3
    if s in ("nike.com", "сайт магазина", "авто в корзине", "gas", "official"):
        return 2
    return 1


def register_store_promo(
    brand: str,
    code: str,
    pct: int | None = None,
    fixed: float | None = None,
    fixed_cur: str | None = None,
    source: str = "RSS",
    force_update: bool = False,
) -> bool:
    """Store today's promo for a brand. Official/manual/email promos are never overwritten by third-party RSS codes."""
    if not brand or not code:
        return False
    key = brand.strip().lower()
    now = time.time()
    if key in ("nike", "jordan") and (source or "").strip().lower() == "rss":
        if (now - _NIKE_OFFICIAL_PROMO_ABSENT_TS) < 1800:
            return False
    new_prio = _promo_source_priority(source)
    existing = ACTIVE_STORE_PROMOS.get(key)
    if existing and (now - existing["ts"]) < PROMO_TTL_SECONDS:
        old_prio = _promo_source_priority(existing.get("source"))
        if new_prio < old_prio:
            return False
        if existing["code"] == code:
            old_pct = existing.get("pct")
            if pct and (not old_pct or pct > old_pct or (force_update and pct != old_pct)):
                existing["pct"] = pct
                existing["ts"] = now
                _schedule_promo_persist(key, existing)
                return bool(old_pct is None or pct > old_pct)
            existing["ts"] = now
            return False
        # Same priority: keep the better percentage discount if another code is already active today
        if new_prio == old_prio and existing.get("pct") and pct and pct < existing["pct"]:
            return False

    promo = {
        "code": code,
        "pct": pct,
        "fixed": fixed,
        "fixed_cur": fixed_cur,
        "source": source,
        "ts": now,
        "gender_scope": _detect_promo_gender_scope(code),
    }
    ACTIVE_STORE_PROMOS[key] = promo
    _schedule_promo_persist(key, promo)
    return True


async def notify_flash_sale_start(
    brand: str,
    headline: str,
    pct: int | None = None,
    code: str | None = None,
    url: str = "",
    auto_cart: bool = False,
) -> bool:
    """Send an instant Telegram alert to CHANNEL_ID when a major US brand sale / auto-cart extra discount starts (24h dedup)."""
    if not CHANNEL_ID or not brand:
        return False
    now_ts = time.time()
    today_key = datetime.now(KYIV_TZ).strftime("%Y-%m-%d")
    dedup_key = f"flash:{brand.strip().lower()}:{today_key}:{code or ('auto' if auto_cart else 'sale')}:{pct or 0}"
    if now_ts - FLASH_SALE_ALERT_CACHE.get(dedup_key, 0.0) < PROMO_TTL_SECONDS:
        return False
    # Also check DB dedup so container restarts don't re-post the same daily flash alert
    already, _ = await is_deal_already_posted(dedup_key, headline, brand=brand)
    if already:
        FLASH_SALE_ALERT_CACHE[dedup_key] = now_ts
        return False

    FLASH_SALE_ALERT_CACHE[dedup_key] = now_ts
    lines = [
        f"🚨 <b>СТАРТ АКЦИИ В США | {brand_to_hashtag(brand)}</b>",
        "⚡ <i>Перехватываем в первые минуты, пока байеры не выгребли ходовые и большие размеры!</i>\n",
        f"🔥 <b>{esc(headline)}</b>",
    ]
    if auto_cart and pct:
        lines.append(f"🛒 <b>Авто-скидка в корзине:</b> <b>-{pct}%</b> (применяется сама без кода!)")
    elif code and code != "AUTO_CART":
        disc_s = f" (-{pct}%)" if pct else ""
        lines.append(f"🎟 <b>Промокод:</b> <code>{esc(code)}</code>{disc_s}")
    elif pct:
        lines.append(f"💥 <b>Дополнительная скидка:</b> <b>-{pct}%</b>")

    kb = (
        InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⚡ Открыть сейл прямо сейчас", url=url)]])
        if url
        else None
    )
    try:
        await bot.send_message(
            CHANNEL_ID,
            "\n".join(lines),
            reply_markup=kb,
            disable_web_page_preview=True,
            disable_notification=is_quiet_hours(),
        )
        await save_posted_deal(deal_id=dedup_key, title=f"[FLASH] {headline[:120]}", brand=brand, url=url or None, discount_pct=pct)
        logger.info("🚨 Опубликован Flash Sale Start alert: [%s] %s", brand, headline[:70])
        return True
    except Exception as e:
        logger.warning("⚠️ Не удалось отправить Flash Sale alert (%s): %s", brand, e)
        return False


def get_active_promo_for_item(item: dict, page_promo: dict | None = None) -> dict | None:
    if page_promo and page_promo.get("code"):
        return page_promo
    now = time.time()
    candidates = []
    if item.get("brand"):
        candidates.append(item["brand"].strip().lower())
    url_brand = find_matched_brand(item.get("url"))
    if url_brand:
        candidates.append(url_brand.strip().lower())
    for key in candidates:
        promo = ACTIVE_STORE_PROMOS.get(key)
        if promo and (now - promo["ts"]) < PROMO_TTL_SECONDS:
            return promo
    return None


def apply_promo_to_price(price_str: str | None, promo: dict | None) -> str | None:
    if not price_str or not promo:
        return None
    amount, base = parse_price_amount(price_str)
    if amount is None or not base:
        return None
    symbol_map = {"USD": "$", "GBP": "£", "EUR": "€"}
    symbol = symbol_map.get(base, "$")
    discounted = None
    if promo.get("pct") and 1 <= promo["pct"] <= 95:
        discounted = amount * (1.0 - promo["pct"] / 100.0)
    elif promo.get("fixed") and promo.get("fixed_cur") == base and amount > promo["fixed"]:
        discounted = amount - promo["fixed"]
    if discounted is None or discounted <= 0:
        return None
    base_discounted = f"{symbol}{discounted:.2f}"
    return format_price_multi(base_discounted)


def format_promo_lines(price_str: str | None, promo: dict | None) -> list[str]:
    if not promo:
        return []
    code = promo.get("code")
    if not code and not promo.get("auto_cart"):
        return []
    disc_desc = ""
    if promo.get("pct"):
        disc_desc = f" (-{promo['pct']}%)"
    elif promo.get("fixed") and promo.get("fixed_cur"):
        sym = {"USD": "$", "GBP": "£", "EUR": "€"}.get(promo["fixed_cur"], "$")
        disc_desc = f" (-{sym}{promo['fixed']:.0f})"
    if code == "AUTO_CART" or (not code and promo.get("auto_cart")):
        lines = [f"🛒 <b>Авто-скидка в корзине:</b> <b>-{promo.get('pct') or ''}%</b> (без промокода!)"]
        discounted_multi = apply_promo_to_price(price_str, promo)
        if discounted_multi:
            lines.append(f"🔥 <b>Итого в корзине сейчас:</b> <code>{esc(discounted_multi)}</code>")
        return lines
    verified_tag = " ✅" if (promo.get("source") or "").lower() == "verified_cart" else ""
    lines = [f"🎟 <b>Промокод сегодня:</b> <code>{esc(code)}</code>{disc_desc}{verified_tag}"]
    discounted_multi = apply_promo_to_price(price_str, promo)
    if discounted_multi:
        lines.append(f"🔥 <b>С промокодом сейчас:</b> <code>{esc(discounted_multi)}</code>")
    return lines


SHIPPING_THRESHOLD_PRICE_RE = re.compile(
    r"(?:free\s+(?:ship(?:ping)?|s&h)\s+(?:(?:w/|with|on|over|at|orders?\s+(?:of|over)?)\s+)?\$?\d+(?:\.\d{1,2})?\+?"
    r"|(?:w/|with|on|over|spend|orders?\s+of|orders?\s+over|min\.?)\s*\$\d+(?:\.\d{1,2})?\+?"
    r"|\$\d+(?:\.\d{1,2})?\+?\s+(?:order|orders|purchase|minimum|min\.?|shipping)"
    r"|\$\d+(?:\.\d{1,2})?\s+off\b)",
    re.IGNORECASE,
)


def extract_price(title: str, summary: str) -> str:
    clean_t = SHIPPING_THRESHOLD_PRICE_RE.sub(" ", title or "")
    clean_s = SHIPPING_THRESHOLD_PRICE_RE.sub(" ", re.sub(r"<[^>]+>", " ", summary or ""))
    price_pattern = r"(\$\d+(?:\.\d{1,2})?|\b\d+(?:[.,]\d{1,2})?\s*€|€\s*\d+(?:[.,]\d{1,2})?|£\d+(?:\.\d{1,2})?)"
    final_price_re = r"(?:=|->|→)\s*(\$\d+(?:\.\d{1,2})?)"

    # 1. Explicit final price or concrete price in title always wins
    m_final_t = re.search(final_price_re, clean_t)
    if m_final_t:
        return m_final_t.group(1)
    match_title = re.findall(price_pattern, clean_t)
    if match_title:
        return match_title[0]

    # 2. If title itself is a sitewide % banner or fixed spend-% offer, avoid grabbing shipping threshold from summary
    banner_t = re.search(r"^\s*(?:up\s+to\s+|extra\s+)?(\d{1,2}%\s*(?:off|від|от)\b)", title or "", re.IGNORECASE)
    if banner_t:
        return f"🔥 СЕЙЛ ({banner_t.group(1).strip().upper()})"
    spend_re = r"(\d{1,2}%\s*(?:off|від|от)\s+(?:orders?\s+(?:of|over)\s+)?(?:\$\d+(?:\.\d{1,2})?\+?|\d+(?:[.,]\d{1,2})?\s*[€£]))"
    spend_t = re.findall(spend_re, title or "", re.IGNORECASE)
    if spend_t:
        return f"🔥 СЕЙЛ ({spend_t[0].strip().upper()})"

    # 3. Bundle offer in title
    bundle_re = r"(\b(?:buy\s*)?\d+\s*(?:for|por)\s*(?:\$\d+(?:\.\d{1,2})?|\d+(?:[.,]\d{1,2})?\s*[€£]))"
    bundle_t = re.findall(bundle_re, title or "", re.IGNORECASE)
    if bundle_t:
        return bundle_t[0].strip()

    # 4. Concrete price in summary (prefer '= $XX.XX' final computed price)
    if clean_s:
        m_final_s = re.search(final_price_re, clean_s)
        if m_final_s:
            return m_final_s.group(1)
        match_summary = re.findall(price_pattern, clean_s)
        if match_summary:
            return match_summary[0]

    # 5. Fallback to spend / bundle / percentage banners across title + summary
    text = f"{title} {clean_s}"
    spend_match = re.findall(spend_re, text, re.IGNORECASE)
    if spend_match:
        return f"🔥 СЕЙЛ ({spend_match[0].strip().upper()})"
    bundle_match = re.findall(bundle_re, text, re.IGNORECASE)
    if bundle_match:
        return bundle_match[0].strip()
    pct_match = re.findall(r"(\d+%\s*off|extra\s*\d+%)", text, re.IGNORECASE)
    if pct_match:
        return f"🔥 СЕЙЛ ({pct_match[0].strip().upper()})"
    return "🔥 СЕЙЛ НА САЙТЕ"


def extract_best_link(summary: str, default_link: str) -> str:
    if not summary:
        return default_link
    urls = re.findall(r'href=["\'](https?://[^"\']+)["\']', summary, re.IGNORECASE)
    non_store_domains = (
        "youtube.com", "youtu.be", "runrepeat.com", "imgur.com", "redd.it",
        "instagram.com", "tiktok.com", "facebook.com", "twitter.com", "x.com",
        "shoop.de", "topcashback.", "trustpilot.", "wikipedia.org",
    )
    redirect_kws = ["sdtid", "buyfromdeal", "pno=", "lw/", "redirect", "out/", "checkout", "couponcabin", "bradsdeals"]
    for url in urls:
        u_low = url.lower()
        if any(bad in u_low for bad in non_store_domains):
            continue
        if any(kw in u_low for kw in redirect_kws):
            return html.unescape(url)
    forum_domains = (
        "slickdeals.net", "dealnews.com", "bradsdeals.com", "couponcabin.com",
        "reddit.com", "mydealz.de", "chollometro.com", "hotukdeals.com",
        "dealabs.com", "pepper.pl", "pepper.it",
    )
    for url in urls:
        u_low = url.lower()
        if any(bad in u_low for bad in non_store_domains) or any(domain in u_low for domain in forum_domains):
            continue
        return html.unescape(url)
    return default_link


def extract_hd_image(entry, summary: str) -> str | None:
    url = None
    if hasattr(entry, "media_content") and entry.media_content:
        url = entry.media_content[0].get("url")
    elif hasattr(entry, "media_thumbnail") and entry.media_thumbnail:
        url = entry.media_thumbnail[0].get("url")
    elif hasattr(entry, "enclosures") and entry.enclosures:
        url = entry.enclosures[0].get("href")

    raw_html = ""
    if hasattr(entry, "content") and entry.content:
        raw_html += entry.content[0].get("value", "")
    if summary:
        raw_html += " " + summary

    if not url:
        reddit_img_matches = re.findall(r'(https?://(?:i|preview|external-preview)\.redd\.it/[^\s"\'<>]+)', raw_html, re.IGNORECASE)
        if reddit_img_matches:
            url = reddit_img_matches[0].replace("&amp;", "&")

    if not url and raw_html:
        img_matches = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', raw_html, re.IGNORECASE)
        for img_url in img_matches:
            if not any(stop in img_url.lower() for stop in ["beacon", "tracking", ".gif", "1x1", "avatar", "logo"]):
                url = img_url
                break

    if not url:
        return None
    url = html.unescape(url).strip()
    if url.startswith("//"):
        url = "https:" + url
    elif url.startswith("/"):
        url = "https://slickdeals.net" + url

    if "slickdeals.net" in url:
        url = re.sub(r"/\d+x\d+/", "/800x800/", url)
        url = re.sub(r"_(?:thumb|small|medium)\.", ".", url)
    return url


def extract_title_from_url(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    path_parts = [p for p in parsed.path.strip("/").split("/") if p]
    ignore_words = {
        "en_us", "us", "en", "clothing", "men", "women", "apparel",
        "mens-outerwear", "outerwear", "pants", "shoes", "p", "t", "uk", "dp", "product", "products",
    }
    sku_like_re = re.compile(
        r"^(?:\d+|[A-Za-z]{1,3}\d{3,}[A-Za-z0-9]*|[A-Za-z0-9]{5,}-\d{2,4}|[A-Za-z0-9]{6,10})$"
    )
    for part in reversed(path_parts):
        cleaned_part = re.sub(r"\.html?$", "", part, flags=re.IGNORECASE)
        if not cleaned_part or cleaned_part.lower() in ignore_words:
            continue
        # Skip bare SKU/ID segments (no hyphenated words, or SKU patterns like CD6404-100 / A85660006 / B75806)
        if sku_like_re.fullmatch(cleaned_part) and sum(ch.isdigit() for ch in cleaned_part) >= 3:
            continue
        if len(cleaned_part) <= 3 or not re.search(r"[A-Za-z]{2,}", cleaned_part):
            continue
        # Strip Nike random mixed-case hash tail (e.g. p-6000-shoes-XkgpKW -> p-6000-shoes)
        if "nike.com" in host:
            m_tail = re.search(r"-([A-Za-z0-9]{5,8})$", cleaned_part)
            if m_tail:
                tail = m_tail.group(1)
                if any(c.isupper() for c in tail) and any(c.islower() for c in tail):
                    cleaned_part = cleaned_part[:m_tail.start()]
        # Preserve hyphenated model codes like p-6000 or xt-6 while turning other hyphens into spaces
        tokens = re.split(r"[_]+", cleaned_part)
        words: list[str] = []
        for chunk in tokens:
            chunk = re.sub(r"\b([A-Za-z]{1,2})-(\d{1,4})\b", r"\1__HYPH__\2", chunk)
            for w in chunk.split("-"):
                if not w:
                    continue
                if "__HYPH__" in w:
                    words.append(w.replace("__HYPH__", "-").upper())
                else:
                    words.append(w.title())
        if words:
            return " ".join(words)
    return "Брендовая вещь"


def extract_levis_image(url: str) -> str | None:
    sku_match = re.search(r"/p/([A-Za-z0-9]+)", url)
    if sku_match:
        return f"https://lsco.scene7.com/is/image/lsco/{sku_match.group(1)}-front-pdp?wid=800&hei=800&fmt=jpeg&qlt=85"
    return None


LEVIS_SWATCH_RE = re.compile(
    r"(?:swatch|color[-_]?chip|fabric|thumb|icon|badge|(?:^|[_/-])(?:sw|cs|sw\d+)(?:[_/-]|$))",
    re.IGNORECASE,
)


def _normalize_levis_scene7_url(raw_url: str) -> str | None:
    if not raw_url:
        return None
    u = re.sub(r"\\u002f|\\/", "/", raw_url, flags=re.IGNORECASE)
    u = html.unescape(u).strip()
    if u.startswith("//"):
        u = "https:" + u
    elif u.startswith("http://"):
        u = "https://" + u[len("http://"):]
    base = u.split("?", 1)[0]
    if not re.fullmatch(r"https://lsco(?:global)?\.scene7\.com/is/image/[^\s<>\"']+", base, re.IGNORECASE):
        return None
    if LEVIS_SWATCH_RE.search(base):
        return None
    return f"{base}?fmt=jpeg&qlt=85&wid=800&hei=1000"


def _extract_levis_image_from_body(body: str, start: int, end: int, sku: str) -> str | None:
    if not body or not sku:
        return None
    window = body[max(0, start - 1500): min(len(body), end + 2500)]
    window = re.sub(r"\\u002f|\\/", "/", window, flags=re.IGNORECASE)
    sku_low = sku.lower()
    dashed_low = f"{sku[:5]}-{sku[5:]}".lower() if len(sku) >= 9 else ""
    matches = re.findall(
        r'https?://lsco(?:global)?\.scene7\.com/is/image/[^"\'\\\s<>]+',
        window,
        re.IGNORECASE,
    )

    def _rank(base_low: str) -> int:
        if any(tok in base_low for tok in ("_glo_cm_da", "_glo_cm_fv", "-front-pdp")):
            return 0
        if any(tok in base_low for tok in ("_glo_cm_d1", "_glo_cm_sv", "-dynamic1-pdp", "-alt1-pdp", "-side-pdp")):
            return 1
        return 2

    ranked: list[tuple[int, int, str]] = []
    for idx, raw in enumerate(matches):
        base_low = raw.split("?", 1)[0].lower()
        if LEVIS_SWATCH_RE.search(base_low):
            continue
        if sku_low in base_low or (dashed_low and dashed_low in base_low):
            norm = _normalize_levis_scene7_url(raw)
            if norm:
                ranked.append((_rank(base_low), idx, norm))

    if not ranked:
        return None
    ranked.sort(key=lambda t: (t[0], t[1]))
    return ranked[0][2]


async def _is_valid_scene7_product_image(img_url: str, client: aiohttp.ClientSession) -> bool:
    if not img_url:
        return False
    base = img_url.split("?", 1)[0]
    if LEVIS_SWATCH_RE.search(base):
        return False
    try:
        async with client.get(
            f"{base}?req=props,json",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=aiohttp.ClientTimeout(total=4),
            allow_redirects=True,
        ) as resp:
            if resp.status != 200:
                return False
            txt = await resp.text()
            if "s7jsonResponse" not in txt or "s7jsonError" in txt:
                return False
            wm = re.search(r'"image\.width":"(\d+)"', txt)
            hm = re.search(r'"image\.height":"(\d+)"', txt)
            if not wm or not hm:
                return False
            w = int(wm.group(1))
            h = int(hm.group(1))
            return max(w, h) >= 400 and min(w, h) >= 240
    except Exception:
        return False


def _levis_image_candidates(sku: str, product_url: str = "") -> list[str]:
    u = (product_url or "").lower()
    is_women = "/women/" in u or "/womens-" in u
    is_men = (not is_women) and ("/men/" in u or "/mens-" in u)
    is_bottom = bool(re.search(r"/(?:jeans|pants|shorts|skirts|bottoms|chinos|trousers|overalls)(?:/|$|-)", u))
    is_acc = bool(re.search(r"/(?:accessories|belts|hats|bags)(?:/|$|-)", u))

    if is_women:
        first = "WA" if is_acc else ("WB" if is_bottom else "WT")
        base_order = (first, "WT", "WB", "WA", "MT", "MB", "MA")
    elif is_men:
        first = "MA" if is_acc else ("MB" if is_bottom else "MT")
        base_order = (first, "MT", "MB", "MA", "WT", "WB", "WA")
    else:
        first = "MB" if is_bottom else "MT"
        base_order = (first, "MT", "WT", "MB", "WB", "MA", "WA")

    candidates: list[str] = []
    if len(sku) >= 9:
        dashed = f"{sku[:5]}-{sku[5:]}"
        for prefix in dict.fromkeys(base_order):
            candidates.append(
                f"https://lscoglobal.scene7.com/is/image/lscoglobal/{prefix}_{dashed}_GLO_CM_DA?fmt=jpeg&qlt=85&wid=800&hei=1000"
            )
        candidates.append(
            f"https://lscoglobal.scene7.com/is/image/lscoglobal/{first}_{dashed}_GLO_CM_FV?fmt=jpeg&qlt=85&wid=800&hei=1000"
        )

    candidates.extend([
        f"https://lsco.scene7.com/is/image/lsco/{sku}-front-pdp?wid=800&hei=800&fmt=jpeg&qlt=85",
        f"https://lsco.scene7.com/is/image/lsco/{sku}-front-pdp-lse?wid=800&hei=800&fmt=jpeg&qlt=85",
        f"https://lsco.scene7.com/is/image/lsco/{sku}-front-pdp-ld?wid=800&hei=800&fmt=jpeg&qlt=85",
    ])
    return candidates


async def resolve_levis_image(
    sku: str,
    product_url: str = "",
    sess: aiohttp.ClientSession | None = None,
) -> str | None:
    if not sku:
        return None
    candidates = _levis_image_candidates(sku, product_url)
    if not candidates:
        return None

    client = sess or http_session
    close_after = client is None
    if client is None:
        client = aiohttp.ClientSession()

    async def _check_ok(img_url: str) -> str | None:
        if await _is_valid_scene7_product_image(img_url, client):
            return img_url
        return None

    try:
        hit = await _check_ok(candidates[0])
        if hit:
            return hit
        results = await asyncio.gather(*(_check_ok(u) for u in candidates[1:]))
        for res in results:
            if res:
                return res
    finally:
        if close_after:
            await client.close()
    return None


def extract_tnf_image(url: str) -> str | None:
    sku_match = re.search(r"(NF0A[A-Za-z0-9]+)", url, re.IGNORECASE)
    if not sku_match:
        return None
    sku = sku_match.group(1).upper()
    qs = parse_qs(urlparse(url).query)
    color = (qs.get("color") or qs.get("colour") or [""])[0].strip().upper()
    if color:
        return f"https://assets.thenorthface.com/image/upload/f_jpg,w_800/{sku}{color}-HERO"
    return f"https://assets.thenorthface.com/image/upload/f_jpg,w_800/{sku}-HERO"


def normalize_image_url(img_url: str | None, page_url: str) -> str | None:
    if not img_url:
        return None
    img_url = html.unescape(img_url).strip()
    if not img_url or img_url.startswith("data:"):
        return None
    if img_url.startswith("//"):
        return "https:" + img_url
    if img_url.startswith("/"):
        return urljoin(page_url, img_url)
    return img_url


def extract_meta_content(page_html: str, prop_name: str) -> str | None:
    escaped = re.escape(prop_name)
    patterns = [
        rf'<meta[^>]+(?:property|name)=["\']{escaped}["\'][^>]+content=["\']([^"\']+)["\']',
        rf'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']{escaped}["\']',
    ]
    for pat in patterns:
        match = re.search(pat, page_html, re.IGNORECASE)
        if match:
            return html.unescape(match.group(1)).strip()
    return None


def extract_page_image(page_html: str, page_url: str) -> str | None:
    for prop in ("og:image:secure_url", "og:image", "twitter:image", "twitter:image:src"):
        val = extract_meta_content(page_html, prop)
        norm = normalize_image_url(val, page_url)
        if norm:
            return norm

    json_img = (
        re.search(r'"image"\s*:\s*"(https?:\\?/\\?/[^"\\]+(?:\.(?:jpg|jpeg|png|webp)[^"\\]*|[^"\\]*))"', page_html, re.IGNORECASE)
        or re.search(r'"image"\s*:\s*\[\s*"(https?:\\?/\\?/[^"\\]+)"', page_html, re.IGNORECASE)
    )
    if json_img:
        candidate = json_img.group(1).replace("\\/", "/")
        norm = normalize_image_url(candidate, page_url)
        if norm and not any(bad in norm.lower() for bad in ("logo", "icon", "sprite", "placeholder", ".svg")):
            return norm

    link_img = re.search(r'<link[^>]+rel=["\']image_src["\'][^>]+href=["\']([^"\']+)["\']', page_html, re.IGNORECASE)
    if link_img:
        return normalize_image_url(link_img.group(1), page_url)

    return None


def is_out_of_stock(page_html: str) -> bool:
    if re.search(r'"availability"\s*:\s*"(?:https?://schema\.org/)?OutOfStock"', page_html, re.IGNORECASE):
        if re.search(r'"availability"\s*:\s*"(?:https?://schema\.org/)?InStock"', page_html, re.IGNORECASE):
            return False
        return True
    if re.search(r'<meta[^>]+availability[^>]+content=["\'](?:out of stock|oos|sold out)["\']', page_html, re.IGNORECASE):
        return True
    return False


DEAD_PAGE_TITLE_RE = re.compile(
    r"\b(?:page\s+not\s+found|404|item\s+not\s+found|product\s+not\s+found|no\s+longer\s+available|sorry\s+about\s+that)\b",
    re.IGNORECASE,
)
DEAD_PAGE_BODY_MARKERS: tuple[str, ...] = (
    "sorry about that",
    "we couldn't find the page",
    "we could not find the page",
    "can't find the page",
    "cannot find the page",
    "page you're looking for",
    "page you are looking for",
    "product is no longer available",
    "this item is no longer available",
    "item is no longer available",
    "this product is currently unavailable",
    "sorry, this item is currently unavailable",
)
BLOCKED_PAGE_MARKERS: tuple[str, ...] = (
    "access denied",
    "attention required",
    "just a moment",
    "verify you are human",
    "reference #",
    "perimeterx",
    "px-captcha",
    "enable javascript and cookies to continue",
    "istlwashere",
    "we've noticed some unusual activity",
    "apply to join the nordstrom affiliate network",
)


def extract_live_price_from_html(page_html: str, url: str) -> float | None:
    """Extract a reliable live USD product price from JSON-LD or product meta tags."""
    if not page_html or detect_currency_symbol(page_html, url) != "$":
        return None

    # 1. JSON-LD Product offers (prefer InStock offers)
    instock_prices: list[float] = []
    any_prices: list[float] = []
    for block in re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page_html, re.S | re.I):
        try:
            parsed = json.loads(block.strip())
        except Exception:
            continue
        stack = parsed if isinstance(parsed, list) else [parsed]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
                continue
            if not isinstance(node, dict):
                continue
            if "@graph" in node and isinstance(node["@graph"], list):
                stack.extend(node["@graph"])
            node_type = str(node.get("@type") or "").lower()
            if "product" not in node_type:
                continue
            offers = node.get("offers")
            if not offers:
                continue
            offer_list = offers if isinstance(offers, list) else [offers]
            for off in offer_list:
                if not isinstance(off, dict):
                    continue
                cur = str(off.get("priceCurrency") or "USD").upper()
                if cur and cur != "USD":
                    continue
                raw_p = off.get("price") or off.get("lowPrice")
                if raw_p is None:
                    continue
                try:
                    val = float(str(raw_p).replace("$", "").replace(",", "").strip())
                except ValueError:
                    continue
                if 1.0 <= val <= 5000.0:
                    avail = str(off.get("availability") or "").lower()
                    if "instock" in avail:
                        instock_prices.append(val)
                    elif "outofstock" not in avail:
                        any_prices.append(val)
    if instock_prices:
        return round(min(instock_prices), 2)
    if any_prices:
        return round(min(any_prices), 2)

    # 2. Explicit OpenGraph / product price meta tags
    for prop in ("product:price:amount", "og:price:amount"):
        raw_meta = extract_meta_content(page_html, prop)
        if raw_meta and re.fullmatch(r"\d+(?:\.\d{1,2})?", raw_meta.strip()):
            val = float(raw_meta.strip())
            if 1.0 <= val <= 5000.0:
                return round(val, 2)

    # 3. Microdata itemprop="price"
    m_item = re.search(r'itemprop=["\']price["\'][^>]+content=["\'](\d+(?:\.\d{1,2})?)["\']', page_html, re.IGNORECASE)
    if m_item:
        val = float(m_item.group(1))
        if 1.0 <= val <= 5000.0:
            return round(val, 2)

    return None


def is_dead_product_html(page_html: str) -> bool:
    """Return True if an HTML page clearly indicates 404, removed product, or completely out of stock."""
    if not page_html:
        return False
    if is_out_of_stock(page_html):
        return True
    title_m = re.search(r"<title[^>]*>(.*?)</title>", page_html, re.S | re.I)
    if title_m and DEAD_PAGE_TITLE_RE.search(html.unescape(title_m.group(1))):
        return True
    visible = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", page_html[:120000], flags=re.S | re.I)
    visible = clean_text(re.sub(r"<[^>]+>", " ", visible))[:4500].lower()
    return any(marker in visible for marker in DEAD_PAGE_BODY_MARKERS)


async def verify_url_live_http(url: str) -> tuple[str, float | None, str | None]:
    """
    Lightweight zero-cost pre-publish check via curl_cffi.
    Returns (status, live_price_usd, page_html) where status is 'live', 'dead', or 'blocked'.
    """
    if not url or not url.startswith("http"):
        return "blocked", None, None
    qs = parse_qs(urlparse(url).query)
    real_url = qs.get("murl", [url])[0]
    orig_path = (urlparse(real_url).path or "").strip("/")
    try:
        async with AsyncSession() as s:
            resp = await s.get(real_url, impersonate="chrome", timeout=10, allow_redirects=True)
            code = resp.status_code
            if code in (404, 410):
                return "dead", None, None
            if code != 200:
                return "blocked", None, None
            final_url = str(resp.url or real_url)
            if "siteclosed." in final_url.lower():
                return "blocked", None, None
            final_path = (urlparse(final_url).path or "").strip("/").lower()
            if any(tok in final_path for tok in ("404", "not-found", "page-not-found")):
                return "dead", None, None
            if orig_path and len(orig_path.split("/")) >= 2 and final_path in ("", "en", "us", "us/en", "en-us", "home"):
                return "dead", None, None
            page_html = resp.text or ""
            head_low = page_html[:15000].lower()
            if any(m in head_low for m in ("istlwashere", "siteclosed.", "we've noticed some unusual activity")):
                return "blocked", None, None
            if len(page_html) < 25000 and any(bm in head_low for bm in BLOCKED_PAGE_MARKERS):
                return "blocked", None, None
            if "<script" in head_low:
                t_m = re.search(r"<title[^>]*>(.*?)</title>", page_html[:15000], re.S | re.I)
                title_txt = clean_text(html.unescape(t_m.group(1))) if t_m else ""
                if not title_txt:
                    shell_vis = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", page_html[:60000], flags=re.S | re.I)
                    shell_vis = clean_text(re.sub(r"<[^>]+>", " ", shell_vis))
                    if len(shell_vis) < 40:
                        return "blocked", None, None
            if is_dead_product_html(page_html):
                return "dead", None, None
            live_price = extract_live_price_from_html(page_html, final_url)
            return "live", live_price, page_html
    except Exception:
        return "blocked", None, None


def detect_currency_symbol(page_html: str, url: str) -> str:
    currency_match = (
        re.search(r'"priceCurrency"\s*:\s*"([A-Z]{3})"', page_html, re.IGNORECASE)
        or re.search(r'(?:og|product):price:currency["\'][^>]+content=["\']([A-Z]{3})["\']', page_html, re.IGNORECASE)
    )
    if currency_match:
        code = currency_match.group(1).upper()
        if code == "EUR":
            return "€"
        if code == "GBP":
            return "£"
        if code == "USD":
            return "$"
    host = urlparse(url).netloc.lower()
    if host.endswith(".co.uk") or ".uk" in host:
        return "£"
    if any(host.endswith(tld) for tld in (".de", ".fr", ".es", ".it", ".eu", ".nl")):
        return "€"
    return "$"


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        key = item.strip()
        if key and key.lower() not in seen:
            seen.add(key.lower())
            out.append(key)
    return out


async def fetch_nike_sizes(page_html: str, url: str, session: AsyncSession) -> tuple[list[str], bool | None]:
    """Parse Nike __NEXT_DATA__ + available_gtins/v3 API to get exact in-stock sizes for any Nike shoes or apparel."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page_html, re.S)
    if not m:
        return [], None
    try:
        data = json.loads(m.group(1))
        page_props = data.get("props", {}).get("pageProps", {})
        selected = page_props.get("selectedProduct") or {}
        sizes_meta = selected.get("sizes") or []
        style_color = selected.get("styleColor")
        if not style_color:
            # Extract styleColor from URL tail like .../CD6404-002
            path_tail = urlparse(url).path.rstrip("/").split("/")[-1]
            if re.match(r"^[A-Z0-9]{5,7}-[A-Z0-9]{3}$", path_tail, re.IGNORECASE):
                style_color = path_tail.upper()
        if not sizes_meta or not style_color:
            return [], None

        gtin_to_size: dict[str, tuple[int, str]] = {}
        for idx, s in enumerate(sizes_meta):
            label = (s.get("localizedLabel") or s.get("label") or "").strip()
            seq = s.get("sortSequence", idx)
            for g in s.get("gtins") or []:
                gtin = g.get("gtin")
                if gtin and label:
                    gtin_to_size[gtin] = (seq, label)

        path_lower = urlparse(url).path.lower()
        merch_group = "EU" if any(seg in path_lower for seg in ("/gb/", "/de/", "/fr/", "/es/", "/it/", "/pl/", "/nl/")) else "US"
        api_url = f"https://api.nike.com/deliver/available_gtins/v3?filter=styleColor({style_color})&filter=merchGroup({merch_group})"
        api_resp = await session.get(api_url, impersonate="chrome", timeout=10)
        if api_resp.status_code != 200:
            return [], None

        api_data = api_resp.json()
        available_pairs: list[tuple[int, str]] = []
        for obj in api_data.get("objects") or []:
            if obj.get("available") is True:
                gtin = obj.get("gtin")
                if gtin in gtin_to_size:
                    available_pairs.append(gtin_to_size[gtin])
        available_pairs.sort(key=lambda x: x[0])
        available_sizes = _dedupe_preserve_order([lbl for _, lbl in available_pairs])
        if available_sizes:
            return available_sizes, True
    except Exception as e:
        logger.debug("Nike size parse error for %s: %s", url, e)

    # Fallback: parse SSR <input id="grid-selector-input-<SIZE>" ...> radio buttons
    dom_sizes: list[str] = []
    for m_inp in re.finditer(r'<input\b[^>]*id=["\']grid-selector-input-([^"\']+)["\'][^>]*>', page_html, re.IGNORECASE):
        tag_str = m_inp.group(0)
        sz_lbl = m_inp.group(1).strip()
        if not sz_lbl:
            continue
        if re.search(r'(?<!-)\bdisabled\b|aria-disabled=["\']true["\']', tag_str, re.IGNORECASE):
            continue
        dom_sizes.append(sz_lbl)
    if dom_sizes:
        return _dedupe_preserve_order(dom_sizes), True
    return [], None


async def fetch_nike_active_promo() -> dict | None:
    """Fetch Nike's official active promo code from nike.com promo banner / sale pages."""
    global _NIKE_OFFICIAL_PROMO_ABSENT_TS
    candidate_urls = ["https://www.nike.com/w/sale-3yaep"]
    home_ok = False
    sale_ok = False
    try:
        async with AsyncSession() as s:
            # First discover active promo banner links from nike.com (e.g. Black Friday / Cyber Monday / Extra % Off)
            home = await s.get("https://www.nike.com/", impersonate="chrome", timeout=15)
            if home.status_code == 200:
                if len(home.text or "") > 50000:
                    home_ok = True
                p = extract_page_promo(home.text)
                if p:
                    _NIKE_OFFICIAL_PROMO_ABSENT_TS = 0.0
                    is_new = register_store_promo("Nike", p["code"], pct=p.get("pct"), source="nike.com")
                    if is_new and (p.get("pct") or 0) >= 20:
                        await notify_flash_sale_start(
                            "Nike",
                            f"Nike US запустил доп. скидку -{p.get('pct')}% на Sale!",
                            pct=p.get("pct"),
                            code=p["code"],
                            url="https://www.nike.com/w/sale-3yaep",
                        )
                    return p
                for m in re.finditer(r'href="(https://www\.nike\.com/w/[^"]+)"[^>]*>[^<]{0,60}%\s*Off', home.text, re.I):
                    if m.group(1) not in candidate_urls:
                        candidate_urls.insert(0, m.group(1))
                for m in re.finditer(r'href="(/w/[^"]*(?:black-friday|cyber|sale|promo|extra)[^"]*)"', home.text, re.I):
                    full_u = "https://www.nike.com" + m.group(1)
                    if full_u not in candidate_urls:
                        candidate_urls.append(full_u)

            for promo_url in candidate_urls[:4]:
                resp = await s.get(promo_url, impersonate="chrome", timeout=15)
                if resp.status_code == 200:
                    if promo_url == "https://www.nike.com/w/sale-3yaep" and len(resp.text or "") > 50000:
                        sale_ok = True
                    p = extract_page_promo(resp.text)
                    if p:
                        _NIKE_OFFICIAL_PROMO_ABSENT_TS = 0.0
                        is_new = register_store_promo("Nike", p["code"], pct=p.get("pct"), source="nike.com")
                        logger.info("🎟 Найден официальный промокод Nike: %s (-%s%%)", p["code"], p.get("pct"))
                        if is_new and (p.get("pct") or 0) >= 20:
                            await notify_flash_sale_start(
                                "Nike",
                                f"Nike US запустил доп. скидку -{p.get('pct')}% по коду {p['code']}!",
                                pct=p.get("pct"),
                                code=p["code"],
                                url=promo_url,
                            )
                        return p
            if home_ok and sale_ok:
                _NIKE_OFFICIAL_PROMO_ABSENT_TS = time.time()
                for bk in ("nike", "jordan"):
                    existing = ACTIVE_STORE_PROMOS.get(bk)
                    if existing and (
                        (existing.get("code") or "").upper() == "FINISH"
                        or (existing.get("source") or "").strip().lower() != "вручную"
                    ):
                        old_code = existing.get("code")
                        ACTIVE_STORE_PROMOS.pop(bk, None)
                        await delete_promo_from_db(bk)
                        logger.info("🧹 Промокод %s (%s) удалён — на nike.com акция завершилась.", bk.title(), old_code)
    except Exception as e:
        logger.debug("Nike active promo check error: %s", e)
    return None


def extract_runningwarehouse_pdp_sizes(page_html: str) -> list[str]:
    """Extract live in-stock shoe sizes from RunningWarehouse PDP attribute data-gtm_detail_styles='8.5/D,10.5/D,13.0/D,'."""
    if not page_html:
        return []
    m = re.search(r'data-gtm_detail_styles="([^"]+)"', page_html, re.IGNORECASE)
    if not m:
        return []
    raw_tokens = [t.strip() for t in m.group(1).split(",") if t.strip()]
    sizes: list[str] = []
    for tok in raw_tokens:
        parts = tok.split("/", 1)
        sz = parts[0].strip()
        width = parts[1].strip().upper() if len(parts) > 1 else ""
        if not sz:
            continue
        if sz.endswith(".0"):
            sz = sz[:-2]
        if width and width not in ("D", "B", "M"):
            sizes.append(f"{sz} {width}")
        else:
            sizes.append(sz)
    return _dedupe_preserve_order(sizes)


async def fetch_adidas_sizes(url: str, session: AsyncSession) -> tuple[list[str], bool | None]:
    """Fetch in-stock sizes from Adidas availability API if accessible."""
    sku_match = re.search(r"/([A-Z0-9]{6})\.html", url, re.IGNORECASE)
    if not sku_match:
        return [], None
    sku = sku_match.group(1).upper()
    parsed = urlparse(url)
    api_url = f"{parsed.scheme}://{parsed.netloc}/api/products/{sku}/availability"
    try:
        resp = await session.get(api_url, impersonate="chrome", timeout=10)
        if resp.status_code != 200:
            return [], None
        data = resp.json()
        sizes = [
            str(v.get("size")).strip()
            for v in (data.get("variation_list") or [])
            if v.get("availability_status") == "IN_STOCK" and v.get("size")
        ]
        sizes = _dedupe_preserve_order(sizes)
        return sizes, len(sizes) > 0
    except Exception as e:
        logger.debug("Adidas size API error for %s: %s", url, e)
        return [], None


def extract_zappos_pdp_sizes(page_html: str, url: str = "") -> tuple[list[str], float | None]:
    """Extract exact in-stock sizes (for matching colorId) and style price from 6pm.com / Zappos.com PDP HTML."""
    if not page_html:
        return [], None
    m = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});?\s*</script>", page_html, re.S)
    if not m:
        return [], None
    try:
        data = json.loads(m.group(1))
    except Exception:
        return [], None

    detail = (data.get("product") or {}).get("detail") or {}
    styles = detail.get("styles") or []
    if not styles:
        return [], None

    color_m = re.search(r"/color/(\d+)", url or "", re.IGNORECASE)
    target_color_id = color_m.group(1) if color_m else None
    chosen = None
    if target_color_id:
        for st in styles:
            if str(st.get("colorId") or "") == target_color_id:
                chosen = st
                break
    if chosen is None:
        chosen = styles[0]

    stocks = chosen.get("stocks") or []
    sizes: list[str] = []
    min_price: float | None = None
    for st_row in stocks:
        try:
            on_hand = int(str(st_row.get("onHand") or "0").strip())
        except ValueError:
            on_hand = 0
        if on_hand <= 0:
            continue
        sz = str(st_row.get("size") or "").strip()
        width = str(st_row.get("width") or "").strip()
        if sz:
            # Keep narrow markers so narrow-only leftovers get rejected; strip standard D/B/M Medium
            if width and re.search(r"\b(?:narrow|aa|2a|2n|wide|2e|4e|ee)\b", width, re.IGNORECASE):
                sizes.append(f"{sz} ({width})")
            else:
                sizes.append(sz)
        p_raw = str(st_row.get("price") or chosen.get("price") or "").replace("$", "").replace(",", "").strip()
        try:
            p_val = float(p_raw)
            if p_val > 0 and (min_price is None or p_val < min_price):
                min_price = p_val
        except ValueError:
            pass

    return _dedupe_preserve_order(sizes), min_price


def extract_generic_sizes(page_html: str) -> list[str]:
    """Extract in-stock sizes from Gap Inc. buybox HTML, JSON-LD hasVariant/offers, or Shopify variants."""
    found: list[str] = []

    # 0. Gap / Gap Factory / Old Navy / Banana Republic / Athleta buybox size labels
    # Out-of-stock sizes keep aria-disabled="false" and instead use fds_selector__label--unavailable
    # on <label> and "Out of Stock" in aria-label on <input id="pdp_buybox_dimension_*">.
    gap_tall_checked = bool(
        re.search(r'<input\b[^>]*id=["\']pdp_variant_TALL["\'][^>]*\bchecked\b', page_html, re.IGNORECASE)
    )
    gap_oos_sizes: set[str] = set()
    for m_inp in re.finditer(
        r'<input\b[^>]*id=["\']pdp_buybox_dimension_([^"\']+)["\'][^>]*>',
        page_html,
        re.IGNORECASE,
    ):
        tag_str = m_inp.group(0)
        sz_key = m_inp.group(1).strip()
        if re.search(r'out of stock|unavailable|sold out|aria-disabled=["\']true["\']|(?<!-)\bdisabled\b', tag_str, re.IGNORECASE):
            gap_oos_sizes.add(sz_key.upper())
    for m_lbl in re.finditer(
        r'<label\b[^>]*for=["\']pdp_buybox_dimension_([^"\']+)["\'][^>]*>',
        page_html,
        re.IGNORECASE,
    ):
        tag_str = m_lbl.group(0)
        sz = m_lbl.group(1).strip()
        if not sz or sz.upper() in gap_oos_sizes:
            continue
        if re.search(r'fds_selector__label--unavailable|aria-disabled=["\']true["\']', tag_str, re.IGNORECASE):
            continue
        found.append(f"{sz} Tall" if (gap_tall_checked and "tall" not in sz.lower()) else sz)
    if found:
        return _dedupe_preserve_order(found)[:30]

    # 1. JSON-LD <script type="application/ld+json">
    for block in re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page_html, re.S | re.I):
        try:
            obj = json.loads(block.strip())
        except Exception:
            continue
        nodes = obj if isinstance(obj, list) else [obj]
        for node in nodes:
            if not isinstance(node, dict):
                continue
            variants = node.get("hasVariant") or node.get("offers") or []
            if isinstance(variants, dict):
                variants = [variants]
            for v in variants:
                if not isinstance(v, dict):
                    continue
                offers = v.get("offers")
                avail = str(v.get("availability") or (offers.get("availability") if isinstance(offers, dict) else "")).lower()
                if "instock" in avail or (avail == "" and v.get("size")):
                    sz = v.get("size")
                    if isinstance(sz, str) and 1 <= len(sz.strip()) <= 20:
                        found.append(sz.strip())

    if found:
        return _dedupe_preserve_order(found)

    # 2. Shopify / common inline JSON variants: {"option1":"L","available":true} or {"size":"M","inStock":true}
    for m in re.finditer(
        r'"(?:size|sizeName|option1)"\s*:\s*"([A-Za-z0-9./+\s-]{1,18})"[^\}]{0,120}"(?:available|inStock|isAvailable)"\s*:\s*true',
        page_html,
        re.IGNORECASE,
    ):
        val = m.group(1).strip()
        if re.match(r"^(?:XXS|XS|S|M|L|XL|XXL|2XL|3XL|4XL|\d{1,2}(?:\.\d)?|US\s*\d{1,2}(?:\.\d)?|EU\s*\d{2}(?:\.\d)?|M\s*\d.*|W\s*\d.*)$", val, re.IGNORECASE):
            found.append(val)

    return _dedupe_preserve_order(found)[:30]


def normalize_size_list(raw) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except Exception:
            pass
        return [s.strip() for s in re.split(r"[,;/]+", raw) if s.strip()]
    return []


def parse_user_sizes_input(text: str) -> list[str]:
    cleaned = text.strip()
    if cleaned in ("-", "нет", "очистить", "clear", "none", "0"):
        return []
    parts = [p.strip() for p in re.split(r"[,;\n]+", cleaned) if p.strip()]
    return _dedupe_preserve_order(parts)[:15]


_TALL_SIZE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^(?:(?:M|MD|MED|MEDIUM)\s*(?:[-/]\s*(?:T|TALL|LONG)|\s+(?:T|TALL|LONG)|T|\(TALL\))|TALL\s*[-/]?\s*(?:M|MD|MED|MEDIUM))$", re.IGNORECASE), "M TALL"),
    (re.compile(r"^(?:(?:L|LG|LRG|LARGE)\s*(?:[-/]\s*(?:T|TALL|LONG)|\s+(?:T|TALL|LONG)|T|\(TALL\))|TALL\s*[-/]?\s*(?:L|LG|LRG|LARGE))$", re.IGNORECASE), "L TALL"),
    (re.compile(r"^(?:(?:XL|X-?LARGE|EXTRA\s*LARGE)\s*(?:[-/]\s*(?:T|TALL|LONG)|\s+(?:T|TALL|LONG)|T|\(TALL\))|TALL\s*[-/]?\s*(?:XL|X-?LARGE|EXTRA\s*LARGE))$", re.IGNORECASE), "XL TALL"),
    (re.compile(r"^(?:(?:2XL|XXL|2X)\s*(?:[-/]\s*(?:T|TALL|LONG)|\s+(?:T|TALL|LONG)|T|\(TALL\))|TALL\s*[-/]?\s*(?:2XL|XXL|2X))$", re.IGNORECASE), "2XL TALL"),
    (re.compile(r"^(?:(?:S|SM|SMALL)\s*(?:[-/]\s*(?:T|TALL|LONG)|\s+(?:T|TALL|LONG)|T|\(TALL\))|TALL\s*[-/]?\s*(?:S|SM|SMALL))$", re.IGNORECASE), "S TALL"),
]


def normalize_tall_size(label: str) -> str | None:
    """Normalize Tall apparel size labels like 'MT', 'M/T', 'M / Tall', 'Tall M', 'Medium Tall', 'M (Tall)' -> 'M TALL'."""
    cleaned = re.sub(r"\s+", " ", (label or "").strip().upper())
    if not cleaned:
        return None
    if re.search(r"\b(?:SEMI|EXTRA|X)[-\s/]*TALL\b", cleaned):
        return None
    for pat, canonical in _TALL_SIZE_PATTERNS:
        if pat.match(cleaned):
            return canonical
    return None


def size_matches_target(available_label: str, target: str) -> bool:
    """Match target like '10', 'M13', 'M 13', 'W 7.5', 'M', 'XL', 'M Tall' against labels like 'M 13 / W 14.5', 'MT', 'Medium Tall', 'L'."""
    avail_norm = re.sub(r"\s+", " ", available_label.strip().upper())
    targ_norm = re.sub(r"\s+", " ", target.strip().upper())
    targ_norm = re.sub(r"^([MW])\s*(\d)", r"\1 \2", targ_norm)
    if not targ_norm:
        return False

    targ_tall = normalize_tall_size(targ_norm)
    avail_tall = normalize_tall_size(avail_norm)
    if targ_tall or avail_tall:
        return bool(targ_tall and avail_tall and targ_tall == avail_tall)

    if avail_norm == targ_norm:
        return True
    segments = [re.sub(r"^([MW])\s*(\d)", r"\1 \2", seg.strip()) for seg in avail_norm.split("/")]
    for seg in segments:
        if seg == targ_norm:
            return True
        if re.search(rf"(?<![A-Z0-9.]){re.escape(targ_norm)}(?![A-Z0-9.])", seg):
            if targ_norm in ("M", "W") and re.search(r"\d", seg):
                continue
            return True
    return False


def match_target_sizes(available_sizes: list[str], target_sizes: list[str]) -> list[str]:
    if not available_sizes or not target_sizes:
        return []
    matched = []
    for avail in available_sizes:
        if any(size_matches_target(avail, t) for t in target_sizes):
            matched.append(avail)
    return _dedupe_preserve_order(matched)


async def fetch_product_data(url: str) -> dict:
    """Fetch price, image, title, brand, stock status, and available sizes for a product URL."""
    price = DEFAULT_PRICE_PLACEHOLDER
    url_lower = url.lower()
    image_url: str | None = None
    if "thenorthface.com" in url_lower:
        image_url = extract_tnf_image(url)
    parsed_title: str | None = None
    parsed_brand: str | None = None
    in_stock: bool = True
    available_sizes: list[str] = []
    page_promo: dict | None = None

    try:
        async with AsyncSession() as s:
            resp = await s.get(url, impersonate="chrome", timeout=15)
            if resp.status_code == 200:
                page_html = resp.text
                og_title = extract_meta_content(page_html, "og:title")
                if og_title:
                    parsed_title = og_title
                else:
                    title_match = re.search(r"<title[^>]*>([^<]+)</title>", page_html, re.IGNORECASE)
                    if title_match:
                        parsed_title = html.unescape(title_match.group(1)).strip()

                page_image = extract_page_image(page_html, url)
                if page_image:
                    image_url = page_image

                page_promo = extract_page_promo(page_html)
                if page_promo:
                    detected_brand = find_matched_brand(parsed_title) or find_matched_brand(url)
                    if detected_brand:
                        register_store_promo(
                            detected_brand,
                            page_promo["code"],
                            pct=page_promo.get("pct"),
                            source="сайт магазина",
                        )

                meta_price = (
                    extract_meta_content(page_html, "product:price:amount")
                    or extract_meta_content(page_html, "og:price:amount")
                )
                price_num = None
                if meta_price and re.match(r"^\d+(?:[.,]\d{1,2})?$", meta_price):
                    price_num = meta_price.replace(",", ".")
                else:
                    price_match = (
                        re.search(r'"price"\s*:\s*"?(\d+(?:\.\d{1,2})?)"?', page_html, re.IGNORECASE)
                        or re.search(r'itemprop=["\']price["\'][^>]+content=["\'](\d+(?:\.\d{1,2})?)["\']', page_html, re.IGNORECASE)
                    )
                    if price_match:
                        price_num = price_match.group(1)

                if price_num:
                    try:
                        if float(price_num) > 0:
                            symbol = detect_currency_symbol(page_html, url)
                            price = f"{symbol}{price_num}"
                    except ValueError:
                        pass

                if "nike.com" in url_lower:
                    nike_sizes, nike_in_stock = await fetch_nike_sizes(page_html, url, s)
                    if nike_in_stock is not None:
                        available_sizes = nike_sizes
                        in_stock = nike_in_stock
                elif "adidas." in url_lower:
                    ad_sizes, ad_in_stock = await fetch_adidas_sizes(url, s)
                    if ad_in_stock is not None:
                        available_sizes = ad_sizes
                        in_stock = ad_in_stock
                    else:
                        in_stock = not is_out_of_stock(page_html)
                        available_sizes = extract_generic_sizes(page_html)
                elif "6pm.com" in url_lower or "zappos.com" in url_lower:
                    zp_sizes, zp_price = extract_zappos_pdp_sizes(page_html, url)
                    if zp_sizes:
                        available_sizes = zp_sizes
                        in_stock = True
                    else:
                        in_stock = not is_out_of_stock(page_html)
                    if zp_price and price == DEFAULT_PRICE_PLACEHOLDER:
                        price = f"${zp_price:.2f}"
                else:
                    in_stock = not is_out_of_stock(page_html)
                    available_sizes = extract_generic_sizes(page_html)
    except Exception as e:
        logger.warning("⚠️ Ошибка curl_cffi для %s: %s", url, e)

    needs_gas_sizes = (not available_sizes) and any(d in url_lower for d in ("levi.com", "calvinklein", "adidas.", "thenorthface.com"))
    if (price == DEFAULT_PRICE_PLACEHOLDER or not image_url or needs_gas_sizes) and GAS_PROXY_URL and http_session:
        try:
            async with http_session.get(
                GAS_PROXY_URL,
                params={"url": url},
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data.get("status") == "success":
                        if price == DEFAULT_PRICE_PLACEHOLDER and data.get("price") and data.get("price") != "NOT_FOUND":
                            price = data.get("price")
                        if not image_url and data.get("image"):
                            image_url = normalize_image_url(data.get("image"), url)
                        if not parsed_title and data.get("title") and "error" not in data.get("title").lower():
                            parsed_title = data.get("title")
                        if not parsed_brand and data.get("brand"):
                            parsed_brand = data.get("brand")
                        if not available_sizes and data.get("sizes"):
                            available_sizes = normalize_size_list(data.get("sizes"))
                            if available_sizes:
                                in_stock = True
                        if "in_stock" in data and isinstance(data["in_stock"], bool):
                            in_stock = data["in_stock"]
                        if not page_promo and data.get("promo") and isinstance(data["promo"], dict) and data["promo"].get("code"):
                            page_promo = data["promo"]
        except Exception as e:
            logger.debug("GAS proxy fallback error for %s: %s", url, e)

    if parsed_title and any(w in parsed_title.lower() for w in ["oops", "error", "access denied", "not found", "forbidden", "just a moment", "attention required"]):
        parsed_title = None
        if not ("levi.com" in url_lower or "thenorthface.com" in url_lower):
            image_url = None

    if "levi.com" in url_lower:
        if image_url and "scene7.com/is/image/" in image_url.lower():
            if http_session:
                if not await _is_valid_scene7_product_image(image_url, http_session):
                    image_url = None
            else:
                async with aiohttp.ClientSession() as _s:
                    if not await _is_valid_scene7_product_image(image_url, _s):
                        image_url = None
        if not image_url:
            sku_m = re.search(r"/p/([A-Za-z0-9]+)", url)
            if sku_m:
                image_url = await resolve_levis_image(sku_m.group(1), url)

    return {
        "price": price,
        "image_url": image_url,
        "title": parsed_title,
        "brand": parsed_brand,
        "in_stock": in_stock,
        "available_sizes": available_sizes,
        "page_promo": page_promo,
    }


async def _download_image_bytes(image_url: str) -> tuple[bytes, str] | None:
    """Download an image with browser-like headers as a fallback when Telegram rejects fetching the URL directly."""
    parsed = urlparse(image_url)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "image/jpeg,image/png,image/webp,image/*;q=0.8",
    }
    if parsed.scheme and parsed.netloc:
        headers["Referer"] = f"{parsed.scheme}://{parsed.netloc}/"

    def _validate(status: int, content_type: str, data: bytes) -> tuple[bytes, str] | None:
        ct = (content_type or "").lower().split(";")[0].strip()
        if status != 200 or not ct.startswith("image/") or "svg" in ct:
            return None
        if not (1024 <= len(data) <= 9_500_000):
            return None
        filename = "deal.png" if "png" in ct else ("deal.webp" if "webp" in ct else "deal.jpg")
        return data, filename

    if http_session:
        try:
            async with http_session.get(
                image_url,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=12),
            ) as resp:
                raw = await resp.read()
                res = _validate(resp.status, resp.headers.get("Content-Type", ""), raw)
                if res:
                    return res
        except Exception as e:
            logger.debug("aiohttp image download failed (%s): %s", image_url, e)

    try:
        async with AsyncSession() as s:
            resp = await s.get(image_url, impersonate="chrome", headers=headers, timeout=12)
            res = _validate(resp.status_code, resp.headers.get("content-type", ""), resp.content)
            if res:
                return res
    except Exception as e:
        logger.debug("curl_cffi image download failed (%s): %s", image_url, e)
    return None


async def send_photo_or_text(
    chat_id: int | str,
    text: str,
    image_url: str | None = None,
    reply_markup: InlineKeyboardMarkup | ReplyKeyboardMarkup | None = None,
    disable_web_page_preview: bool = True,
    disable_notification: bool = False,
) -> bool:
    if image_url:
        caption = text if len(text) <= 1024 else text[:1020] + "..."
        try:
            await bot.send_photo(
                chat_id=chat_id,
                photo=image_url,
                caption=caption,
                reply_markup=reply_markup,
                disable_notification=disable_notification,
            )
            return True
        except Exception as e:
            logger.warning("⚠️ send_photo по URL не сработал (%s): %s", image_url, e)
            downloaded = await _download_image_bytes(image_url)
            if downloaded:
                img_bytes, filename = downloaded
                try:
                    await bot.send_photo(
                        chat_id=chat_id,
                        photo=BufferedInputFile(img_bytes, filename=filename),
                        caption=caption,
                        reply_markup=reply_markup,
                        disable_notification=disable_notification,
                    )
                    return True
                except Exception as e2:
                    logger.warning("⚠️ send_photo байтами не сработал (%s): %s", image_url, e2)

    safe_text = text if len(text) <= 4096 else text[:4092] + "..."
    await bot.send_message(
        chat_id=chat_id,
        text=safe_text,
        reply_markup=reply_markup,
        disable_web_page_preview=disable_web_page_preview,
        disable_notification=disable_notification,
    )
    return True


def get_main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Добавить ссылку"), KeyboardButton(text="📋 Мой список")],
            [KeyboardButton(text="🔄 Проверить всё"), KeyboardButton(text="🔔 Алерты")],
            [KeyboardButton(text="🏷 Бренды"), KeyboardButton(text="🔍 Поиск")],
            [KeyboardButton(text="📏 Tall штаны")],
            [KeyboardButton(text="💱 Курсы валют"), KeyboardButton(text="ℹ️ Помощь")],
        ],
        resize_keyboard=True,
    )


def get_cancel_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True,
    )


def extract_url_from_text(text: str | None) -> str | None:
    if not text:
        return None
    match = re.search(r"https?://[^\s<>\"']+", text.strip())
    return match.group(0).rstrip(".,);") if match else None


def format_sizes_block(avail_sizes: list[str]) -> str:
    if not avail_sizes:
        return ""
    joined = esc(", ".join(avail_sizes))
    if len(avail_sizes) > 5 or len(joined) > 45:
        return f"<blockquote expandable>👟 <b>Все размеры в наличии ({len(avail_sizes)}):</b>\n<code>{joined}</code></blockquote>"
    return f"👟 <b>Все размеры в наличии ({len(avail_sizes)}):</b> <code>{joined}</code>"


def format_tracked_item_card(item: dict, page_promo: dict | None = None) -> str:
    brand = item.get("brand") or "Одежда"
    title = item.get("title") or "Товар"
    last_price = item.get("last_price") or DEFAULT_PRICE_PLACEHOLDER
    min_price = item.get("min_price")
    in_stock = item.get("in_stock", True)
    avail_sizes = normalize_size_list(item.get("available_sizes"))
    target_sizes = normalize_size_list(item.get("target_sizes"))

    lines = [
        f"🏷 <b>Бренд:</b> {esc(brand)}",
        f"📦 <b>Модель:</b> {esc(title)}",
        f"💳 <b>Цена:</b> <code>{esc(format_price_multi(last_price))}</code>",
    ]
    active_promo = get_active_promo_for_item(item, page_promo=page_promo)
    lines.extend(format_promo_lines(last_price, active_promo))

    if min_price and min_price != DEFAULT_PRICE_PLACEHOLDER:
        lines.append(f"📉 <b>Минимум:</b> <code>{esc(min_price)}</code>")

    if in_stock is False:
        lines.append("🔴 <b>Наличие:</b> Нет в наличии (жду ресток)")
    elif avail_sizes:
        matched_targets = match_target_sizes(avail_sizes, target_sizes)
        if matched_targets:
            lines.append(f"⭐ <b>Твои размеры в наличии:</b> <code>{esc(', '.join(matched_targets))}</code>")
        elif target_sizes:
            lines.append(f"🎯 <b>Жду твои размеры:</b> <code>{esc(', '.join(target_sizes))}</code> (пока нет)")
        lines.append(format_sizes_block(avail_sizes))
    elif target_sizes:
        lines.append(f"🎯 <b>Отслеживаю размеры:</b> <code>{esc(', '.join(target_sizes))}</code>")

    return "\n".join(lines)


def build_tracked_item_kb(item: dict) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🛒 Перейти", url=item["url"]),
                InlineKeyboardButton(text="🔄 Проверить", callback_data=f"chk_{item['id']}"),
            ],
            [
                InlineKeyboardButton(text="👟 Размеры", callback_data=f"sz_{item['id']}"),
                InlineKeyboardButton(text="❌ Удалить", callback_data=f"del_{item['id']}"),
            ],
            [
                InlineKeyboardButton(text="🔎 Где дешевле? (другие магазины)", callback_data=f"alt_{item['id']}"),
            ],
        ]
    )


async def add_url_to_tracker(
    message: types.Message,
    user_id: int,
    url: str,
    default_target_sizes: list[str] | None = None,
) -> None:
    try:
        existing = await db_exec(
            lambda: supabase.table("tracked_items")
            .select("id")
            .eq("user_id", user_id)
            .eq("url", url)
            .execute()
        )
        if existing.data:
            await message.answer("ℹ️ Эта ссылка уже есть в твоём списке отслеживания.", reply_markup=get_main_keyboard())
            return
    except Exception as e:
        logger.error("DB duplicate check error: %s", e)

    status_msg = await message.answer("⏳ Сканирую товар (цена, фото, наличие и размеры)...")
    data = await fetch_product_data(url)
    price = data["price"]
    image_url = data["image_url"]
    title = clean_text(data["title"] or extract_title_from_url(url))
    brand = clean_text(data["brand"] or find_matched_brand(title) or find_matched_brand(url) or "Брендовая вещь")
    in_stock = data["in_stock"]
    avail_sizes = data["available_sizes"]
    min_price = price if price != DEFAULT_PRICE_PLACEHOLDER else None
    target_sizes_init = list(default_target_sizes) if default_target_sizes else []

    full_payload = {
        "user_id": user_id,
        "url": url,
        "brand": brand,
        "title": title,
        "last_price": price,
        "min_price": min_price,
        "image_url": image_url,
        "in_stock": in_stock,
        "available_sizes": avail_sizes,
        "target_sizes": target_sizes_init,
    }
    base_payload = {
        "user_id": user_id,
        "url": url,
        "brand": brand,
        "title": title,
        "last_price": price,
        "image_url": image_url,
    }

    try:
        try:
            res = await db_exec(lambda: supabase.table("tracked_items").insert(full_payload).execute())
        except Exception:
            res = await db_exec(lambda: supabase.table("tracked_items").insert(base_payload).execute())
        if not res.data:
            await message.answer("⚠️ Ошибка сохранения в базу.", reply_markup=get_main_keyboard())
            return
        saved_item = res.data[0]
        saved_item.setdefault("min_price", min_price)
        saved_item.setdefault("in_stock", in_stock)
        saved_item.setdefault("available_sizes", avail_sizes)
        saved_item.setdefault("target_sizes", target_sizes_init)
        invalidate_tracked_items_cache()
    except Exception as e:
        logger.error("DB insert error: %s", e)
        await message.answer("⚠️ Ошибка БД при сохранении.", reply_markup=get_main_keyboard())
        return

    try:
        await status_msg.delete()
    except Exception:
        pass

    caption = "✅ <b>Сохранено!</b>\n\n" + format_tracked_item_card(saved_item, page_promo=data.get("page_promo"))
    await send_photo_or_text(message.chat.id, caption, image_url=image_url, reply_markup=build_tracked_item_kb(saved_item))
    await message.answer(
        "Товар добавлен! Я буду отслеживать эту ссылку <b>и автоматически искать эту модель дешевле в других магазинах США</b>.\n"
        "Нажми <b>🔎 Где дешевле?</b> под карточкой, чтобы пробить цены прямо сейчас, или <b>👟 Размеры</b> — чтобы задать свои размеры 👇",
        reply_markup=get_main_keyboard(),
    )


@dp.callback_query(F.data == "tall_track")
async def cb_tall_track(callback: types.CallbackQuery):
    url = None
    markup = callback.message.reply_markup if callback.message else None
    if markup and markup.inline_keyboard:
        for row in markup.inline_keyboard:
            for btn in row:
                if btn.url and btn.url.startswith("http"):
                    url = btn.url
                    break
            if url:
                break
    if not url:
        await callback.answer("❌ Не удалось найти ссылку товара.", show_alert=True)
        return
    await callback.answer("⏳ Добавляю в список с размерами M Tall, L Tall...")
    await add_url_to_tracker(
        callback.message,
        callback.from_user.id,
        url,
        default_target_sizes=TALL_TARGET_SIZES,
    )


@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    args = (message.text or "").split(maxsplit=1)
    if len(args) == 2 and args[1].startswith("track_"):
        deal_row_id = args[1].split("_", 1)[1].strip()
        try:
            res = await db_exec(lambda: supabase.table("posted_deals").select("*").eq("id", deal_row_id).limit(1).execute())
            if res.data and res.data[0].get("url"):
                await add_url_to_tracker(message, message.from_user.id, res.data[0]["url"])
                return
        except Exception as e:
            logger.warning("Deep-link track error: %s", e)
        await message.answer("⚠️ Не удалось найти ссылку для этого дропа.", reply_markup=get_main_keyboard())
        return

    if len(args) == 2 and args[1].startswith("brand_"):
        slug = args[1].split("_", 1)[1].strip().lower()
        brand_name = resolve_brand_slug(slug)
        if brand_name:
            deals = await fetch_brand_deals(brand_name)
            text, kb = format_brand_deals_page(brand_name, deals, page=0)
            await message.answer(text, disable_web_page_preview=True, reply_markup=kb)
            return
        brand_counts = await fetch_recent_brand_counts()
        if brand_counts:
            await message.answer(
                "🏷 <b>Выбери бренд</b> — покажу последние US-скидки:",
                reply_markup=build_brands_grid_kb(brand_counts),
            )
            return

    await message.answer(
        "👋 <b>Привет! Я USA Drop Radar.</b>\n\n"
        "• Автоматически мониторю скидки и промокоды на брендовую одежду и обувь.\n"
        "• Отслеживаю <b>цены, минимум цены, наличие и размеры</b> по твоим ссылкам.\n"
        "• Умею присылать личные алерты по ключевым словам.\n\n"
        "Выбери действие в меню ниже 👇",
        reply_markup=get_main_keyboard(),
    )


@dp.message(Command("help"))
@dp.message(F.text == "ℹ️ Помощь")
async def cmd_help(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "📖 <b>Команды бота:</b>\n\n"
        "• /brands или <b>🏷 Бренды</b> — разбивка последних скидок по маркам (можно сразу: <code>/brands levis</code>)\n"
        "• /brandmenu — предпросмотр навигатора по брендам для канала (или <code>/brandmenu post</code> чтобы запостить и закрепить)\n"
        "• /track или <b>➕ Добавить ссылку</b> — добавить товар для отслеживания (+ авто-поиск этой модели в других магазинах США)\n"
        "• /list или <b>📋 Мой список</b> — твои товары (цена, промокод, минимум, размеры, кнопка <b>🔎 Где дешевле?</b>)\n"
        "• /checkall или <b>🔄 Проверить всё</b> — проверить все товары сразу\n"
        "• /promo — сегодняшние промокоды (можно задать вручную: <code>/promo nike BFRIDAY 25</code>)\n"
        "• /checkmail — проверить новые письма с промокодами на почте\n"
        "• /stats — статистика канала, источников и бота\n"
        "• /resale — настройки снайпера перепродажи UA (или <code>/resale scan</code> для мгновенного скана)\n"
        "• /digest — предпросмотр дайджеста «Топ-5 дропов дня» (или <code>/digest post</code> в канал)\n"
        "• /alert <code>слово</code> или <b>🔔 Алерты</b> — личные уведомления по ключевым словам\n"
        "• /search <code>nike</code> или <b>🔍 Поиск</b> — поиск по последним найденным дропам\n"
        "• /rates или <b>💱 Курсы валют</b> — актуальные курсы валют\n"
        "• /cancel — отменить текущее действие",
        reply_markup=get_main_keyboard(),
    )


@dp.message(Command("resale"))
async def cmd_resale(message: types.Message, state: FSMContext):
    await state.clear()
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) == 2 and parts[1].strip().lower() in ("scan", "run", "now", "скан"):
        status_msg = await message.answer("🎯 Запускаю внеплановый скан Resale Sniper (Nike, Levi's, ShopSimon, Shoebacca, 6pm, Zappos, eBay Official)...")
        try:
            nike_d, levis_d, shop_d, sixpm_d, zappos_d, ebay_d = await asyncio.gather(
                scan_nike_sale(),
                scan_levis_sale(),
                scan_shopify_stores_sale(),
                scan_zappos_family_sale("www.6pm.com", "6pm.com", "6pm"),
                scan_zappos_family_sale("www.zappos.com", "Zappos.com", "zappos"),
                scan_ebay_browse_api(),
            )
            all_d = nike_d + levis_d + shop_d + sixpm_d + zappos_d + ebay_d
            q_cnt, posted = await _publish_ranked_direct_batch(
                all_d,
                max_total=MAX_DIRECT_PER_CYCLE,
                max_per_store=MAX_DIRECT_PER_STORE,
                max_per_brand=MAX_DIRECT_PER_BRAND,
            )
            await status_msg.edit_text(
                f"✅ <b>Resale-скан завершён!</b>\n\n"
                f"• Собрано кандидатов: <b>{len(all_d)}</b>\n"
                f"  (Nike: {len(nike_d)}, Levi's: {len(levis_d)}, ShopSimon/Shoebacca: {len(shop_d)}, 6pm: {len(sixpm_d)}, Zappos: {len(zappos_d)}, eBay: {len(ebay_d)})\n"
                f"• Прошли Resale-скор ≥ {RESALE_MIN_SCORE}: <b>{q_cnt}</b>\n"
                f"• Опубликовано новых в канал: <b>{posted}</b>"
            )
        except Exception as e:
            await status_msg.edit_text(f"⚠️ Ошибка Resale-скана: <code>{esc(str(e)[:200])}</code>")
        return

    today_str = datetime.now(KYIV_TZ).strftime("%Y-%m-%d")
    used_today = int(_UA_PRICE_DAILY_COUNTER["count"]) if _UA_PRICE_DAILY_COUNTER.get("date") == today_str else 0
    await message.answer(
        "💎 <b>UA Resale Sniper — активный режим</b>\n\n"
        f"• Строгий личный фильтр: <b>{'ВКЛ' if RESALE_STRICT_MODE else 'ВЫКЛ'}</b> (порог скора ≥ <b>{RESALE_MIN_SCORE}/100</b>, крайний случай ≥ <b>{RESALE_LAST_RESORT_MIN_SCORE}/100</b>)\n"
        f"• Супер-приоритет UA (#1): <code>{esc(', '.join(sorted(SUPER_CORE_UA_BRANDS)))}</code>\n"
        f"• Доставка в UA (авиа): <b>${UA_AIR_RATE_PER_KG:.2f}/кг</b> по точному весу без минимального порога (кроссовки = 1.0 кг)\n"
        "• Только взрослое (М/Ж, 0% детского/подросткового) • Только Lifestyle и трейл на Gore-Tex/Cordura (чисто беговые исключены)\n"
        f"• Быстрый Fast-Lane радар: каждые <b>{FAST_FLASH_INTERVAL // 60} мин</b> (eBay Official, ShopSimon, Shoebacca + Nike/6pm/Levi's каждые 6 мин — $0 шип по США)\n"
        f"• Slickdeals newest & глюки цен: каждые <b>{FAST_RSS_INTERVAL // 60} мин</b> (price mistakes / stackable promo)\n"
        f"• Почта (Early Access промо): каждые <b>{EMAIL_CHECK_INTERVAL // 60} мин</b> + мгновенный авто-рескан бренда\n"
        f"• Лимит закупки (без пошлины €150): <b>до ${RESALE_CUSTOMS_MAX_USD:.0f}</b>\n"
        f"• Порог «супер-акций» (&gt;${RESALE_EXPENSIVE_GATE_USD:.0f}): обувь ≥45% (хиты/GTX) / ≥50% (топ-бренды), одежда ≥55%\n"
        f"• Приоритет размеров обуви: <b>US 8–15</b> (подсветка <b>🎯 US {esc(USER_SHOE_SIZE_US)}</b> и <b>👟 Big Size 13–15</b>)\n"
        f"• Сумки/рюкзаки до <b>$85</b> + брендовые кепки/шапки (Boss/Lacoste/Armani/CK/Nike/Puma) до <b>$22</b>\n"
        f"• Прокси (5 ГБ): <b>умный Camoufox-режим (лимит 15 МБ)</b> — только для приоритетных Levi's / Calvin Klein / Joe's New Balance / Puma / Tommy Hilfiger (без MK / Coach / Hugo Boss, Rakuten выкл)\n"
        f"• Авто-проверка цен в UA (Serper): <b>{used_today}/{UA_PRICE_CHECK_DAILY_LIMIT}</b> сегодня\n"
        f"• Прямые источники: <b>{len(SHOPIFY_SALE_STORES)}</b> ShopSimon/Shoebacca/Evo-коллекций, <b>{len(EBAY_OFFICIAL_SELLERS)}</b> eBay-аутлетов, Nike, Levi's, 6pm, Zappos, Nordstrom Rack, Crocs, Mizuno, Serper, Slickdeals/Reddit\n\n"
        "Запустить полный скан прямо сейчас: <code>/resale scan</code>",
        reply_markup=get_main_keyboard(),
    )


@dp.message(Command("promo"))
async def cmd_promo(message: types.Message, state: FSMContext):
    await state.clear()
    parts = (message.text or "").split()
    if len(parts) == 1:
        now = time.time()
        active = [(b, p) for b, p in ACTIVE_STORE_PROMOS.items() if (now - p["ts"]) < PROMO_TTL_SECONDS]
        if not active:
            await message.answer(
                "🎟 <b>Активных промокодов пока нет.</b>\n"
                "Можешь добавить вручную: <code>/promo nike BFRIDAY 25</code>",
                reply_markup=get_main_keyboard(),
            )
            return
        lines = ["🎟 <b>Активные промокоды на сегодня:</b>\n"]
        for brand_key, p in sorted(active):
            brand_label = "Levi's" if brand_key.lower() == "levi's" else brand_key.title()
            disc = f" (-{p['pct']}%)" if p.get("pct") else ""
            if (p.get("code") or "").upper() == "AUTO_CART":
                lines.append(f"• <b>{esc(brand_label)}</b>: 🛒 Авто-скидка в корзине{disc}")
            else:
                lines.append(f"• <b>{esc(brand_label)}</b>: <code>{esc(p['code'])}</code>{disc}")
        lines.append("\n<i>Добавить/обновить:</i> <code>/promo nike BFRIDAY 25</code>\n<i>Удалить:</i> <code>/promo del nike</code>")
        await message.answer("\n".join(lines), reply_markup=get_main_keyboard())
        return

    if parts[1].lower() == "del" and len(parts) >= 3:
        brand_name = " ".join(parts[2:]).strip().lower()
        canonical = (find_matched_brand(brand_name) or brand_name).lower()
        removed = ACTIVE_STORE_PROMOS.pop(canonical, None) or ACTIVE_STORE_PROMOS.pop(brand_name, None)
        await delete_promo_from_db(canonical)
        if removed:
            await message.answer(f"🗑 Промокод для <b>{esc(brand_name.title())}</b> удалён.", reply_markup=get_main_keyboard())
        else:
            await message.answer("⚠️ Для этого бренда нет активного промокода.", reply_markup=get_main_keyboard())
        return

    if len(parts) >= 3:
        # Support multi-word brand like: /promo calvin klein SAVE20 20
        pct = None
        if parts[-1].rstrip("%").isdigit():
            pct = int(parts[-1].rstrip("%"))
            code = parts[-2].upper()
            brand_raw = " ".join(parts[1:-2]).strip()
        else:
            code = parts[-1].upper()
            brand_raw = " ".join(parts[1:-1]).strip()
        if not brand_raw or not code:
            await message.answer("⚠️ Формат: <code>/promo nike BFRIDAY 25</code>", reply_markup=get_main_keyboard())
            return
        canonical = find_matched_brand(brand_raw) or brand_raw.title()
        promo_obj = {
            "code": code,
            "pct": pct,
            "fixed": None,
            "fixed_cur": None,
            "source": "вручную",
            "ts": time.time(),
        }
        ACTIVE_STORE_PROMOS[canonical.lower()] = promo_obj
        _schedule_promo_persist(canonical.lower(), promo_obj)
        disc = f" (-{pct}%)" if pct else ""
        await message.answer(
            f"✅ Промокод сохранён: <b>{esc(canonical)}</b> → <code>{esc(code)}</code>{disc}\n"
            "Теперь он будет автоматически подставляться в <b>📋 Мой список</b>!",
            reply_markup=get_main_keyboard(),
        )
        return

    await message.answer("⚠️ Формат: <code>/promo nike BFRIDAY 25</code> или <code>/promo del nike</code>", reply_markup=get_main_keyboard())


@dp.message(Command("rates"))
@dp.message(F.text == "💱 Курсы валют")
async def cmd_rates(message: types.Message):
    if not EXCHANGE_RATES:
        await load_exchange_rates()
    if not EXCHANGE_RATES:
        await message.answer("⚠️ Курсы валют сейчас недоступны, попробуй позже.")
        return
    uah_usd = EXCHANGE_RATES["UAH"]
    uah_eur = EXCHANGE_RATES["UAH"] / EXCHANGE_RATES["EUR"]
    uah_gbp = EXCHANGE_RATES["UAH"] / EXCHANGE_RATES["GBP"]
    await message.answer(
        "💱 <b>Актуальные курсы валют:</b>\n\n"
        f"🇺🇸 1 USD ≈ <b>{uah_usd:.2f} грн</b>\n"
        f"🇪🇺 1 EUR ≈ <b>{uah_eur:.2f} грн</b>\n"
        f"🇬🇧 1 GBP ≈ <b>{uah_gbp:.2f} грн</b>",
        reply_markup=get_main_keyboard(),
    )


@dp.message(Command("cancel"))
@dp.message(F.text == "❌ Отмена")
async def cmd_cancel(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("👌 Действие отменено.", reply_markup=get_main_keyboard())


@dp.message(F.text == "➕ Добавить ссылку")
@dp.message(Command("track"))
async def start_tracking_flow(message: types.Message, state: FSMContext):
    await state.set_state(BotState.waiting_for_url)
    await message.answer(
        "🔗 <b>Отправь мне ссылку на вещь</b> (можно просто вставить сообщение со ссылкой):",
        reply_markup=get_cancel_keyboard(),
    )


@dp.message(BotState.waiting_for_url, ~F.text.startswith("/"), ~F.text.in_(MENU_BUTTONS))
async def process_track_url(message: types.Message, state: FSMContext):
    url = extract_url_from_text(message.text)
    if not url:
        await message.answer("⚠️ Не нашёл ссылку в сообщении. Отправь URL вида <code>https://...</code> или нажми <b>❌ Отмена</b>.")
        return
    await state.clear()
    await add_url_to_tracker(message, message.from_user.id, url)


@dp.message(F.text == "📋 Мой список")
@dp.message(Command("list"))
async def show_tracked_list(message: types.Message, state: FSMContext):
    await state.clear()
    try:
        res = await db_exec(
            lambda: supabase.table("tracked_items")
            .select("*")
            .eq("user_id", message.from_user.id)
            .execute()
        )
    except Exception as e:
        logger.error("DB list error: %s", e)
        await message.answer("⚠️ Ошибка загрузки списка.", reply_markup=get_main_keyboard())
        return

    if not res.data:
        await message.answer("📭 Список пуст. Нажми <b>➕ Добавить ссылку</b>, чтобы начать отслеживание.", reply_markup=get_main_keyboard())
        return

    await message.answer(f"📋 <b>Твои товары ({len(res.data)}):</b>", reply_markup=get_main_keyboard())
    for item in res.data:
        caption = format_tracked_item_card(item)
        await send_photo_or_text(
            message.chat.id,
            caption,
            image_url=item.get("image_url"),
            reply_markup=build_tracked_item_kb(item),
        )


@dp.callback_query(F.data.startswith("sz_"))
async def start_set_sizes(callback: types.CallbackQuery, state: FSMContext):
    item_id = callback.data.split("_", 1)[1]
    await state.set_state(BotState.waiting_for_sizes)
    await state.update_data(size_item_id=item_id)
    await callback.answer()
    await callback.message.answer(
        "👟 <b>Введи свои приоритетные размеры через запятую</b>\n"
        "Примеры:\n"
        "• Обувь: <code>10, 7.5</code> или <code>M 10, W 7.5</code>\n"
        "• Одежда: <code>M, L</code>\n"
        "• Чтобы очистить приоритетные размеры, отправь <code>-</code>\n\n"
        "<i>Все остальные размеры и изменения цены всё равно будут отслеживаться и показываться!</i>",
        reply_markup=get_cancel_keyboard(),
    )


@dp.message(BotState.waiting_for_sizes, ~F.text.startswith("/"), ~F.text.in_(MENU_BUTTONS))
async def save_target_sizes(message: types.Message, state: FSMContext):
    state_data = await state.get_data()
    item_id = state_data.get("size_item_id")
    await state.clear()
    if not item_id:
        await message.answer("⚠️ Товар не выбран.", reply_markup=get_main_keyboard())
        return

    target_sizes = parse_user_sizes_input(message.text or "")
    try:
        res = await db_exec(
            lambda: supabase.table("tracked_items")
            .update({"target_sizes": target_sizes})
            .eq("id", item_id)
            .eq("user_id", message.from_user.id)
            .execute()
        )
        if not res.data:
            await message.answer("❌ Не удалось обновить размеры (проверь, выполнен ли SQL в Supabase).", reply_markup=get_main_keyboard())
            return
    except Exception as e:
        logger.error("Save target_sizes error: %s", e)
        await message.answer(
            "⚠️ Колонка <code>target_sizes</code> ещё не добавлена в Supabase. Выполни SQL-миграцию и попробуй снова.",
            reply_markup=get_main_keyboard(),
        )
        return

    if target_sizes:
        await message.answer(
            f"✅ Приоритетные размеры сохранены: <code>{esc(', '.join(target_sizes))}</code>\n"
            "Как только они появятся в наличии — пришлю приоритетный алерт 🎯",
            reply_markup=get_main_keyboard(),
        )
    else:
        await message.answer("✅ Приоритетные размеры очищены (буду показывать все размеры).", reply_markup=get_main_keyboard())


@dp.callback_query(F.data.startswith("del_"))
async def delete_tracked_item(callback: types.CallbackQuery):
    item_id = callback.data.split("_", 1)[1]
    try:
        res = await db_exec(
            lambda: supabase.table("tracked_items")
            .delete()
            .eq("id", item_id)
            .eq("user_id", callback.from_user.id)
            .execute()
        )
    except Exception as e:
        logger.error("DB delete error: %s", e)
        await callback.answer("⚠️ Ошибка удаления.", show_alert=True)
        return

    if not res.data:
        await callback.answer("❌ Товар не найден или нет прав.", show_alert=True)
        return
    invalidate_tracked_items_cache()
    await callback.answer("Удалено!")
    try:
        await callback.message.delete()
    except Exception:
        pass


def build_price_change_message(item: dict, new_price: str, min_price: str | None = None, avail_sizes: list[str] | None = None) -> str:
    old_price = item.get("last_price") or DEFAULT_PRICE_PLACEHOLDER
    old_amount, old_cur = parse_price_amount(old_price)
    new_amount, new_cur = parse_price_amount(new_price)

    header = "🔔 <b>ЦЕНА ИЗМЕНИЛАСЬ!</b>"
    if old_amount and new_amount and old_cur == new_cur:
        pct = ((new_amount - old_amount) / old_amount) * 100
        if new_amount < old_amount:
            header = f"📉 <b>ЦЕНА СНИЗИЛАСЬ ({pct:.0f}%)!</b>"
        elif new_amount > old_amount:
            header = f"📈 <b>ЦЕНА ВЫРОСЛА (+{pct:.0f}%)</b>"

    lines = [
        header,
        "",
        f"🏷 <b>{esc(item.get('brand') or 'Бренд')}</b>",
        f"📦 {esc(item.get('title') or 'Товар')}",
        f"💳 <b>Было:</b> <code>{esc(old_price)}</code>",
        f"💸 <b>Стало:</b> <code>{esc(format_price_multi(new_price))}</code>",
    ]
    if min_price and min_price != DEFAULT_PRICE_PLACEHOLDER:
        lines.append(f"📉 <b>Минимум:</b> <code>{esc(min_price)}</code>")

    target_sizes = normalize_size_list(item.get("target_sizes"))
    if avail_sizes:
        matched = match_target_sizes(avail_sizes, target_sizes)
        if matched:
            lines.append(f"⭐ <b>Твои размеры в наличии:</b> <code>{esc(', '.join(matched))}</code>")
        lines.append(format_sizes_block(avail_sizes))
    return "\n".join(lines)


async def evaluate_and_notify_item(item: dict, notify_if_unchanged: bool = False, chat_id: int | None = None) -> dict:
    """Check one tracked item for price, stock, and size updates, persist to DB, and notify user."""
    target_chat = chat_id or item["user_id"]
    data = await fetch_product_data(item["url"])
    new_price = data["price"]
    new_image = data["image_url"]
    new_in_stock = data["in_stock"]
    new_sizes = data["available_sizes"]

    old_price = item.get("last_price") or DEFAULT_PRICE_PLACEHOLDER
    old_min = item.get("min_price")
    old_in_stock = item.get("in_stock", True)
    old_sizes = normalize_size_list(item.get("available_sizes"))
    target_sizes = normalize_size_list(item.get("target_sizes"))

    image_to_use = item.get("image_url") or new_image
    updated_min = compute_min_price(old_min or old_price, new_price)

    update_fields: dict = {}
    if not item.get("image_url") and new_image:
        update_fields["image_url"] = new_image
    if updated_min and updated_min != old_min:
        update_fields["min_price"] = updated_min
    if new_in_stock != old_in_stock:
        update_fields["in_stock"] = new_in_stock
    if new_sizes != old_sizes and (new_sizes or old_sizes):
        update_fields["available_sizes"] = new_sizes

    # 1. Price change check (ALWAYS checked regardless of sizes)
    price_changed = False
    if new_price != DEFAULT_PRICE_PLACEHOLDER:
        old_amt, old_cur = parse_price_amount(old_price)
        new_amt, new_cur = parse_price_amount(new_price)
        is_same = (
            old_amt is not None
            and new_amt is not None
            and old_cur == new_cur
            and abs(old_amt - new_amt) < 0.01
        ) or new_price == old_price
        if not is_same:
            price_changed = True
            update_fields["last_price"] = new_price

    # 2. Size & stock restock check
    old_sizes_lower = {s.lower() for s in old_sizes}
    newly_added_sizes = [s for s in new_sizes if s.lower() not in old_sizes_lower]
    newly_added_targets = match_target_sizes(newly_added_sizes, target_sizes)
    back_in_stock = (old_in_stock is False) and (new_in_stock is True)

    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🛒 КУПИТЬ", url=item["url"])]])
    notified = False

    if price_changed:
        msg = build_price_change_message(item, new_price, min_price=updated_min, avail_sizes=new_sizes)
        await send_photo_or_text(target_chat, msg, image_url=image_to_use, reply_markup=kb)
        notified = True

    if newly_added_targets:
        msg = (
            f"🎯 <b>ПОЯВИЛСЯ ТВОЙ РАЗМЕР!</b>\n\n"
            f"🏷 <b>{esc(item.get('brand') or 'Бренд')}</b>\n"
            f"📦 {esc(item.get('title') or 'Товар')}\n"
            f"⭐ <b>Появились твои размеры:</b> <code>{esc(', '.join(newly_added_targets))}</code>\n"
            f"💳 <b>Цена:</b> <code>{esc(format_price_multi(new_price if new_price != DEFAULT_PRICE_PLACEHOLDER else old_price))}</code>\n"
            f"{format_sizes_block(new_sizes)}"
        )
        await send_photo_or_text(target_chat, msg, image_url=image_to_use, reply_markup=kb)
        notified = True
    elif newly_added_sizes and (old_sizes or back_in_stock):
        added_preview = ", ".join(newly_added_sizes[:12]) + (" ..." if len(newly_added_sizes) > 12 else "")
        msg = (
            f"🟢 <b>ПОПОЛНЕНИЕ РАЗМЕРОВ!</b>\n\n"
            f"🏷 <b>{esc(item.get('brand') or 'Бренд')}</b>\n"
            f"📦 {esc(item.get('title') or 'Товар')}\n"
            f"➕ <b>Новые размеры:</b> <code>{esc(added_preview)}</code>\n"
            f"💳 <b>Цена:</b> <code>{esc(format_price_multi(new_price if new_price != DEFAULT_PRICE_PLACEHOLDER else old_price))}</code>\n"
            f"{format_sizes_block(new_sizes)}"
        )
        await send_photo_or_text(target_chat, msg, image_url=image_to_use, reply_markup=kb)
        notified = True
    elif back_in_stock:
        msg = (
            f"🟢 <b>СНОВА В НАЛИЧИИ!</b>\n\n"
            f"🏷 <b>{esc(item.get('brand') or 'Бренд')}</b>\n"
            f"📦 {esc(item.get('title') or 'Товар')}\n"
            f"💳 <b>Цена:</b> <code>{esc(format_price_multi(new_price if new_price != DEFAULT_PRICE_PLACEHOLDER else old_price))}</code>"
        )
        await send_photo_or_text(target_chat, msg, image_url=image_to_use, reply_markup=kb)
        notified = True

    if update_fields:
        await safe_update_tracked_item(item["id"], update_fields)
        if "last_price" in update_fields:
            invalidate_tracked_items_cache()

    if notify_if_unchanged and not notified:
        if new_price == DEFAULT_PRICE_PLACEHOLDER and not new_sizes:
            await bot.send_message(
                target_chat,
                f"⚠️ Не удалось получить актуальные данные для <b>{esc(item.get('title'))}</b>.",
            )
        else:
            effective_price = new_price if new_price != DEFAULT_PRICE_PLACEHOLDER else old_price
            lines = [
                f"✅ <b>{esc(item.get('title'))}</b> — цена без изменений: <code>{esc(format_price_multi(effective_price))}</code>"
            ]
            active_promo = get_active_promo_for_item(item, page_promo=data.get("page_promo"))
            lines.extend(format_promo_lines(effective_price, active_promo))
            if new_in_stock is False:
                lines.append("🔴 Сейчас нет в наличии.")
            elif new_sizes:
                matched = match_target_sizes(new_sizes, target_sizes)
                if matched:
                    lines.append(f"⭐ Твои размеры в наличии: <code>{esc(', '.join(matched))}</code>")
                elif target_sizes:
                    lines.append(f"🎯 Твои размеры (<code>{esc(', '.join(target_sizes))}</code>) пока отсутствуют.")
                lines.append(format_sizes_block(new_sizes))
            await bot.send_message(target_chat, "\n".join(lines))

    return {
        "price_changed": price_changed,
        "restocked": bool(newly_added_targets or newly_added_sizes or back_in_stock),
        "target_hit": bool(newly_added_targets),
    }


@dp.callback_query(F.data.startswith("chk_"))
async def manual_check_item(callback: types.CallbackQuery):
    item_id = callback.data.split("_", 1)[1]
    await callback.answer("⏳ Проверяю цену и размеры...")
    try:
        res = await db_exec(
            lambda: supabase.table("tracked_items")
            .select("*")
            .eq("id", item_id)
            .eq("user_id", callback.from_user.id)
            .execute()
        )
    except Exception as e:
        logger.error("DB manual check error: %s", e)
        return

    if not res.data:
        await callback.message.answer("❌ Товар не найден.")
        return

    await evaluate_and_notify_item(res.data[0], notify_if_unchanged=True, chat_id=callback.from_user.id)


@dp.callback_query(F.data.startswith("alt_"))
async def search_cheaper_alternatives_cb(callback: types.CallbackQuery):
    item_id = callback.data.split("_", 1)[1]
    await callback.answer("🔎 Ищу в других магазинах США...")
    try:
        res = await db_exec(
            lambda: supabase.table("tracked_items")
            .select("*")
            .eq("id", item_id)
            .eq("user_id", callback.from_user.id)
            .execute()
        )
    except Exception as e:
        logger.error("DB alt search error: %s", e)
        return

    if not res.data:
        await callback.message.answer("❌ Товар не найден.")
        return

    item = res.data[0]
    info = extract_tracked_model_info(item)
    query_label = info["search_query"] or clean_text(item.get("title") or "товар")
    status_msg = await callback.message.answer(
        f"⏳ Ищу <b>{esc(query_label)}</b> в других магазинах США "
        "(Google Shopping, eBay US, 6pm, Zappos, Rakuten, база скидок)..."
    )

    try:
        alts = await search_tracked_item_alternatives(item, use_serper=True)
    except Exception as e:
        logger.warning("Cross-store manual search error: %s", e)
        alts = []

    try:
        await status_msg.delete()
    except Exception:
        pass

    text, kb = format_cross_store_results(item, info, alts)
    await callback.message.answer(text, disable_web_page_preview=True, reply_markup=kb)


@dp.message(F.text == "🔄 Проверить всё")
@dp.message(Command("checkall"))
async def check_all_user_items(message: types.Message, state: FSMContext):
    await state.clear()
    try:
        res = await db_exec(
            lambda: supabase.table("tracked_items")
            .select("*")
            .eq("user_id", message.from_user.id)
            .execute()
        )
    except Exception as e:
        logger.error("DB checkall error: %s", e)
        await message.answer("⚠️ Ошибка загрузки списка.", reply_markup=get_main_keyboard())
        return

    if not res.data:
        await message.answer("📭 Список пуст.", reply_markup=get_main_keyboard())
        return

    status_msg = await message.answer(f"⏳ Проверяю все твои товары ({len(res.data)} шт.)...")
    changed_prices = 0
    restocks = 0
    for item in res.data:
        try:
            outcome = await evaluate_and_notify_item(item, notify_if_unchanged=False, chat_id=message.from_user.id)
            if outcome["price_changed"]:
                changed_prices += 1
            if outcome["restocked"]:
                restocks += 1
        except Exception as e:
            logger.warning("checkall item %s error: %s", item.get("id"), e)
        await asyncio.sleep(0.5)

    try:
        await status_msg.delete()
    except Exception:
        pass

    await message.answer(
        f"✅ <b>Проверка завершена!</b>\n\n"
        f"• Проверено товаров: <b>{len(res.data)}</b>\n"
        f"• Изменений цены: <b>{changed_prices}</b>\n"
        f"• Пополнений / рестоков: <b>{restocks}</b>",
        reply_markup=get_main_keyboard(),
    )


# --- Personal Keyword Alerts (/alert) ---

@dp.message(F.text == "🔔 Алерты")
@dp.message(Command("alert"))
async def cmd_alerts(message: types.Message, state: FSMContext):
    await state.clear()
    parts = (message.text or "").split(maxsplit=1)
    if (message.text or "").startswith("/alert") and len(parts) == 2 and parts[1].strip():
        await add_user_alert(message, parts[1].strip())
        return

    try:
        res = await db_exec(
            lambda: supabase.table("user_alerts")
            .select("*")
            .eq("user_id", message.from_user.id)
            .execute()
        )
    except Exception as e:
        logger.error("DB user_alerts error: %s", e)
        await message.answer(
            "⚠️ Таблица <code>user_alerts</code> ещё не создана в Supabase. Выполни SQL-миграцию из <code>supabase_migration.sql</code>.",
            reply_markup=get_main_keyboard(),
        )
        return

    rows = res.data or []
    buttons = [[InlineKeyboardButton(text="➕ Добавить слово", callback_data="add_alert")]]
    for row in rows:
        buttons.append([InlineKeyboardButton(text=f"❌ {row['keyword']}", callback_data=f"delalert_{row['id']}")])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    if rows:
        kw_list = ", ".join(f"<code>{esc(r['keyword'])}</code>" for r in rows)
        text = f"🔔 <b>Твои личные алерты ({len(rows)}):</b>\n{kw_list}\n\nКак только в RSS появится дроп с этим словом — сразу пришлю в ЛС."
    else:
        text = "🔔 <b>У тебя пока нет личных алертов.</b>\nНажми <b>➕ Добавить слово</b> или напиши <code>/alert salomon</code>."
    await message.answer(text, reply_markup=kb)


@dp.callback_query(F.data == "add_alert")
async def start_add_alert(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(BotState.waiting_for_alert_keyword)
    await callback.answer()
    await callback.message.answer(
        "🔔 <b>Введи ключевое слово или модель</b> (например: <code>p-6000</code>, <code>salomon</code>, <code>puffer</code>):",
        reply_markup=get_cancel_keyboard(),
    )


@dp.message(BotState.waiting_for_alert_keyword, ~F.text.startswith("/"), ~F.text.in_(MENU_BUTTONS))
async def process_add_alert(message: types.Message, state: FSMContext):
    await state.clear()
    await add_user_alert(message, (message.text or "").strip())


async def add_user_alert(message: types.Message, keyword: str) -> None:
    kw = clean_text(keyword).lower()
    if len(kw) < 2:
        await message.answer("⚠️ Слово слишком короткое.", reply_markup=get_main_keyboard())
        return
    try:
        await db_exec(
            lambda: supabase.table("user_alerts")
            .upsert({"user_id": message.from_user.id, "keyword": kw}, on_conflict="user_id,keyword")
            .execute()
        )
        await message.answer(
            f"✅ Алерт <code>{esc(kw)}</code> добавлен! Как только появится дроп с этим словом — пришлю сюда.",
            reply_markup=get_main_keyboard(),
        )
    except Exception as e:
        logger.error("DB insert alert error: %s", e)
        await message.answer(
            "⚠️ Не удалось сохранить алерт (убедись, что таблица <code>user_alerts</code> создана в Supabase).",
            reply_markup=get_main_keyboard(),
        )


@dp.callback_query(F.data.startswith("delalert_"))
async def delete_user_alert(callback: types.CallbackQuery):
    alert_id = callback.data.split("_", 1)[1]
    try:
        await db_exec(
            lambda: supabase.table("user_alerts")
            .delete()
            .eq("id", alert_id)
            .eq("user_id", callback.from_user.id)
            .execute()
        )
        await callback.answer("Алерт удалён!")
        await callback.message.answer("🗑 Алерт удалён. Нажми <b>🔔 Алерты</b>, чтобы посмотреть обновлённый список.")
    except Exception as e:
        logger.error("DB delete alert error: %s", e)
        await callback.answer("⚠️ Ошибка удаления.", show_alert=True)


# --- Browse Deals by Brand (/brands & /brandmenu) ---

BRAND_DEALS_PAGE_SIZE = 10
CHANNEL_NAV_BRANDS = [
    "Levi's", "Calvin Klein", "New Balance", "Nike", "Jordan", "Adidas", "Puma",
    "Under Armour", "Asics", "On Running", "Mizuno", "Hoka",
    "Salomon", "Armani Exchange", "Emporio Armani", "Lacoste", "Hugo Boss",
    "The North Face", "UGG", "Polo Ralph Lauren", "Carhartt",
    "Timberland", "Columbia", "Tommy Hilfiger", "Crocs",
]


async def fetch_recent_brand_counts(days: int = 14) -> list[tuple[str, int]]:
    since_iso = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    try:
        res = await db_exec(
            lambda: supabase.table("posted_deals")
            .select("brand,title,url")
            .gte("created_at", since_iso)
            .not_.is_("url", "null")
            .order("created_at", desc=True)
            .limit(600)
            .execute()
        )
    except Exception as e:
        logger.error("DB brand counts error: %s", e)
        return []

    seen: set[tuple[str, str]] = set()
    counts: Counter[str] = Counter()
    for r in res.data or []:
        brand = clean_text(r.get("brand") or "")
        title = clean_text(r.get("title") or "")
        url = (r.get("url") or "").strip()
        if not brand or not title or title.startswith("[DEAD]") or not url.startswith("http"):
            continue
        if is_non_us_deal(title, url):
            continue
        key = (brand.lower(), title.lower()[:55])
        if key in seen:
            continue
        seen.add(key)
        counts[brand] += 1

    return sorted(counts.items(), key=lambda x: (-x[1], x[0]))


async def fetch_brand_deals(brand_name: str, limit: int = 40) -> list[dict]:
    try:
        res = await db_exec(
            lambda: supabase.table("posted_deals")
            .select("*")
            .ilike("brand", brand_name)
            .not_.is_("url", "null")
            .order("created_at", desc=True)
            .limit(120)
            .execute()
        )
    except Exception as e:
        logger.error("DB fetch_brand_deals error (%s): %s", brand_name, e)
        return []

    deals: list[dict] = []
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    for r in res.data or []:
        title = clean_text(r.get("title") or "")
        url = (r.get("url") or "").strip()
        if not title or title.startswith("[DEAD]") or not url.startswith("http"):
            continue
        if is_non_us_deal(title, url):
            continue
        norm_u = normalize_url_for_dedup(url)
        t_key = title.lower()[:55]
        if (norm_u and norm_u in seen_urls) or t_key in seen_titles:
            continue
        if norm_u:
            seen_urls.add(norm_u)
        seen_titles.add(t_key)
        deals.append(r)
        if len(deals) >= limit:
            break
    return deals


def build_brands_grid_kb(brand_counts: list[tuple[str, int]]) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    buf: list[InlineKeyboardButton] = []
    for brand, cnt in brand_counts[:24]:
        slug = brand_to_slug(brand)
        if not slug:
            continue
        buf.append(InlineKeyboardButton(text=f"{brand} ({cnt})", callback_data=f"br_{slug}_0"))
        if len(buf) == 2:
            rows.append(buf)
            buf = []
    if buf:
        rows.append(buf)
    rows.append([InlineKeyboardButton(text="🌐 Витрина со всеми скидками", url=STOREFRONT_URL)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def format_brand_deals_page(brand_name: str, deals: list[dict], page: int = 0) -> tuple[str, InlineKeyboardMarkup]:
    slug = brand_to_slug(brand_name) or "all"
    if not deals:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=f"🌐 {brand_name} на витрине", url=storefront_brand_url(brand_name))],
                [InlineKeyboardButton(text="← Все бренды", callback_data="br_list")],
            ]
        )
        return f"📭 По бренду <b>{esc(brand_name)}</b> пока нет свежих US-скидок.", kb

    total_pages = max(1, (len(deals) + BRAND_DEALS_PAGE_SIZE - 1) // BRAND_DEALS_PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    start = page * BRAND_DEALS_PAGE_SIZE
    slice_deals = deals[start: start + BRAND_DEALS_PAGE_SIZE]

    lines = [
        f"🏷 <b>{esc(brand_name)} — последние US-скидки</b> (стр. {page + 1}/{total_pages}, всего {len(deals)})"
    ]
    promo = ACTIVE_STORE_PROMOS.get(brand_name.lower())
    if promo and (time.time() - promo["ts"]) < PROMO_TTL_SECONDS:
        pct_part = f" (-{promo['pct']}%)" if promo.get("pct") else ""
        lines.append(f"🎟 <b>Промокод:</b> <code>{esc(promo['code'])}</code>{pct_part}")
    lines.append("")

    for offset, row in enumerate(slice_deals, 1):
        idx = start + offset
        title = clean_text(row.get("title") or "Дроп")[:95]
        url = (row.get("url") or "").strip()
        price = format_db_price(row.get("price"))
        orig = format_db_price(row.get("orig_price"))
        disc = row.get("discount_pct")
        created_raw = row.get("created_at")

        meta_parts: list[str] = []
        if price:
            p_txt = format_price_multi(price)
            if orig and orig != price:
                p_txt += f" (было {orig})"
            meta_parts.append(p_txt)
        if disc and isinstance(disc, (int, float)) and disc >= 5:
            meta_parts.append(f"🔥 -{int(disc)}%")
        if created_raw:
            try:
                dt = datetime.fromisoformat(str(created_raw).replace("Z", "+00:00")).astimezone(KYIV_TZ)
                meta_parts.append(dt.strftime("%d.%m"))
            except Exception:
                pass

        lines.append(f"{idx}. <a href=\"{html.escape(url)}\">{esc(title)}</a>")
        if meta_parts:
            lines.append(f"   {' · '.join(esc(p) for p in meta_parts)}")

    kb_rows: list[list[InlineKeyboardButton]] = []
    if total_pages > 1:
        nav_row: list[InlineKeyboardButton] = []
        if page > 0:
            nav_row.append(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"br_{slug}_{page - 1}"))
        if page + 1 < total_pages:
            nav_row.append(InlineKeyboardButton(text="➡️ Ещё", callback_data=f"br_{slug}_{page + 1}"))
        if nav_row:
            kb_rows.append(nav_row)
    kb_rows.append([
        InlineKeyboardButton(text=f"🌐 {brand_name} с фото", url=storefront_brand_url(brand_name)),
        InlineKeyboardButton(text="🔄 Обновить", callback_data=f"br_{slug}_{page}"),
    ])
    kb_rows.append([InlineKeyboardButton(text="← Все бренды", callback_data="br_list")])
    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=kb_rows)


@dp.message(F.text == "🏷 Бренды")
@dp.message(Command("brands"))
async def cmd_brands(message: types.Message, state: FSMContext):
    await state.clear()
    parts = (message.text or "").split(maxsplit=1)
    if (message.text or "").startswith("/brands") and len(parts) == 2 and parts[1].strip():
        arg = parts[1].strip()
        brand_name = resolve_brand_slug(arg) or clean_text(arg)
        deals = await fetch_brand_deals(brand_name)
        text, kb = format_brand_deals_page(brand_name, deals, page=0)
        await message.answer(text, disable_web_page_preview=True, reply_markup=kb)
        return

    brand_counts = await fetch_recent_brand_counts()
    if not brand_counts:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="🌐 Открыть витрину", url=STOREFRONT_URL)]]
        )
        await message.answer("📭 Свежих брендовых скидок пока нет. Попробуй позже или открой витрину:", reply_markup=kb)
        return
    await message.answer(
        "🏷 <b>Выбери бренд</b> — покажу последние US-скидки со ссылками:",
        reply_markup=build_brands_grid_kb(brand_counts),
    )


@dp.callback_query(F.data == "br_list")
async def cb_brands_list(callback: types.CallbackQuery):
    brand_counts = await fetch_recent_brand_counts()
    if not brand_counts:
        await callback.answer("Пока нет свежих скидок.", show_alert=False)
        return
    kb = build_brands_grid_kb(brand_counts)
    text = "🏷 <b>Выбери бренд</b> — покажу последние US-скидки со ссылками:"
    try:
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception as e:
        if "message is not modified" not in str(e).lower():
            await callback.message.answer(text, reply_markup=kb)
    await callback.answer()


@dp.callback_query(F.data.startswith("br_"))
async def cb_brand_page(callback: types.CallbackQuery):
    parts = (callback.data or "").split("_")
    if len(parts) != 3:
        await callback.answer("Некорректный запрос.", show_alert=False)
        return
    slug = parts[1]
    try:
        page = int(parts[2])
    except ValueError:
        page = 0
    brand_name = resolve_brand_slug(slug) or slug.title()
    deals = await fetch_brand_deals(brand_name)
    text, kb = format_brand_deals_page(brand_name, deals, page=page)
    try:
        await callback.message.edit_text(text, disable_web_page_preview=True, reply_markup=kb)
    except Exception as e:
        if "message is not modified" not in str(e).lower():
            logger.debug("cb_brand_page edit error: %s", e)
            await callback.message.answer(text, disable_web_page_preview=True, reply_markup=kb)
    await callback.answer()


@dp.message(Command("brandmenu"))
async def cmd_brandmenu(message: types.Message, state: FSMContext):
    await state.clear()
    recent_counts = await fetch_recent_brand_counts(days=30)
    ordered_brands: list[str] = []
    seen_slugs: set[str] = set()
    for b, _cnt in recent_counts:
        sl = brand_to_slug(b)
        if sl and sl not in seen_slugs:
            seen_slugs.add(sl)
            ordered_brands.append(b)
    for b in CHANNEL_NAV_BRANDS:
        sl = brand_to_slug(b)
        if sl and sl not in seen_slugs:
            seen_slugs.add(sl)
            ordered_brands.append(b)
    ordered_brands = ordered_brands[:18]

    rows: list[list[InlineKeyboardButton]] = []
    buf: list[InlineKeyboardButton] = []
    for b in ordered_brands:
        slug = brand_to_slug(b)
        btn_url = f"https://t.me/{BOT_USERNAME}?start=brand_{slug}" if BOT_USERNAME else storefront_brand_url(b)
        buf.append(InlineKeyboardButton(text=b, url=btn_url))
        if len(buf) == 3:
            rows.append(buf)
            buf = []
    if buf:
        rows.append(buf)
    rows.append([InlineKeyboardButton(text="🌐 Открыть витрину всех скидок с фото", url=STOREFRONT_URL)])
    kb = InlineKeyboardMarkup(inline_keyboard=rows)

    menu_text = (
        "🧭 <b>НАВИГАТОР ПО БРЕНДАМ | ArtDrop Radar</b>\n\n"
        "Нажми на нужный бренд — откроются <b>последние актуальные US-скидки</b> "
        "с ценами, процентом скидки и ссылками 👇"
    )
    parts = (message.text or "").split()
    if len(parts) >= 2 and parts[1].lower() == "post" and CHANNEL_ID:
        if ADMIN_USER_ID and message.from_user and message.from_user.id != ADMIN_USER_ID:
            await message.answer("⛔ Команда публикации в канал доступна только админу.", reply_markup=get_main_keyboard())
            return
        await bot.send_message(CHANNEL_ID, menu_text, disable_web_page_preview=True, reply_markup=kb)
        await message.answer(
            "📌 Навигатор по брендам опубликован в канал! Закрепи это сообщение вверху канала.",
            reply_markup=get_main_keyboard(),
        )
        return

    await message.answer(
        menu_text + "\n\n<i>Чтобы опубликовать этот навигатор в канал (и закрепить его), напиши:</i> <code>/brandmenu post</code>",
        disable_web_page_preview=True,
        reply_markup=kb,
    )


# --- Search Posted Deals (/search) ---

@dp.message(F.text == "🔍 Поиск")
@dp.message(Command("search"))
async def cmd_search(message: types.Message, state: FSMContext):
    await state.clear()
    parts = (message.text or "").split(maxsplit=1)
    if (message.text or "").startswith("/search") and len(parts) == 2 and parts[1].strip():
        await run_deal_search(message, parts[1].strip())
        return
    await state.set_state(BotState.waiting_for_search_query)
    await message.answer(
        "🔍 <b>Что ищем среди последних дропов?</b>\nВведи бренд или модель (например: <code>nike</code>, <code>hoodie</code>, <code>salomon</code>):",
        reply_markup=get_cancel_keyboard(),
    )


@dp.message(BotState.waiting_for_search_query, ~F.text.startswith("/"), ~F.text.in_(MENU_BUTTONS))
async def process_search_query(message: types.Message, state: FSMContext):
    await state.clear()
    await run_deal_search(message, (message.text or "").strip())


async def run_deal_search(message: types.Message, query: str) -> None:
    q = clean_text(query)
    if len(q) < 2:
        await message.answer("⚠️ Запрос слишком короткий.", reply_markup=get_main_keyboard())
        return
    try:
        res = await db_exec(
            lambda: supabase.table("posted_deals")
            .select("*")
            .or_(f"title.ilike.%{q}%,brand.ilike.%{q}%")
            .order("created_at", desc=True)
            .limit(8)
            .execute()
        )
    except Exception as e:
        logger.error("DB search error: %s", e)
        await message.answer("⚠️ Ошибка поиска в базе.", reply_markup=get_main_keyboard())
        return

    rows = [
        r for r in (res.data or [])
        if not str(r.get("title") or "").startswith("[DEAD]")
        and not is_non_us_deal(r.get("title") or "", r.get("url") or "")
    ]
    if not rows:
        await message.answer(f"🔎 По запросу <code>{esc(q)}</code> пока ничего не найдено.", reply_markup=get_main_keyboard())
        return

    lines = [f"🔍 <b>Последние US-дропы по запросу «{esc(q)}» ({len(rows)}):</b>\n"]
    for idx, row in enumerate(rows, 1):
        title = esc(row.get("title") or "Дроп")
        brand = esc(row.get("brand") or "")
        price = format_db_price(row.get("price"))
        url = row.get("url")
        price_part = f" — <code>{esc(format_price_multi(price))}</code>" if price else ""
        if not url and str(row.get("deal_id") or "").startswith("http"):
            url = row["deal_id"]
        if url:
            lines.append(f"{idx}. <b>[{brand}]</b> <a href=\"{html.escape(url)}\">{title}</a>{price_part}")
        else:
            lines.append(f"{idx}. <b>[{brand}]</b> {title}{price_part}")

    await message.answer("\n".join(lines), disable_web_page_preview=True, reply_markup=get_main_keyboard())


# --- Cross-Store Model Hunt for Tracked Items ---

MODEL_FILLER_WORDS = {
    "men", "mens", "women", "womens", "unisex", "adult", "official", "us", "usa",
    "online", "store", "shop", "shoes", "shoe", "sneakers", "sneaker", "footwear",
    "clothing", "apparel", "originals", "original", "sale", "clearance", "new",
    "with", "and", "the", "for", "in", "by", "of", "on", "at", "to", "a", "an",
    "style", "color", "size", "sizes", "edition", "collection", "series", "classic",
    "athletic", "running", "lifestyle", "casual", "training", "walking", "sport", "sports",
    "se", "qs", "prm", "premium", "essential", "essentials", "ltd", "limited", "lx", "sp", "nrg",
}

MODEL_COLOR_WORDS = {
    "black", "white", "gray", "grey", "silver", "gold", "red", "blue", "navy", "green",
    "olive", "brown", "tan", "beige", "cream", "sail", "ivory", "pink", "purple", "orange",
    "yellow", "volt", "crimson", "metallic", "platinum", "pewter", "anthracite", "obsidian",
    "charcoal", "khaki", "indigo", "medium", "dark", "light", "wash", "multi", "multicolor",
    "triple", "iron", "bone", "coconut", "milk", "photon", "dust", "smoke", "wolf", "summit",
    "alabaster", "bicoastal", "flat", "pure", "pale", "bright", "deep", "vivid", "core",
}

GENERIC_GARMENT_WORDS = {
    "vest", "jacket", "coat", "parka", "puffer", "windbreaker", "anorak", "bomber",
    "shell", "outerwear", "trucker", "sherpa", "hoodie", "hoodies", "sweatshirt",
    "sweater", "pullover", "crewneck", "cardigan", "fleece", "shirt", "shirts",
    "tshirt", "tee", "tees", "top", "tops", "polo", "henley", "thermal", "tank",
    "jeans", "denim", "pants", "chinos", "trousers", "joggers", "sweatpants", "shorts",
    "leggings", "tracksuit", "boots", "boot", "slides", "slide", "sandals", "sandal",
    "runners", "runner", "trainers", "trainer", "bag", "backpack", "tote", "crossbody",
    "hat", "cap", "beanie", "socks", "belt", "gloves", "scarf", "long", "sleeve", "short",
    "relaxed", "slim", "straight", "loose", "fit", "button", "up", "zip", "quarter", "half", "full",
}

CROSS_EXCLUDE_RE = re.compile(
    r"\b(?:used|pre-?owned|worn|refurbished|defect|damaged|box\s+only|empty\s+box|no\s+box"
    r"|shoelaces?|laces\s+only|insole|insoles|replacement|replica|dupe|faux|inspired)\b",
    re.IGNORECASE,
)


def invalidate_tracked_items_cache() -> None:
    _TRACKED_ITEMS_CACHE["ts"] = 0.0


def extract_item_sku(url: str, title: str = "") -> str | None:
    """Extract canonical product SKU/style-color code from product URL or title."""
    u = url or ""
    t = title or ""
    # 1. Nike / Jordan style-color (e.g. CD6404-100, BV1021-001, 554724-074)
    for src in (u, t):
        m = re.search(r"(?:^|[/\s(=,:_-])((?:[A-Z]{1,2}\d{4,5}|\d{6})-\d{3})(?:$|[/\s),.?&])", src, re.IGNORECASE)
        if m:
            return m.group(1).upper()
    # 2. The North Face (NF0A...)
    for src in (u, t):
        m = re.search(r"\b(NF0A[A-Z0-9]{4,8})\b", src, re.IGNORECASE)
        if m:
            return m.group(1).upper()
    # 3. Levi's /p/<SKU>
    m_levi = re.search(r"levi\.com/[^?]+/p/([A-Z0-9]{8,10})\b", u, re.IGNORECASE)
    if m_levi:
        return m_levi.group(1).upper()
    # 4. Adidas /<SKU>.html (6 chars like B75806, IH1234, JI0123)
    m_ad = re.search(r"adidas\.[^/]+/[^?]+/([A-Z]{1,2}\d{4,5})\.html", u, re.IGNORECASE)
    if m_ad:
        return m_ad.group(1).upper()
    # 5. Asics (e.g. 1201A789-100 or 1201A789)
    for src in (u, t):
        m = re.search(r"\b(\d{4}[A-Z]\d{3}(?:-\d{3})?)\b", src, re.IGNORECASE)
        if m:
            return m.group(1).upper()
    # 6. New Balance style code (e.g. M990GL6, U9060ECA, MR530SG)
    if "newbalance" in u.lower() or "new balance" in t.lower():
        for src in (u, t):
            m = re.search(r"\b([A-Z]{1,3}\d{3,4}[A-Z]{1,3}\d?[A-Z]?)\b", src)
            if m:
                return m.group(1).upper()
    return None


def extract_tracked_model_info(item: dict) -> dict:
    """Derive a clean cross-store search query, model tokens, and SKU from a tracked_items record."""
    url = (item.get("url") or "").strip()
    raw_title = clean_text(item.get("title") or "")
    raw_brand = clean_text(item.get("brand") or "")
    if not raw_title or raw_title.lower() == "брендовая вещь" or re.search(r"[а-яё]", raw_title, re.IGNORECASE):
        url_title = extract_title_from_url(url)
        if url_title and url_title.lower() != "брендовая вещь":
            raw_title = url_title

    brand = find_matched_brand(raw_brand) or find_matched_brand(raw_title) or find_matched_brand(url) or raw_brand
    if brand.lower() in ("брендовая вещь", "одежда", "товар", "fashion"):
        brand = ""

    sku = extract_item_sku(url, raw_title)
    sku_compact = re.sub(r"[^a-z0-9]", "", sku.lower()) if sku else ""

    # Clean store suffixes like ". Nike.com", "| Levi's US", "| adidas US"
    t = raw_title
    t = re.sub(r"\.\s*[A-Za-z0-9-]+\.(?:com|us|net|org)\b.*$", "", t, flags=re.IGNORECASE)
    t = re.split(r"\s*[|•—–]\s*", t, maxsplit=1)[0].strip()
    # Strip trailing " - Color" suffix when left part still looks like a model name
    if " - " in t:
        left, _right = t.split(" - ", 1)
        if len(left.strip()) >= 5:
            t = left.strip()
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)
    # Remove apostrophe possessives like Men's -> Mens, Levi's -> Levis
    t_clean = re.sub(r"['’]s\b", "s", t, flags=re.IGNORECASE)
    t_clean = re.sub(r"['’]", "", t_clean)

    # Extract tokens keeping hyphenated model codes like P-6000, XT-6, Gel-Kayano
    raw_tokens = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", t_clean)
    brand_words = set(re.findall(r"[a-z0-9]+", re.sub(r"['’]s\b|['’]", "", brand.lower())))
    brand_words.add(brand_to_slug(brand))

    # Drop SKU token itself from model words so we match ALL colorways (Option 1)
    non_brand: list[str] = []
    for tok in raw_tokens:
        low = tok.lower()
        comp = re.sub(r"[^a-z0-9]", "", low)
        if not comp:
            continue
        if sku_compact and comp == sku_compact:
            continue
        if low in brand_words or comp in brand_words:
            continue
        if low in MODEL_FILLER_WORDS:
            continue
        if low not in non_brand:
            non_brand.append(low)

    # Remove colorway words ONLY if at least one non-color model token remains
    without_colors = [w for w in non_brand if w not in MODEL_COLOR_WORDS]
    core_tokens = without_colors if without_colors else non_brand
    core_tokens = core_tokens[:6]

    digit_tokens = [w for w in core_tokens if any(ch.isdigit() for ch in w)]
    distinctive_tokens = [w for w in core_tokens if w not in GENERIC_GARMENT_WORDS]

    # Build clean human-readable search query (e.g. "Nike P-6000", "Adidas Samba OG")
    q_parts: list[str] = []
    if brand:
        q_parts.append(brand)
    for tok in core_tokens[:4]:
        if any(ch.isdigit() for ch in tok) and "-" in tok:
            q_parts.append(tok.upper())
        elif len(tok) <= 2 and tok.isalpha():
            q_parts.append(tok.upper())
        else:
            q_parts.append(tok.title() if tok.isalpha() else tok.upper())
    search_query = " ".join(q_parts).strip()

    tracked_usd = price_to_usd(item.get("last_price"))
    host = urlparse(url).netloc.lower() if url else ""

    return {
        "brand": brand,
        "sku": sku,
        "sku_compact": sku_compact,
        "search_query": search_query,
        "core_tokens": core_tokens,
        "distinctive_tokens": distinctive_tokens,
        "digit_tokens": digit_tokens,
        "norm_url": normalize_url_for_dedup(url),
        "tracked_usd": tracked_usd,
        "host": host,
    }


def _token_matches_text(tok: str, text_low: str, text_norm: str, text_compact: str) -> bool:
    if any(ch.isdigit() for ch in tok):
        if "-" in tok:
            parts = [p for p in tok.split("-") if p]
            if parts:
                pat = r"(?<![a-z0-9])" + r"[\s-]*".join(re.escape(p) for p in parts) + r"(?![a-z0-9])"
                if re.search(pat, text_low):
                    return True
        comp = re.sub(r"[^a-z0-9]", "", tok)
        if re.search(rf"(?<![a-z0-9]){re.escape(tok)}(?![a-z0-9])", text_low):
            return True
        if len(comp) >= 4 and re.search(rf"(?<![a-z0-9]){re.escape(comp)}(?![a-z0-9])", text_norm):
            return True
        return False
    return bool(re.search(rf"\b{re.escape(tok)}s?\b", text_norm))


def match_candidate_to_tracked_item(
    cand_title: str,
    cand_url: str,
    item_info: dict,
    cand_sku: str | None = None,
) -> tuple[bool, bool]:
    """Return (is_match, is_exact_sku) for a candidate listing vs a tracked item (any colorway + exact SKU badge)."""
    if not cand_title or not cand_url:
        return False, False
    if STOP_WORDS_REGEX.search(cand_title) or CROSS_EXCLUDE_RE.search(cand_title):
        return False, False
    if is_non_us_deal(cand_title, cand_url):
        return False, False

    cand_norm_url = normalize_url_for_dedup(cand_url)
    if cand_norm_url and item_info.get("norm_url") and cand_norm_url == item_info["norm_url"]:
        return False, False

    text_low = clean_text(cand_title).lower()
    text_norm = re.sub(r"[^a-z0-9\s]", " ", text_low)
    text_compact = re.sub(r"[^a-z0-9]", "", text_low)
    url_compact = re.sub(r"[^a-z0-9]", "", cand_url.lower())
    sku_field_compact = re.sub(r"[^a-z0-9]", "", (cand_sku or "").lower())

    sku_compact = item_info.get("sku_compact") or ""
    is_exact_sku = bool(
        len(sku_compact) >= 6
        and (sku_compact in text_compact or sku_compact in url_compact or (sku_field_compact and sku_compact in sku_field_compact))
    )
    if is_exact_sku:
        cand_host = urlparse(cand_url).netloc.lower().removeprefix("www.")
        tracked_host = (item_info.get("host") or "").lower().removeprefix("www.")
        if cand_host and tracked_host and cand_host == tracked_host:
            return False, False
        return True, True

    # Brand check
    brand = item_info.get("brand") or ""
    if brand:
        cand_brand = find_matched_brand(cand_title)
        b_slug = brand_to_slug(brand)
        brand_ok = (
            (cand_brand and cand_brand.lower() == brand.lower())
            or (b_slug and (b_slug in text_compact or b_slug in url_compact))
            or (brand.lower() == "jordan" and cand_brand == "Nike" and "jordan" in text_low)
            or (brand.lower() == "nike" and cand_brand == "Jordan" and "nike" in text_low)
        )
        if not brand_ok:
            return False, False

    core_tokens: list[str] = item_info.get("core_tokens") or []
    digit_tokens: list[str] = item_info.get("digit_tokens") or []
    distinctive: list[str] = item_info.get("distinctive_tokens") or []
    if not core_tokens:
        return False, False

    # Reject garment-type mismatches (e.g. tracked "Puffer Jacket" must never match a "Vest", "Pants" != "Shorts")
    garment_groups: tuple[tuple[str, set[str]], ...] = (
        ("vest", {"vest", "vests", "gilet"}),
        ("jacket", {"jacket", "jackets", "coat", "coats", "parka", "parkas", "windbreaker", "anorak", "bomber"}),
        ("hoodie", {"hoodie", "hoodies", "sweatshirt", "sweatshirts", "crewneck", "pullover", "sweater", "cardigan"}),
        ("tee", {"tee", "tees", "tshirt", "shirt", "shirts", "polo", "henley", "tank"}),
        ("shorts", {"shorts"}),
        ("pants", {"pants", "pant", "joggers", "jogger", "sweatpants", "jeans", "chinos", "trousers", "leggings", "tights"}),
        ("shoes", {"shoe", "shoes", "sneaker", "sneakers", "boot", "boots", "slide", "slides", "sandal", "sandals"}),
        ("bag", {"bag", "bags", "backpack", "backpacks", "tote", "duffel", "duffle", "crossbody"}),
        ("hat", {"hat", "hats", "cap", "caps", "beanie", "beanies"}),
    )
    tracked_token_set = set(core_tokens)
    cand_word_set = set(text_norm.split())
    tracked_groups = {g for g, words in garment_groups if tracked_token_set & words}
    cand_groups = {g for g, words in garment_groups if cand_word_set & words}
    if tracked_groups and cand_groups and not (tracked_groups & cand_groups):
        return False, False

    # Every numeric model token (e.g. p-6000, 990v6, 501, 90) MUST match
    for dt in digit_tokens:
        if not _token_matches_text(dt, text_low, text_norm, text_compact):
            return False, False

    if distinctive:
        dist_hits = sum(1 for tok in distinctive if _token_matches_text(tok, text_low, text_norm, text_compact))
        if len(distinctive) == 1:
            tok = distinctive[0]
            if dist_hits < 1:
                return False, False
            # Guard against short single non-digit word like "pro" or "air"
            if not any(ch.isdigit() for ch in tok) and len(tok) < 5:
                core_hits = sum(1 for c in core_tokens if _token_matches_text(c, text_low, text_norm, text_compact))
                if core_hits < 2:
                    return False, False
            return True, False
        if len(distinctive) == 2:
            return (dist_hits == 2), False
        return (dist_hits >= max(2, len(distinctive) - 1)), False

    # No distinctive tokens (only garment nouns like "fleece hoodie"): require >=2 tokens and all matched
    if len(core_tokens) < 2:
        return False, False
    core_hits = sum(1 for c in core_tokens if _token_matches_text(c, text_low, text_norm, text_compact))
    return (core_hits == len(core_tokens)), False


async def get_cached_tracked_items() -> list[dict]:
    now = time.time()
    if now - float(_TRACKED_ITEMS_CACHE.get("ts") or 0.0) < 300:
        return list(_TRACKED_ITEMS_CACHE.get("items") or [])
    try:
        res = await db_exec(lambda: supabase.table("tracked_items").select("*").execute())
        rows = res.data or []
        enriched: list[dict] = []
        for row in rows:
            copy = dict(row)
            copy["_model_info"] = extract_tracked_model_info(copy)
            enriched.append(copy)
        _TRACKED_ITEMS_CACHE["items"] = enriched
        _TRACKED_ITEMS_CACHE["ts"] = now
        return enriched
    except Exception as e:
        logger.debug("tracked_items cache load error: %s", e)
        return list(_TRACKED_ITEMS_CACHE.get("items") or [])


def _is_plausible_alt_price(cand_usd: float | None, tracked_usd: float | None) -> bool:
    if cand_usd is None or cand_usd < 8.0 or cand_usd > 2500.0:
        return False
    if tracked_usd and tracked_usd >= 40.0 and cand_usd < tracked_usd * 0.25:
        return False
    return True


ALT_ALERT_TTL_SECONDS = 7 * 86400
_SEARCH_URL_PATH_RE = re.compile(r"/(?:search|sr|w|find|browse/search)(?:/|$)", re.IGNORECASE)
_SEARCH_URL_QUERY_KEYS = {"q", "query", "keyword", "term", "searchterm", "k", "s"}
_ALT_SIZE_GENDER_RE = re.compile(
    r"\b(?:sz|size|us|eu|uk)\s*\d+(?:\.\d)?\b"
    r"|\b(?:men|mens|women|womens|unisex|adult|youth|kids|kid|boys|boy|girls|girl)\b"
    r"|\b(?:xxs|xs|xxl|xxxl|2xl|3xl|4xl)\b",
    re.IGNORECASE,
)


def _is_generic_search_url(url: str | None) -> bool:
    if not url:
        return True
    parsed = urlparse(url.strip())
    if _SEARCH_URL_PATH_RE.search(parsed.path or ""):
        return True
    if parsed.query:
        qs_keys = {k.lower() for k in parse_qs(parsed.query, keep_blank_values=False)}
        if qs_keys & _SEARCH_URL_QUERY_KEYS:
            return True
    return False


def _canonical_alt_store(store: str | None, url: str | None = None) -> str:
    raw_store = clean_text(store or "")
    host = ""
    if url:
        parsed = urlparse(url.strip())
        if parsed.query:
            murl_vals = parse_qs(parsed.query, keep_blank_values=False).get("murl")
            if murl_vals and murl_vals[0].strip().lower().startswith("http"):
                parsed = urlparse(murl_vals[0].strip())
        host = parsed.netloc.lower().removeprefix("www.")
    if "ebay" in raw_store.lower() or host.endswith("ebay.com"):
        return "ebay"
    if " • " in raw_store:
        parts = [p.strip() for p in raw_store.split(" • ") if p.strip()]
        if parts:
            raw_store = parts[-1] if parts[0].startswith(("🇺🇸", "[")) else parts[0]
    cleaned = raw_store.lower().removeprefix("www.")
    cleaned = re.sub(r"\.(?:com|us|net|org|co\.uk)$", "", cleaned)
    cleaned = re.sub(r"[^a-z0-9]+", "", cleaned)
    if cleaned:
        return cleaned[:40]
    if host:
        host_clean = re.sub(r"\.(?:com|us|net|org|co\.uk)$", "", host)
        host_clean = re.sub(r"[^a-z0-9]+", "", host_clean)
        if host_clean:
            return host_clean[:40]
    return "store"


def _canonical_alt_title(title: str | None) -> str:
    raw = _ALT_SIZE_GENDER_RE.sub(" ", clean_text(title or ""))
    norm = normalize_deal_title(raw)
    if not norm:
        return ""
    norm = _ALT_SIZE_GENDER_RE.sub(" ", norm)
    tokens = sorted({tok for tok in norm.split() if len(tok) > 1 or tok.isdigit()})
    return " ".join(tokens)[:80]


def _build_alt_dedup_keys(item_id: int, alt: dict) -> list[str]:
    alt_url = (alt.get("url") or "").strip()
    title = alt.get("title") or ""
    canon_store = _canonical_alt_store(alt.get("store"), alt_url)
    canon_title = _canonical_alt_title(title)
    norm_u = normalize_url_for_dedup(alt_url)
    cand_sku = extract_item_sku(alt_url, title)
    is_exact = bool(alt.get("exact_sku"))

    keys: list[str] = []
    if norm_u and not _is_generic_search_url(alt_url):
        keys.append(f"url:{norm_u[:160]}")
    if cand_sku:
        keys.append(f"sku:{canon_store}:{cand_sku.lower()}")
    if canon_title:
        keys.append(f"prod:{canon_store}:{canon_title}")
    if is_exact:
        keys.append(f"item_store_sku:{int(item_id)}:{canon_store}")
        keys.append(f"item_best_sku:{int(item_id)}")
    else:
        keys.append(f"item_store:{int(item_id)}:{canon_store}")
        keys.append(f"item_best:{int(item_id)}")
    return keys


async def load_notified_tracked_alts_from_db() -> None:
    """Load recent cross-store tracked alerts from Supabase so restarts never re-send duplicate cards."""
    try:
        since_iso = (datetime.now(timezone.utc) - timedelta(seconds=ALT_ALERT_TTL_SECONDS)).isoformat()
        res = await db_exec(
            lambda: supabase.table("tracked_alt_alerts")
            .select("dedup_key,user_id,price_usd,notified_at")
            .gte("notified_at", since_iso)
            .limit(5000)
            .execute()
        )
        loaded = 0
        for row in res.data or []:
            dkey = str(row.get("dedup_key") or "")
            uid = row.get("user_id")
            price_val = row.get("price_usd")
            if not dkey or uid is None or price_val is None:
                continue
            prefix = f"{int(uid)}|"
            raw_key = dkey[len(prefix):] if dkey.startswith(prefix) else dkey
            ts = time.time()
            try:
                ts = datetime.fromisoformat(str(row["notified_at"]).replace("Z", "+00:00")).timestamp()
            except Exception:
                pass
            NOTIFIED_TRACKED_ALTS[(int(uid), raw_key)] = (float(price_val), ts)
            loaded += 1
        if loaded:
            logger.info("🎯 Загружено %d ключей дедупликации кросс-поиска из Supabase.", loaded)
    except Exception as e:
        logger.debug("tracked_alt_alerts load skipped (table may not exist yet): %s", e)


def _schedule_tracked_alt_persist(user_id: int, item_id: int, keys: list[str], cand_usd: float, ts: float) -> None:
    async def _save():
        try:
            now_iso = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
            rows = [
                {
                    "dedup_key": f"{int(user_id)}|{k}",
                    "user_id": int(user_id),
                    "item_id": int(item_id),
                    "price_usd": float(cand_usd),
                    "notified_at": now_iso,
                }
                for k in keys
            ]
            if rows:
                await db_exec(
                    lambda: supabase.table("tracked_alt_alerts")
                    .upsert(rows, on_conflict="dedup_key")
                    .execute()
                )
        except Exception as e:
            logger.debug("tracked_alt_alerts save skipped: %s", e)

    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_save())
    except RuntimeError:
        pass


def _should_notify_alt(user_id: int, item_id: int, alt: dict, cand_usd: float) -> bool:
    keys = _build_alt_dedup_keys(item_id, alt)
    now = time.time()
    uid = int(user_id)
    for k in keys:
        prev = NOTIFIED_TRACKED_ALTS.get((uid, k))
        if prev is None:
            continue
        prev_usd, prev_ts = prev
        if (now - prev_ts) > ALT_ALERT_TTL_SECONDS:
            continue
        if cand_usd > prev_usd - 1.0:
            return False
    return True


def _record_notified_alt(user_id: int, item_id: int, alt: dict, cand_usd: float) -> None:
    uid = int(user_id)
    now = time.time()
    keys = _build_alt_dedup_keys(item_id, alt)
    if alt.get("exact_sku"):
        best_non_exact = f"item_best:{int(item_id)}"
        prev_best = NOTIFIED_TRACKED_ALTS.get((uid, best_non_exact))
        if prev_best is None or cand_usd < prev_best[0]:
            keys.append(best_non_exact)
    if len(NOTIFIED_TRACKED_ALTS) > 10000:
        oldest_keys = sorted(NOTIFIED_TRACKED_ALTS.items(), key=lambda kv: kv[1][1])[:2000]
        for k, _ in oldest_keys:
            NOTIFIED_TRACKED_ALTS.pop(k, None)
    for k in keys:
        NOTIFIED_TRACKED_ALTS[(uid, k)] = (float(cand_usd), now)
    _schedule_tracked_alt_persist(uid, int(item_id), keys, float(cand_usd), now)


async def send_tracked_alt_alert(item: dict, item_info: dict, alt: dict) -> bool:
    user_id = item.get("user_id")
    item_id = item.get("id")
    alt_url = (alt.get("url") or "").strip()
    cand_usd = alt.get("price_usd")
    if not user_id or not item_id or not alt_url or cand_usd is None:
        return False

    if not _should_notify_alt(user_id, item_id, alt, cand_usd):
        return False

    tracked_usd = item_info.get("tracked_usd")
    is_exact = bool(alt.get("exact_sku"))
    header = "🎯 <b>ТОЧНЫЙ SKU ДЕШЕВЛЕ В ДРУГОМ МАГАЗИНЕ!</b>" if is_exact else "🎯 <b>НАШЁЛ ТВОЮ МОДЕЛЬ ДЕШЕВЛЕ!</b>"

    tracked_price_str = item.get("last_price") or DEFAULT_PRICE_PLACEHOLDER
    price_str = alt.get("price") or f"${cand_usd:.2f}"
    orig_part = f" (было {esc(alt['orig_price'])})" if alt.get("orig_price") else ""
    save_line = ""
    if tracked_usd and tracked_usd > cand_usd:
        diff = tracked_usd - cand_usd
        save_pct = int(round(diff / tracked_usd * 100))
        save_line = f"\n💰 <b>Экономия:</b> -${diff:.2f} (-{save_pct}%)"

    store_name = alt.get("store") or "US Store"
    msg = (
        f"{header}\n\n"
        f"📌 <b>Отслеживаешь:</b> {esc(item_info['search_query'] or item.get('title'))} "
        f"(сейчас <code>{esc(tracked_price_str)}</code>)\n"
        f"🏪 <b>Найдено в:</b> {esc(store_name)}\n"
        f"📦 <b>Товар:</b> {esc((alt.get('title') or '')[:120])}\n"
        f"💳 <b>Цена:</b> <code>{esc(format_price_multi(price_str))}</code>{orig_part}"
        f"{save_line}"
    )

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=f"🛒 Купить ({store_name[:22]})", url=alt_url)],
            [InlineKeyboardButton(text="📌 Моя отслеживаемая ссылка", url=item["url"])],
        ]
    )
    try:
        await send_photo_or_text(
            user_id,
            msg,
            image_url=alt.get("image_url") or item.get("image_url"),
            reply_markup=kb,
            disable_web_page_preview=False,
            disable_notification=is_quiet_hours(),
        )
        _record_notified_alt(user_id, item_id, alt, cand_usd)
        return True
    except Exception as e:
        logger.debug("Tracked alt alert error (uid=%s): %s", user_id, e)
        return False


async def notify_tracked_item_matches(
    title: str,
    brand: str,
    price: str,
    url: str,
    store: str,
    image_url: str | None = None,
    orig_price: str | None = None,
    discount_pct: int | None = None,
) -> None:
    """Passively match any radar deal (even if skipped by channel sniper) against all users' tracked_items."""
    cand_usd = price_to_usd(price)
    if cand_usd is None or cand_usd < 8.0:
        return
    tracked_items = await get_cached_tracked_items()
    if not tracked_items:
        return

    for item in tracked_items:
        info = item.get("_model_info") or extract_tracked_model_info(item)
        matched, is_exact = match_candidate_to_tracked_item(title, url, info)
        if not matched:
            continue
        tracked_usd = info.get("tracked_usd")
        if not _is_plausible_alt_price(cand_usd, tracked_usd):
            continue
        if tracked_usd is not None and cand_usd >= tracked_usd - 0.99:
            continue
        alt = {
            "store": store,
            "title": title,
            "price": price,
            "price_usd": cand_usd,
            "orig_price": orig_price,
            "discount_pct": discount_pct,
            "url": url,
            "image_url": image_url,
            "exact_sku": is_exact,
        }
        await send_tracked_alt_alert(item, info, alt)


async def _search_posted_deals_for_item(item_info: dict) -> list[dict]:
    brand = item_info.get("brand") or ""
    if not brand:
        return []
    since_iso = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
    try:
        res = await db_exec(
            lambda: supabase.table("posted_deals")
            .select("title,brand,url,price,orig_price,discount_pct,image_url")
            .ilike("brand", brand)
            .gte("created_at", since_iso)
            .not_.is_("url", "null")
            .order("created_at", desc=True)
            .limit(120)
            .execute()
        )
    except Exception:
        return []

    hits: list[dict] = []
    for row in res.data or []:
        t = clean_text(row.get("title") or "")
        u = (row.get("url") or "").strip()
        if not t or t.startswith("[DEAD]") or not u.startswith("http"):
            continue
        matched, is_exact = match_candidate_to_tracked_item(t, u, item_info)
        if not matched:
            continue
        p_str = format_db_price(row.get("price"))
        p_usd = price_to_usd(p_str)
        if not _is_plausible_alt_price(p_usd, item_info.get("tracked_usd")):
            continue
        host = urlparse(u).netloc.lower().replace("www.", "")
        hits.append({
            "store": host or "Радар скидок",
            "title": t,
            "price": p_str or f"${p_usd:.2f}",
            "price_usd": p_usd,
            "orig_price": format_db_price(row.get("orig_price")),
            "discount_pct": row.get("discount_pct"),
            "url": u,
            "image_url": row.get("image_url"),
            "exact_sku": is_exact,
        })
    return hits


async def _search_zappos_family_for_item(base_host: str, store_name: str, item_info: dict) -> list[dict]:
    query = item_info.get("search_query") or ""
    if len(query) < 3:
        return []
    search_url = f"https://{base_host}/search?term={quote_plus(query)}&s=price/asc/"
    hits: list[dict] = []
    try:
        async with AsyncSession() as s:
            r = await s.get(search_url, impersonate="chrome", timeout=15)
            if r.status_code != 200:
                return []
            m = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});?\s*</script>", r.text, re.S)
            if not m:
                return []
            d = json.loads(m.group(1))
            items = (d.get("products") or {}).get("list") or []
            for it in items[:30]:
                b_name = clean_text(it.get("brandName") or "")
                p_name = clean_text(it.get("productName") or "")
                full_title = f"{b_name} {p_name}".strip()
                rel_url = it.get("productUrl") or ""
                if not full_title or not rel_url:
                    continue
                full_url = f"https://{base_host}{rel_url}" if rel_url.startswith("/") else rel_url
                matched, is_exact = match_candidate_to_tracked_item(full_title, full_url, item_info)
                if not matched:
                    continue
                price_str = clean_text(it.get("price") or "")
                p_usd = price_to_usd(price_str)
                if not _is_plausible_alt_price(p_usd, item_info.get("tracked_usd")):
                    continue
                orig_str = clean_text(it.get("originalPrice") or "") or None
                img_url = it.get("thumbnailImageUrl")
                if not img_url and it.get("imageId"):
                    img_url = f"https://m.media-amazon.com/images/I/{it['imageId']}._AC_SR736,920_.jpg"
                hits.append({
                    "store": store_name,
                    "title": full_title,
                    "price": price_str or f"${p_usd:.2f}",
                    "price_usd": p_usd,
                    "orig_price": orig_str,
                    "discount_pct": None,
                    "url": full_url,
                    "image_url": img_url,
                    "exact_sku": is_exact,
                })
    except Exception as e:
        logger.debug("Cross-search %s error (%s): %s", store_name, query, e)
    return hits


async def _search_ebay_for_item(item_info: dict, sess: aiohttp.ClientSession) -> list[dict]:
    query = item_info.get("search_query") or ""
    if not (EBAY_CLIENT_ID and EBAY_CLIENT_SECRET) or len(query) < 3:
        return []
    token = await _get_ebay_oauth_token(sess)
    if not token:
        return []
    official_sellers = {s[0].lower(): s[1] for s in EBAY_OFFICIAL_SELLERS}
    sellers_filter = "|".join(official_sellers.keys())
    headers = {
        "Authorization": f"Bearer {token}",
        "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
        "X-EBAY-C-ENDUSERCTX": "contextualLocation=country=US,zip=19720",
    }
    params = {
        "q": query,
        "category_ids": "11450",
        "filter": f"sellers:{{{sellers_filter}}},buyingOptions:{{FIXED_PRICE}},conditions:{{NEW}},itemLocationCountry:US,price:[10..600],priceCurrency:USD",
        "sort": "price",
        "limit": "40",
    }
    hits: list[dict] = []
    try:
        async with sess.get(
            "https://api.ebay.com/buy/browse/v1/item_summary/search",
            params=params,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            if resp.status != 200:
                return []
            data = await resp.json()
        for it in data.get("itemSummaries") or []:
            seller_obj = it.get("seller") or {}
            seller_name = (seller_obj.get("username") or "").strip().lower()
            store_label = official_sellers.get(seller_name)
            if not store_label:
                continue

            title = clean_text(it.get("title") or "")
            raw_url = (it.get("itemWebUrl") or "").strip().split("?", 1)[0]
            if not title or not raw_url:
                continue
            matched, is_exact = match_candidate_to_tracked_item(title, raw_url, item_info)
            if not matched:
                continue

            price_obj = it.get("price") or {}
            if (price_obj.get("currency") or "USD").upper() != "USD":
                continue
            try:
                sale_val = float(price_obj.get("value") or 0)
            except (TypeError, ValueError):
                continue
            if not _is_plausible_alt_price(sale_val, item_info.get("tracked_usd")):
                continue

            orig_str = None
            mp = it.get("marketingPrice") or {}
            try:
                if (mp.get("originalPrice") or {}).get("value"):
                    ov = float(mp["originalPrice"]["value"])
                    if ov > sale_val:
                        orig_str = f"${ov:.2f}"
            except (TypeError, ValueError):
                pass
            img = ((it.get("image") or {}).get("imageUrl") or "").strip() or None
            if img:
                img = re.sub(r"/s-l\d+\.(jpg|jpeg|png|webp)$", r"/s-l1600.\1", img, flags=re.I)
            hits.append({
                "store": store_label,
                "title": title,
                "price": f"${sale_val:.2f}",
                "price_usd": sale_val,
                "orig_price": orig_str,
                "discount_pct": None,
                "url": raw_url,
                "image_url": img,
                "exact_sku": is_exact,
            })
    except Exception as e:
        logger.debug("Cross-search eBay error (%s): %s", query, e)
    return hits


async def _search_rakuten_for_item(item_info: dict, sess: aiohttp.ClientSession) -> list[dict]:
    query = item_info.get("search_query") or ""
    if not (RAKUTEN_CLIENT_ID and RAKUTEN_CLIENT_SECRET and RAKUTEN_SID) or len(query) < 3:
        return []
    token = await _get_rakuten_oauth_token(sess)
    if not token:
        return []
    hits: list[dict] = []
    try:
        async with sess.get(
            f"https://api.linksynergy.com/productsearch/1.0?keyword={quote_plus(query)}&max=50&pagenumber=1",
            headers={"Authorization": f"Bearer {token}"},
            timeout=aiohttp.ClientTimeout(total=15),
        ) as pr:
            if pr.status != 200:
                return []
            root = ET.fromstring(await pr.text())

        best_by_key: dict[tuple[str, str], dict] = {}
        for it in root.findall(".//item"):
            raw_title = clean_text(it.findtext("productname") or "")
            merchant = clean_text(it.findtext("merchantname") or "Rakuten US")
            link_url = (it.findtext("linkurl") or "").strip()
            if not raw_title or not link_url:
                continue
            price_el = it.find("price")
            sale_el = it.find("saleprice")
            cur_ok = True
            for el in (price_el, sale_el):
                cur_attr = (el.get("currency") or "").strip().upper() if el is not None else ""
                if cur_attr and cur_attr != "USD":
                    cur_ok = False
            if not cur_ok:
                continue

            murl = parse_qs(urlparse(link_url).query).get("murl", [link_url])[0]
            sku_xml = (it.findtext("sku") or "").strip()
            base_title = RAKUTEN_SIZE_RE.sub("", raw_title).strip()
            matched, is_exact = match_candidate_to_tracked_item(base_title, murl, item_info, cand_sku=sku_xml)
            if not matched:
                continue

            try:
                reg_val = float((it.findtext("price") or "0").strip())
                sale_val = float((it.findtext("saleprice") or "0").strip())
            except ValueError:
                continue
            eff_val = sale_val if (sale_val > 0 and (reg_val <= 0 or sale_val <= reg_val)) else reg_val
            if not _is_plausible_alt_price(eff_val, item_info.get("tracked_usd")):
                continue
            orig_str = f"${reg_val:.2f}" if (reg_val > eff_val) else None
            gkey = (merchant.lower(), base_title.lower()[:55])
            prev = best_by_key.get(gkey)
            if prev is None or eff_val < prev["price_usd"]:
                best_by_key[gkey] = {
                    "store": merchant,
                    "title": base_title,
                    "price": f"${eff_val:.2f}",
                    "price_usd": eff_val,
                    "orig_price": orig_str,
                    "discount_pct": None,
                    "url": link_url,
                    "image_url": (it.findtext("imageurl") or "").strip() or None,
                    "exact_sku": is_exact,
                }
        hits = list(best_by_key.values())
    except Exception as e:
        logger.debug("Cross-search Rakuten error (%s): %s", query, e)
    return hits


async def _search_serper_for_item(item_info: dict, sess: aiohttp.ClientSession) -> list[dict]:
    query = item_info.get("search_query") or ""
    if not SERPER_API_KEY or len(query) < 3:
        return []
    hits: list[dict] = []
    try:
        async with sess.post(
            "https://google.serper.dev/shopping",
            json={"q": query, "gl": "us", "hl": "en"},
            headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
            timeout=aiohttp.ClientTimeout(total=18),
        ) as r:
            if r.status != 200:
                return []
            data = await r.json()
        for it in data.get("shopping") or []:
            title = clean_text(it.get("title") or "")
            price_raw = (it.get("price") or "").strip()
            link = (it.get("link") or "").strip()
            source = clean_text(it.get("source") or "")
            if not title or not price_raw or not link or not source:
                continue
            src_low = source.lower()
            if not any(ok in src_low for ok in CROSS_SEARCH_ALLOWED_SOURCES):
                continue
            resolved_url = resolve_serper_link(source, title, link)
            matched, is_exact = match_candidate_to_tracked_item(title, resolved_url, item_info)
            if not matched:
                continue
            m_p = re.search(r"\$\d+(?:\.\d{2})?", price_raw)
            if not m_p:
                continue
            p_str = m_p.group(0)
            p_usd = price_to_usd(p_str)
            if not _is_plausible_alt_price(p_usd, item_info.get("tracked_usd")):
                continue
            orig_str = None
            orig_raw = (it.get("originalPrice") or "").strip()
            if orig_raw:
                m_o = re.search(r"\$\d+(?:\.\d{2})?", orig_raw)
                if m_o:
                    ov = price_to_usd(m_o.group(0))
                    if ov and ov > p_usd:
                        orig_str = m_o.group(0)
            hits.append({
                "store": source,
                "title": title,
                "price": p_str,
                "price_usd": p_usd,
                "orig_price": orig_str,
                "discount_pct": None,
                "url": resolved_url,
                "image_url": (it.get("imageUrl") or "").strip() or None,
                "exact_sku": is_exact,
            })
    except Exception as e:
        logger.debug("Cross-search Serper error (%s): %s", query, e)
    return hits


async def search_tracked_item_alternatives(item: dict, use_serper: bool = True) -> list[dict]:
    """Search multiple US stores concurrently for the same model as a tracked item."""
    info = extract_tracked_model_info(item)
    if not info.get("search_query") or (not info.get("core_tokens") and not info.get("sku_compact")):
        return []

    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    try:
        tasks = [
            _search_posted_deals_for_item(info),
            _search_zappos_family_for_item("www.6pm.com", "6pm.com", info),
            _search_zappos_family_for_item("www.zappos.com", "Zappos.com", info),
            _search_ebay_for_item(info, sess),
            _search_rakuten_for_item(info, sess),
        ]
        if use_serper and SERPER_API_KEY:
            tasks.append(_search_serper_for_item(info, sess))
        batches = await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        if close_after:
            await sess.close()

    raw_alts: list[dict] = []
    for batch in batches:
        if isinstance(batch, Exception) or not batch:
            continue
        raw_alts.extend(batch)

    raw_alts.sort(key=lambda x: (x["price_usd"], 0 if x.get("exact_sku") else 1))

    merged: list[dict] = []
    seen_keys: set[str] = set()
    for alt in raw_alts:
        alt_url = (alt.get("url") or "").strip()
        title = alt.get("title") or ""
        store_k = _canonical_alt_store(alt.get("store"), alt_url)
        norm_u = normalize_url_for_dedup(alt_url)
        cand_sku = extract_item_sku(alt_url, title)
        canon_title = _canonical_alt_title(title)

        cand_keys: list[str] = []
        if norm_u and not _is_generic_search_url(alt_url):
            cand_keys.append(f"url:{norm_u}")
        if cand_sku:
            cand_keys.append(f"sku:{store_k}:{cand_sku.lower()}")
        if canon_title:
            cand_keys.append(f"prod:{store_k}:{canon_title}")
        else:
            cand_keys.append(f"title:{store_k}:{title.lower()[:50]}")

        if any(k in seen_keys for k in cand_keys):
            continue
        seen_keys.update(cand_keys)
        merged.append(alt)

    return merged


def format_cross_store_results(item: dict, info: dict, alts: list[dict]) -> tuple[str, InlineKeyboardMarkup]:
    query_label = info.get("search_query") or clean_text(item.get("title") or "Товар")
    tracked_usd = info.get("tracked_usd")
    tracked_price_str = item.get("last_price") or DEFAULT_PRICE_PLACEHOLDER
    sku_note = f" | SKU: <code>{esc(info['sku'])}</code>" if info.get("sku") else ""

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📌 Открыть мою ссылку", url=item["url"])],
            [InlineKeyboardButton(text="🔄 Искать ещё раз", callback_data=f"alt_{item['id']}")],
        ]
    )

    if not alts:
        text = (
            f"🔎 <b>Поиск по другим магазинам США:</b> {esc(query_label)}\n"
            f"📌 Твоя цена: <code>{esc(format_price_multi(tracked_price_str))}</code>{sku_note}\n\n"
            "Пока не нашёл подходящих предложений этой модели в других проверенных US-магазинах.\n"
            "<i>Я продолжу автоматически искать её в фоне и сразу напишу, если появится дешевле!</i>"
        )
        return text, kb

    cheaper = [a for a in alts if tracked_usd is not None and a["price_usd"] < tracked_usd - 0.99]
    lines = [
        f"🔎 <b>Поиск модели по магазинам США:</b> {esc(query_label)}",
        f"📌 Твоя цена: <code>{esc(format_price_multi(tracked_price_str))}</code>{sku_note}",
    ]
    if cheaper:
        lines.append(f"🔥 <b>Найдено дешевле: {len(cheaper)}</b> (показаны лучшие варианты, любые расцветки):\n")
    else:
        lines.append("ℹ️ Дешевле твоей текущей цены сейчас не найдено, вот лучшие цены по другим US-магазинам:\n")

    for idx, alt in enumerate(alts[:8], 1):
        p_multi = format_price_multi(alt["price"])
        orig_part = f" (было {esc(alt['orig_price'])})" if alt.get("orig_price") else ""
        badges: list[str] = []
        if alt.get("exact_sku"):
            badges.append("🎯 точный SKU")
        if tracked_usd and alt["price_usd"] < tracked_usd - 0.99:
            diff = tracked_usd - alt["price_usd"]
            pct = int(round(diff / tracked_usd * 100))
            badges.append(f"🔥 дешевле на ${diff:.2f} (-{pct}%)")
        badge_str = f" · {' · '.join(badges)}" if badges else ""
        lines.append(
            f"{idx}. <b>[{esc(alt['store'])}]</b> "
            f"<a href=\"{html.escape(alt['url'])}\">{esc(alt['title'][:85])}</a>\n"
            f"   💳 <code>{esc(p_multi)}</code>{orig_part}{badge_str}"
        )

    return "\n".join(lines), kb


async def run_tracked_cross_store_hunt():
    """Periodically hunt for cheaper offers of every tracked item across other US retailers."""
    await asyncio.sleep(180)
    while True:
        try:
            items = await get_cached_tracked_items()
            if items:
                logger.info("🎯 Авто-охота по другим US-магазинам для %d отслеживаемых товаров...", len(items))
                now = time.time()
                alerts_sent = 0
                for item in items:
                    item_id = item.get("id")
                    info = item.get("_model_info") or extract_tracked_model_info(item)
                    if not info.get("search_query"):
                        continue
                    allow_serper = bool(
                        SERPER_API_KEY
                        and item_id is not None
                        and (now - float(_LAST_SERPER_ITEM_TS.get(item_id, 0.0))) >= CROSS_SEARCH_SERPER_TTL
                    )
                    try:
                        alts = await search_tracked_item_alternatives(item, use_serper=allow_serper)
                        if allow_serper and item_id is not None:
                            _LAST_SERPER_ITEM_TS[item_id] = time.time()
                        tracked_usd = info.get("tracked_usd")
                        sent_for_item = 0
                        for alt in alts:
                            if sent_for_item >= 2:
                                break
                            if tracked_usd is not None and alt["price_usd"] >= tracked_usd - 0.99:
                                continue
                            if await send_tracked_alt_alert(item, info, alt):
                                sent_for_item += 1
                                alerts_sent += 1
                                await asyncio.sleep(1.5)
                    except Exception as e:
                        logger.warning("⚠️ Ошибка кросс-поиска для товара %s: %s", item_id, e)
                    await asyncio.sleep(2)
                if alerts_sent:
                    logger.info("🎯 Авто-охота по трекеру: отправлено %d уведомлений о более низких ценах", alerts_sent)
        except Exception as e:
            logger.error("⚠️ Ошибка цикла авто-охоты по трекеру: %s", e)
        await asyncio.sleep(CROSS_SEARCH_INTERVAL)


# --- Background Loops ---

async def check_personal_tracker():
    while True:
        try:
            res = await db_exec(lambda: supabase.table("tracked_items").select("*").execute())
            if res.data:
                logger.info("🔍 Проверка персонального трекера: %d товаров", len(res.data))
                for item in res.data:
                    try:
                        await evaluate_and_notify_item(item, notify_if_unchanged=False)
                    except Exception as e:
                        logger.warning("⚠️ Ошибка проверки товара %s: %s", item.get("id"), e)
                    await asyncio.sleep(1)
        except Exception as e:
            logger.error("⚠️ Ошибка персонального трекера: %s", e)
        await asyncio.sleep(TRACKER_INTERVAL)


def normalize_deal_title(title: str) -> str:
    """Strip prices, sizes, promo/shipping tails, and bracket tags to isolate the core product name."""
    t = clean_text(title).lower()
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", t)
    t = re.sub(r"[$£€]\s*\d+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?\s*[$£€]", " ", t)
    t = re.sub(r"\b\d{1,2}\s*%\s*(?:off|rabatt)?\b", " ", t)
    t = re.sub(r"\b(?:free shipping|free pickup|ohne cb|mit code|w/\s*code|plus shipping|fs on)\b.*$", " ", t)
    t = re.sub(r"\b(?:gr[oö][sß]e|size|sizes)\b[^|•,-]*", " ", t)
    t = re.sub(r"\b\d{2}(?:\.\d)?\s*[-–]\s*\d{2}(?:\.\d)?\b", " ", t)
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


PRODUCT_QUERY_KEYS: tuple[str, ...] = ("pid", "sku", "productid", "product_id", "itemid")


def normalize_url_for_dedup(url: str | None) -> str:
    if not url:
        return ""
    raw = url.strip()
    parsed = urlparse(raw)
    if parsed.query:
        qs_init = parse_qs(parsed.query, keep_blank_values=False)
        murl_vals = qs_init.get("murl")
        if murl_vals and murl_vals[0].strip().lower().startswith("http"):
            parsed = urlparse(murl_vals[0].strip())
    netloc = parsed.netloc.lower().removeprefix("www.")
    base = f"{netloc}{parsed.path.rstrip('/').lower()}"
    if parsed.query:
        qs = parse_qs(parsed.query, keep_blank_values=False)
        kept = []
        for k in PRODUCT_QUERY_KEYS:
            for qk, vals in qs.items():
                if qk.lower() == k and vals:
                    kept.append(f"{k}={vals[0].strip().lower()}")
                    break
        if kept:
            return f"{base}?{'&'.join(kept)}"
    return base


def _extract_numeric_price(price_str: str | int | float | None) -> float | None:
    amt, _ = parse_price_amount(price_str)
    if amt is not None and amt > 0:
        return round(amt, 2)
    return None


async def save_posted_deal(
    *,
    deal_id: str,
    title: str,
    brand: str,
    url: str,
    discount_pct: int | None = None,
    image_url: str | None = None,
    price: str | None = None,
    orig_price: str | None = None,
) -> int | None:
    """Save or refresh deal in posted_deals, supporting both TEXT and legacy NUMERIC price columns without losing image_url/orig_price."""
    now_iso = datetime.now(timezone.utc).isoformat()
    base_payload = {
        "deal_id": deal_id,
        "title": title,
        "brand": brand,
        "url": url,
        "discount_pct": discount_pct,
        "created_at": now_iso,
    }
    full_text = {
        **base_payload,
        "image_url": image_url,
        "price": price,
        "orig_price": orig_price,
    }
    full_num = {
        **base_payload,
        "image_url": image_url,
        "price": _extract_numeric_price(price),
        "orig_price": orig_price,
    }
    attempts = (
        full_text,
        full_num,
        base_payload,
        {"deal_id": deal_id, "title": title, "brand": brand, "url": url, "created_at": now_iso},
    )
    last_err: Exception | None = None
    for payload in attempts:
        try:
            ins = await db_exec(lambda p=payload: supabase.table("posted_deals").upsert(p, on_conflict="deal_id").execute())
            if ins.data:
                return ins.data[0].get("id")
            return None
        except Exception as e:
            last_err = e
    if last_err:
        logger.error("⚠️ Ошибка сохранения posted_deals: %s", last_err)
    return None


_SKU_NIKE_RE = re.compile(r"\b([A-Z]{2}\d{4}-\d{3})\b", re.IGNORECASE)
_SKU_ADIDAS_RE = re.compile(r"\b([A-Z]{2}\d{4})\b", re.IGNORECASE)
_SKU_PUMA_RE = re.compile(r"\b([34]\d{5}-\d{2}|[34]\d{7})\b")
_SKU_DESIGNER_RE = re.compile(r"\b(4F\d{4}[A-Z](?:-[A-Z0-9]{3})?|30[A-Z0-9]{8}|[A-Z]\d{8})\b", re.IGNORECASE)
_SKU_IGNORE_PREFIXES = ("SB", "US", "UK", "EU", "XL", "XS", "XX", "ID")
_DEDUP_BOILERPLATE_WORDS = {
    "mens", "men", "womens", "women", "wmns", "unisex", "shoes", "shoe", "sneakers", "sneaker",
    "casual", "athletic", "trainers", "trainer", "running", "lace", "up", "slip", "on", "low", "top",
    "black", "white", "grey", "gray", "blue", "brown", "beige", "purple", "pink", "red", "green", "tan",
    "size", "new", "with", "in", "the",
}


def _extract_product_skus(title: str = "", url: str = "") -> set[str]:
    """Extract unambiguous brand style codes/SKUs from title + URL path (ignoring Shoebacca SB#### batch tags)."""
    path_slug = ""
    if url:
        try:
            path_slug = urlparse(url.strip()).path.replace("/", " ").replace("_", " ")
        except Exception:
            path_slug = ""
    blob = f"{title or ''} {path_slug}"
    skus: set[str] = set()
    for m in _SKU_NIKE_RE.findall(blob):
        skus.add(m.upper())
    for m in _SKU_ADIDAS_RE.findall(blob):
        code = m.upper()
        if not code.startswith(_SKU_IGNORE_PREFIXES):
            skus.add(code)
    for m in _SKU_PUMA_RE.findall(blob):
        skus.add(m.replace("-", ""))
    for m in _SKU_DESIGNER_RE.findall(blob):
        skus.add(m.upper())
    return skus


def is_similar_product(title_a: str, title_b: str, url_a: str = "", url_b: str = "") -> bool:
    skus_a = _extract_product_skus(title_a, url_a)
    skus_b = _extract_product_skus(title_b, url_b)
    if skus_a and skus_b and (skus_a & skus_b):
        return True
    na = normalize_deal_title(title_a)
    nb = normalize_deal_title(title_b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if SequenceMatcher(None, na, nb).ratio() >= 0.78:
        return True
    toks_a = {w for w in na.split() if len(w) > 1}
    toks_b = {w for w in nb.split() if len(w) > 1}
    if len(toks_a) >= 3 and len(toks_b) >= 3:
        overlap = len(toks_a & toks_b) / max(len(toks_a), len(toks_b))
        if overlap >= 0.72:
            return True
    # Catch cross-store duplicates where eBay/marketplace appends "Mens Black Sneakers Casual Shoes <SKU>"
    core_a = {w for w in toks_a if w not in _DEDUP_BOILERPLATE_WORDS and not w.isdigit()}
    core_b = {w for w in toks_b if w not in _DEDUP_BOILERPLATE_WORDS and not w.isdigit()}
    if len(core_a) >= 4 and len(core_b) >= 4:
        min_len = min(len(core_a), len(core_b))
        if len(core_a & core_b) / min_len >= 0.85:
            return True
    return False


def is_price_drop(old_price_str: str | None, new_price_str: str | None) -> bool:
    """Return True if new_price is strictly lower than old_price in the same currency (by > 0.50)."""
    old_amt, old_cur = parse_price_amount(old_price_str)
    new_amt, new_cur = parse_price_amount(new_price_str)
    if old_amt is not None and new_amt is not None and old_cur == new_cur:
        return new_amt < (old_amt - 0.5)
    return False


async def is_deal_already_posted(deal_id: str, title: str, brand: str = "", target_link: str = "", new_price: str = "") -> tuple[bool, str | None]:
    """Return (is_duplicate, previous_price_if_dropped). Blocks same product for DEAL_DEDUP_DAYS (48h for [DEAD]) unless price dropped."""
    now_ts = time.time()
    for cache, mirror_set, key in (
        (RECENT_DEAL_CACHE, RECENT_DEAL_IDS_SET, deal_id),
        (RECENT_TITLE_CACHE, RECENT_TITLES_SET, title),
    ):
        if not key:
            continue
        cached = cache.get(key)
        if not cached:
            continue
        c_price, c_ts, c_dead = cached
        ttl = DEAD_DEAL_TTL_SECONDS if c_dead else (DEAL_DEDUP_DAYS * 86400)
        if (now_ts - c_ts) >= ttl:
            cache.pop(key, None)
            mirror_set.discard(key)
            continue
        if not is_price_drop(c_price, new_price):
            return True, None
    try:
        res_id = await db_exec(
            lambda: supabase.table("posted_deals").select("id,title,price,created_at").eq("deal_id", deal_id).limit(1).execute()
        )
        if res_id.data:
            row = res_id.data[0]
            row_title = str(row.get("title") or "")
            row_is_dead = row_title.startswith("[DEAD]")
            prev_price = format_db_price(row.get("price"))
            dt_created = _parse_iso_utc(row.get("created_at"))
            created_ts = dt_created.timestamp() if dt_created is not None else None
            age_sec = (datetime.now(timezone.utc) - dt_created).total_seconds() if dt_created is not None else None
            if row_is_dead:
                if age_sec is not None and age_sec < DEAD_DEAL_TTL_SECONDS:
                    remember_deal(deal_id, title, price=prev_price, is_dead=True, ts=created_ts)
                    return True, None
            elif age_sec is None or age_sec < DEAL_DEDUP_DAYS * 86400:
                if is_price_drop(prev_price, new_price):
                    return False, prev_price
                remember_deal(deal_id, title, price=prev_price, is_dead=False, ts=created_ts)
                return True, None

        since_iso = (datetime.now(timezone.utc) - timedelta(days=DEAL_DEDUP_DAYS)).isoformat()
        res_recent = await db_exec(
            lambda: supabase.table("posted_deals")
            .select("title,url,price")
            .eq("brand", brand)
            .gte("created_at", since_iso)
            .order("created_at", desc=True)
            .limit(150)
            .execute()
        )
        norm_target = normalize_url_for_dedup(target_link)
        for row in res_recent.data or []:
            row_title = str(row.get("title") or "")
            if row_title.startswith("[DEAD]"):
                continue
            same_url = bool(norm_target and row.get("url") and normalize_url_for_dedup(row["url"]) == norm_target)
            same_model = bool(row_title and is_similar_product(title, row_title, url_a=target_link, url_b=row.get("url") or ""))
            if same_url or same_model:
                prev_price = format_db_price(row.get("price"))
                if is_price_drop(prev_price, new_price):
                    return False, prev_price
                remember_deal(deal_id, title, price=prev_price)
                return True, None
    except Exception as e:
        logger.warning("⚠️ Ошибка проверки дубликата в БД: %s", e)
    return False, None


async def notify_matching_user_alerts(title: str, brand: str, post_text: str, image_url: str | None, kb: InlineKeyboardMarkup) -> None:
    try:
        res = await db_exec(lambda: supabase.table("user_alerts").select("user_id,keyword").execute())
    except Exception:
        return
    if not res.data:
        return

    haystack = f"{title} {brand}".lower()
    notified_users: set[int] = set()
    for row in res.data:
        uid = row["user_id"]
        kw = (row.get("keyword") or "").lower().strip()
        if not kw or uid in notified_users:
            continue
        if kw in haystack:
            notified_users.add(uid)
            alert_text = f"🔔 <b>Сработал твой алерт:</b> <code>{esc(kw)}</code>\n\n{post_text}"
            try:
                await send_photo_or_text(uid, alert_text, image_url=image_url, reply_markup=kb, disable_web_page_preview=False)
            except Exception as e:
                logger.debug("Alert DM error for %s: %s", uid, e)


async def notify_tracked_users_about_promo(brand: str, promo: dict) -> None:
    """When a new promo code for a brand appears today, alert users tracking items of that brand with exact discounted prices."""
    try:
        res = await db_exec(lambda: supabase.table("tracked_items").select("*").execute())
    except Exception:
        return
    if not res.data:
        return

    brand_lower = brand.strip().lower()
    by_user: dict[int, list[dict]] = {}
    for item in res.data:
        item_brand = (item.get("brand") or "").strip().lower()
        url_brand = (find_matched_brand(item.get("url")) or "").strip().lower()
        if item_brand == brand_lower or url_brand == brand_lower:
            by_user.setdefault(item["user_id"], []).append(item)

    code = promo["code"]
    disc_desc = ""
    if promo.get("pct"):
        disc_desc = f" (-{promo['pct']}%)"
    elif promo.get("fixed") and promo.get("fixed_cur"):
        sym = {"USD": "$", "GBP": "£", "EUR": "€"}.get(promo["fixed_cur"], "$")
        disc_desc = f" (-{sym}{promo['fixed']:.0f})"

    for uid, items in by_user.items():
        dedup_key = (uid, brand_lower, code)
        if dedup_key in NOTIFIED_PROMOS:
            continue
        NOTIFIED_PROMOS.add(dedup_key)

        lines = [
            f"🎟 <b>ПРОМОКОД СЕГОДНЯ НА {esc(brand.upper())}!</b>",
            f"Код: <code>{esc(code)}</code>{disc_desc}\n",
            "<b>Твои товары из списка с этим промокодом:</b>",
        ]
        for item in items[:10]:
            title = esc(item.get("title") or "Товар")
            url = item.get("url") or ""
            base_price = item.get("last_price") or DEFAULT_PRICE_PLACEHOLDER
            disc_price = apply_promo_to_price(base_price, promo)
            if disc_price:
                lines.append(f"• <a href=\"{html.escape(url)}\">{title}</a>: <code>{esc(base_price)}</code> ➡️ <b>{esc(disc_price)}</b>")
            else:
                lines.append(f"• <a href=\"{html.escape(url)}\">{title}</a>: <code>{esc(base_price)}</code>")
        try:
            await bot.send_message(uid, "\n".join(lines), disable_web_page_preview=True)
        except Exception as e:
            logger.debug("Promo DM error for %s: %s", uid, e)


def is_rss_entry_too_old(entry, max_age_days: int = MAX_RSS_AGE_DAYS) -> bool:
    """Return True if an RSS/Reddit entry's published/updated timestamp is older than max_age_days."""
    if max_age_days <= 0:
        return False
    ts_struct = getattr(entry, "published_parsed", None) or getattr(entry, "updated_parsed", None)
    if not ts_struct:
        return False
    try:
        pub_ts = calendar.timegm(ts_struct)
        return (time.time() - pub_ts) > (max_age_days * 86400)
    except Exception:
        return False


def _extract_slickdeals_merchant_domain(text: str) -> str | None:
    if not text:
        return None
    visible = re.sub(r"<[^>]+>", " ", text)
    visible = html.unescape(visible)
    for raw_dom in re.findall(r"\[([a-z0-9][a-z0-9.-]*\.[a-z]{2,})\]", visible[:900], re.IGNORECASE):
        dom = raw_dom.lower().strip(".")
        if dom.startswith("www."):
            dom = dom[4:]
        if dom in ("slickdeals.net", "slickdealscdn.com") or dom.endswith(".slickdeals.net"):
            continue
        return dom
    return None


async def process_entry(entry, flag: str):
    if is_rss_entry_too_old(entry):
        return
    title = clean_text(getattr(entry, "title", ""))
    main_link = getattr(entry, "link", "")
    summary = getattr(entry, "summary", "")
    content_html = ""
    if hasattr(entry, "content") and entry.content:
        content_html = entry.content[0].get("value", "") or ""
    full_summary = f"{summary}\n{content_html}".strip() if content_html else summary
    if not title or not main_link:
        return

    brand = find_matched_brand(title)
    if not brand:
        return

    raw_deal_id = str(getattr(entry, "id", "") or main_link)
    is_slickdeals = "slickdeals.net" in (main_link or "").lower()
    if is_slickdeals and "slickdeals" not in raw_deal_id.lower():
        deal_id = f"slickdeals:{raw_deal_id}"
    else:
        deal_id = raw_deal_id

    sd_thumb_score: int | None = None
    if is_slickdeals:
        m_thumb = re.search(r"Thumb\s+Score:\s*([+-]?\d+)", full_summary, re.IGNORECASE)
        if m_thumb:
            sd_thumb_score = int(m_thumb.group(1))
            if sd_thumb_score < 0:
                return

    target_link = extract_best_link(full_summary, main_link)

    if is_non_us_deal(title, target_link, full_summary) or is_non_us_deal(title, main_link):
        return
    merchant_dom = _extract_slickdeals_merchant_domain(full_summary) if is_slickdeals else None
    if merchant_dom and is_non_us_deal(title, f"https://{merchant_dom}/"):
        return

    discount_pct = extract_discount_pct(title, full_summary)
    fixed_disc, fixed_cur = extract_discount_fixed(title, full_summary)
    promo_code = extract_promo_code(title, full_summary)

    # Register RSS promo ONLY if the deal links directly to the brand's official store (never leak 3rd-party store codes)
    is_new_promo = False
    if promo_code and is_official_brand_url(brand, target_link):
        is_new_promo = register_store_promo(
            brand,
            promo_code,
            pct=discount_pct,
            fixed=fixed_disc,
            fixed_cur=fixed_cur,
            source="RSS",
        )

    price = extract_price(title, full_summary)
    already_posted, prev_price = await is_deal_already_posted(
        deal_id, title, brand=brand, target_link=target_link, new_price=price
    )
    if already_posted:
        return

    if is_new_promo and promo_code:
        promo_obj = ACTIVE_STORE_PROMOS.get(brand.strip().lower())
        if promo_obj:
            await notify_tracked_users_about_promo(brand, promo_obj)

    compare_pct = extract_discount_from_compare_price(title, full_summary, price)
    effective_discount = max([p for p in (discount_pct, compare_pct) if p is not None], default=None)
    image_url = extract_hd_image(entry, full_summary)

    link_host = urlparse(target_link).netloc.lower().replace("www.", "")
    rss_store = merchant_dom if (merchant_dom and (not link_host or "slickdeals" in link_host)) else (link_host or "RSS US")
    await notify_tracked_item_matches(
        title=title,
        brand=brand,
        price=price,
        url=target_link,
        store=rss_store,
        image_url=image_url,
        discount_pct=effective_discount,
    )

    resale = evaluate_resale_deal(
        title=title,
        brand=brand,
        price_str=price,
        discount_pct=effective_discount,
        flag=flag,
        url=target_link,
        store=rss_store,
        is_rss_deal=True,
    )
    if not resale["ok"]:
        return

    is_sitewide = (resale.get("reason") == "official_sitewide_sale")
    live_sizes: list[str] = []
    if "slickdeals.net" in (target_link or "").lower():
        live_status, live_price, page_html = "blocked", None, None
    else:
        live_status, live_price, page_html = await verify_url_live_http(target_link)
    if live_status == "dead":
        remember_deal(deal_id, title, price=None, is_dead=True)
        logger.info("⏭ Пропущен мёртвый/OOS RSS-лот: [%s] %s", brand, title[:60])
        return
    if live_status == "live":
        if page_html:
            og_img = extract_page_image(page_html, target_link)
            if og_img and not any(bw in og_img.lower() for bw in ["sale", "banner", "promo", "off"]):
                image_url = og_img
            if not is_sitewide:
                tl_low = target_link.lower()
                if "6pm.com" in tl_low or "zappos.com" in tl_low:
                    live_sizes, _ = extract_zappos_pdp_sizes(page_html, target_link)
                elif "nike.com" in tl_low:
                    try:
                        async with AsyncSession() as _ns:
                            live_sizes, _in_st = await fetch_nike_sizes(page_html, target_link, _ns)
                            if _in_st is False:
                                remember_deal(deal_id, title, price=None, is_dead=True)
                                return
                    except Exception:
                        pass
        if not is_sitewide and live_price and not promo_code and price != DEFAULT_PRICE_PLACEHOLDER:
            expected_usd = price_to_usd(price)
            if expected_usd and live_price > expected_usd * 1.25 and (live_price - expected_usd) > 2.0:
                live_price_str = f"${live_price:.2f}"
                re_eval = evaluate_resale_deal(
                    title=title,
                    brand=brand,
                    price_str=live_price_str,
                    discount_pct=effective_discount,
                    flag=flag,
                    sizes=live_sizes or None,
                    url=target_link,
                    store=rss_store,
                    is_rss_deal=True,
                )
                if not re_eval["ok"]:
                    remember_deal(deal_id, title, price=live_price_str)
                    logger.info("💸 Пропущен RSS-лот (цена выросла %s -> %s): %s", price, live_price_str, title[:60])
                    return
                price = live_price_str
                resale = re_eval
                if prev_price and not is_price_drop(prev_price, price):
                    prev_price = None
        if live_sizes:
            resale = evaluate_resale_deal(
                title=title,
                brand=brand,
                price_str=price,
                discount_pct=effective_discount,
                flag=flag,
                sizes=live_sizes,
                url=target_link,
                store=rss_store,
                is_rss_deal=True,
            )
            if not resale["ok"]:
                remember_deal(deal_id, title, price=price)
                logger.info("⏭ Пропущен RSS-лот по размерам (%s): %s", resale["reason"], title[:60])
                return

    eff_price_usd = price_to_usd(price)
    if promo_code and eff_price_usd and discount_pct and 5 <= discount_pct <= 70 and not extract_discount_from_compare_price(title, full_summary, price):
        pass  # RSS price usually already reflects promo code
    landed = resale.get("landed") or (estimate_ua_landed_cost(eff_price_usd, resale["category"], title) if eff_price_usd else None)
    ua_market = (
        None
        if is_sitewide
        else await lookup_ua_market_price(brand, title, target_link, landed_uah=landed["landed_uah"] if landed else None)
    )
    if ua_market and landed and ua_market.get("samples", 0) >= 2:
        prof_usd = float(ua_market.get("profit_usd") or 0)
        mult = float(ua_market.get("mult") or 0)
        if prof_usd < 8.0 and mult < 1.35:
            remember_deal(deal_id, title, price=price)
            logger.info("📉 Пропущен RSS-лот (слабая маржа в UA: +$%.0f, x%.2f): %s", prof_usd, mult, title[:60])
            return

    # Insert into DB first to get row_id for deep-link "➕ Отслеживать" button
    deal_row_id = await save_posted_deal(
        deal_id=deal_id,
        title=title,
        brand=brand,
        url=target_link,
        discount_pct=effective_discount,
        image_url=None if is_sitewide else image_url,
        price=None if is_sitewide else price,
    )

    price_with_multi = format_price_multi(price)
    rss_badges = list(resale.get("badges") or [])
    if PRICE_GLITCH_RE.search(f"{title} {full_summary}") and "🚨 ГЛЮК / СТЕК ПРОМО" not in rss_badges:
        rss_badges.insert(0, "🚨 ГЛЮК / СТЕК ПРОМО")
    if is_slickdeals and sd_thumb_score is not None and sd_thumb_score >= 10:
        rss_badges.append(f"👍 Slickdeals +{sd_thumb_score}")
    badges_line = f"{' • '.join(rss_badges)}\n" if rss_badges else ""
    score_tag = f" | ⭐ {resale['score']}/100" if resale.get("score") else ""
    disc_badge = f"🔥 <b>Скидка -{effective_discount}%</b>{score_tag}\n" if (effective_discount and effective_discount > 0) else (f"⚡ <b>Resale Score: {resale['score']}/100</b>\n" if resale.get("score") else "")
    drop_note = f"📉 <b>ЦЕНА СТАЛА ЕЩЁ НИЖЕ (было {esc(prev_price)})!</b>\n" if prev_price else ""
    source_line = ""
    if is_slickdeals:
        store_hint = f" • {esc(rss_store)}" if (rss_store and "slickdeals" not in rss_store and rss_store != "RSS US") else ""
        source_line = f"\n🔎 <b>Источник:</b> Slickdeals{store_hint}"
    promo_line = f"\n🎟 <b>Промокод:</b> <code>{esc(promo_code)}</code>" if promo_code else ""
    econ_block = format_resale_economics_block(eff_price_usd, resale["category"], title, resale_eval=resale, ua_market=ua_market)
    sizes_block = f"\n{format_sizes_block(live_sizes)}" if live_sizes else ""

    post_text = (
        f"{drop_note}"
        f"{badges_line}"
        f"{disc_badge}"
        f"<b>DROP SIGNAL | {brand_to_hashtag(brand)}</b>\n"
        f"{esc(flag)}{source_line}\n\n"
        f"<b>{esc(title)}</b>\n"
        f"💳 <b>Цена США:</b> {esc(price_with_multi)}"
        f"{promo_line}"
        f"{econ_block}"
        f"{sizes_block}"
    )

    first_row = [InlineKeyboardButton(text="🛒 Купить (1 клик)", url=target_link)]
    if BOT_USERNAME and deal_row_id and not is_sitewide:
        first_row.append(InlineKeyboardButton(text="➕ Отслеживать", url=f"https://t.me/{BOT_USERNAME}?start=track_{deal_row_id}"))
    buttons = [first_row]
    if not is_sitewide:
        ua_row = build_ua_check_buttons(brand, title, target_link)
        if ua_row:
            buttons.append(ua_row)
    if main_link != target_link:
        buttons.append([InlineKeyboardButton(text="🔗 Источник (обсуждение)", url=main_link)])
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)

    try:
        await send_photo_or_text(
            CHANNEL_ID,
            post_text,
            image_url=image_url,
            reply_markup=kb,
            disable_web_page_preview=False,
            disable_notification=is_quiet_hours(),
        )
        remember_deal(deal_id, title, price=price)
        logger.info("✅ Опубликован RSS-дроп (score=%d): [%s] %s", resale["score"], brand, title[:80])
        await notify_matching_user_alerts(title, brand, post_text, image_url, kb)
        await asyncio.sleep(3)
    except Exception as e:
        logger.error("⚠️ Ошибка публикации поста: %s", e)


class _SimpleFeedEntry(dict):
    """Lightweight feedparser-compatible entry wrapper for Reddit JSON fallback."""

    def __getattr__(self, name):
        return self.get(name)


def _parse_reddit_json_entries(raw_json: str) -> list:
    entries = []
    try:
        data = json.loads(raw_json)
        for child in ((data.get("data") or {}).get("children") or []):
            d = child.get("data") or {}
            title = (d.get("title") or "").strip()
            ext_url = (d.get("url") or "").strip()
            permalink = f"https://www.reddit.com{d.get('permalink') or ''}"
            if not title:
                continue
            created = d.get("created_utc")
            pub_struct = time.gmtime(float(created)) if created else None
            selftext = d.get("selftext") or ""
            summary = f'<a href="{html.escape(ext_url)}">{html.escape(ext_url)}</a> {html.escape(selftext[:800])}'
            thumb = (d.get("thumbnail") or "").strip()
            media_thumb = [{"url": thumb}] if thumb.startswith("http") else []
            entries.append(_SimpleFeedEntry(
                id=f"reddit:{d.get('id') or permalink}",
                title=title,
                link=permalink,
                summary=summary,
                published_parsed=pub_struct,
                media_thumbnail=media_thumb,
            ))
    except Exception:
        pass
    return entries


_SLICKDEALS_LOCK: asyncio.Lock | None = None
_SLICKDEALS_LAST_REQ_TS: float = 0.0
_SLICKDEALS_COOLDOWN_UNTIL: float = 0.0
_STANDARD_SD_CURSOR: int = 0


def _is_valid_rss_xml(text: str | None) -> bool:
    if not text:
        return False
    head = text[:500].lower()
    if "<html" in head or "<!doctype html" in head:
        return False
    return ("<item" in text) or ("<entry" in text) or ("<rss" in head) or ("<feed" in head)


async def fetch_feed(source: dict):
    global _SLICKDEALS_LOCK, _SLICKDEALS_LAST_REQ_TS, _SLICKDEALS_COOLDOWN_UNTIL
    url = source["url"]
    flag = source["flag"]
    raw_xml = ""
    is_reddit = "reddit.com/" in url.lower()
    is_slickdeals = "slickdeals.net" in url.lower()
    if is_slickdeals and time.time() < _SLICKDEALS_COOLDOWN_UNTIL:
        return [], flag

    last_status = 0
    try:
        async def _do_fetch() -> tuple[str, int, list | None]:
            nonlocal last_status
            local_xml = ""
            async with AsyncSession() as s:
                hdrs = {"User-Agent": "USADropRadar/3.0 (personal deal monitor)"} if is_reddit else None
                resp = await s.get(url, impersonate="chrome", headers=hdrs, timeout=15)
                last_status = resp.status_code
                if resp.status_code == 200 and _is_valid_rss_xml(resp.text):
                    local_xml = resp.text
                elif is_reddit:
                    # Try Reddit .json endpoint directly and via GAS proxy
                    json_url = re.sub(r"/\.rss/?$", "/new.json?limit=25", url)
                    try:
                        rj = await s.get(json_url, headers={"User-Agent": "USADropRadar/3.0 (personal deal monitor)"}, timeout=15)
                        if rj.status_code == 200 and rj.text.lstrip().startswith("{"):
                            return "", rj.status_code, _parse_reddit_json_entries(rj.text)
                    except Exception:
                        pass
                    if GAS_PROXY_URL and http_session:
                        for alt_u in (json_url, url):
                            try:
                                async with http_session.get(
                                    GAS_PROXY_URL,
                                    params={"url": alt_u, "raw": "1"},
                                    timeout=aiohttp.ClientTimeout(total=25),
                                ) as g_resp:
                                    if g_resp.status == 200:
                                        g_txt = await g_resp.text()
                                        if g_txt.lstrip().startswith("{"):
                                            parsed_r = _parse_reddit_json_entries(g_txt)
                                            if parsed_r:
                                                return "", 200, parsed_r
                                        elif _is_valid_rss_xml(g_txt):
                                            local_xml = g_txt
                                            break
                            except Exception:
                                pass
                elif (resp.status_code in (403, 429) or (resp.status_code == 200 and not _is_valid_rss_xml(resp.text))) and GAS_PROXY_URL and http_session:
                    async with http_session.get(
                        GAS_PROXY_URL,
                        params={"url": url, "raw": "1"},
                        timeout=aiohttp.ClientTimeout(total=25),
                    ) as g_resp:
                        if g_resp.status == 200:
                            g_txt = await g_resp.text()
                            if _is_valid_rss_xml(g_txt):
                                local_xml = g_txt
                else:
                    logger.debug("RSS %s вернул статус %d", url, resp.status_code)
            return local_xml, last_status, None

        if is_slickdeals:
            if _SLICKDEALS_LOCK is None:
                _SLICKDEALS_LOCK = asyncio.Lock()
            async with _SLICKDEALS_LOCK:
                if time.time() < _SLICKDEALS_COOLDOWN_UNTIL:
                    return [], flag
                wait_s = 2.0 - (time.time() - _SLICKDEALS_LAST_REQ_TS)
                if wait_s > 0:
                    await asyncio.sleep(wait_s)
                _SLICKDEALS_LAST_REQ_TS = time.time()
                raw_xml, last_status, reddit_entries = await _do_fetch()
        else:
            raw_xml, last_status, reddit_entries = await _do_fetch()

        if reddit_entries is not None:
            return reddit_entries, flag
        if is_slickdeals and not raw_xml and last_status in (403, 429):
            _SLICKDEALS_COOLDOWN_UNTIL = time.time() + SLICKDEALS_COOLDOWN_SEC
            logger.warning(
                "⚠️ Slickdeals RSS вернул %d (direct + fallback) — пауза %d мин (%s)",
                last_status,
                SLICKDEALS_COOLDOWN_SEC // 60,
                url,
            )
    except Exception as e:
        logger.debug("Ошибка загрузки RSS %s: %s", url, e)

    if not raw_xml:
        return [], flag
    try:
        feed = await asyncio.to_thread(feedparser.parse, raw_xml)
        return feed.entries, flag
    except Exception as e:
        logger.debug("Ошибка парсинга RSS %s: %s", url, e)
        return [], flag


async def scan_and_post(sources: list[dict]):
    sem = asyncio.Semaphore(6)

    async def _bounded_fetch(source: dict):
        async with sem:
            return await fetch_feed(source)

    results = await asyncio.gather(*[_bounded_fetch(source) for source in sources])
    for entries, flag in results:
        for entry in entries:
            await process_entry(entry, flag)


async def run_radar_standard():
    global _STANDARD_SD_CURSOR
    while True:
        try:
            sd_sources = [s for s in STANDARD_RSS_SOURCES if "slickdeals.net" in s["url"].lower()]
            other_sources = [s for s in STANDARD_RSS_SOURCES if "slickdeals.net" not in s["url"].lower()]
            batch_sd = (
                [
                    sd_sources[(_STANDARD_SD_CURSOR + i) % len(sd_sources)]
                    for i in range(min(SLICKDEALS_BATCH_SIZE, len(sd_sources)))
                ]
                if sd_sources
                else []
            )
            _STANDARD_SD_CURSOR = (_STANDARD_SD_CURSOR + len(batch_sd)) % max(1, len(sd_sources))
            await scan_and_post(batch_sd + other_sources)
        except Exception as e:
            logger.error("⚠️ Ошибка стандартного радара: %s", e)
        await asyncio.sleep(RADAR_STANDARD_INTERVAL)


async def run_fast_rss_radar():
    """High-velocity Slickdeals frontpage/popdeals & apparel/price-mistake RSS radar."""
    await asyncio.sleep(15)
    while True:
        try:
            await scan_and_post(FAST_RSS_SOURCES)
        except Exception as e:
            logger.error("⚠️ Ошибка быстрого RSS-радара: %s", e)
        await asyncio.sleep(FAST_RSS_INTERVAL)


NIKE_SALE_PAGES = [
    "https://www.nike.com/w/mens-sale-shoes-3yaepznik1zy7ok?sortBy=priceAsc",
    "https://www.nike.com/w/mens-sale-shoes-3yaepznik1zy7ok",
    "https://www.nike.com/w/womens-sale-shoes-3yaepz5e1x6zy7ok?sortBy=priceAsc",
    "https://www.nike.com/w/mens-sale-clothing-3yaepz6ymx6znik1?sortBy=priceAsc",
    "https://www.nike.com/w/womens-sale-clothing-3yaepz5e1x6z6ymx6?sortBy=priceAsc",
    "https://www.nike.com/w/sale-accessories-equipment-3yaepzawwpw?sortBy=priceAsc",
]
NIKE_FAST_SALE_PAGES = [
    "https://www.nike.com/w/mens-sale-shoes-3yaepznik1zy7ok?sortBy=newest",
    "https://www.nike.com/w/womens-sale-shoes-3yaepz5e1x6zy7ok?sortBy=newest",
]

# (store_name, id_prefix, base_url, collection_json_base_url, default_brand)
# STRICT FREE / LOW-THRESHOLD US SHIPPING ONLY (all $10-$16 paid-shipping boutiques removed!)
SHOPIFY_SALE_STORES: list[tuple[str, str, str, str, str | None]] = [
    # ShopSimon Official Brand Outlets ($0 FREE US shipping, 0% 403, live in-stock sizes!)
    ("ShopSimon • Calvin Klein", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-calvin-klein/products.json", "Calvin Klein"),
    ("ShopSimon • Nike", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-nike/products.json", "Nike"),
    ("ShopSimon • New Balance", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-new-balance/products.json", "New Balance"),
    ("ShopSimon • Adidas", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-adidas/products.json", "Adidas"),
    ("ShopSimon • Under Armour", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-under-armour/products.json", "Under Armour"),
    ("ShopSimon • On Running", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-on/products.json", "On Running"),
    ("ShopSimon • Hoka", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-hoka/products.json", "Hoka"),
    ("ShopSimon • Hugo Boss", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-hugo-boss/products.json", "Hugo Boss"),
    ("ShopSimon • The North Face", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-the-north-face/products.json", "The North Face"),
    ("ShopSimon • UGG", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-ugg/products.json", "UGG"),
    ("ShopSimon • Kate Spade", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-kate-spade/products.json", "Kate Spade"),
    ("ShopSimon • Marc Jacobs", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-marc-jacobs/products.json", "Marc Jacobs"),
    ("ShopSimon • Tommy Hilfiger", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-tommy-hilfiger/products.json", "Tommy Hilfiger"),
    ("ShopSimon • Crocs", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-crocs/products.json", "Crocs"),
    ("ShopSimon • Handbags", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/women-handbags/products.json", None),
    # Shoebacca.com ($0 FREE US shipping on every order, no minimum!)
    ("Shoebacca.com", "shoebacca", "https://www.shoebacca.com", "https://www.shoebacca.com/collections/clearance/products.json", None),
    ("Shoebacca.com", "shoebacca", "https://www.shoebacca.com", "https://www.shoebacca.com/collections/mens-shoes/products.json", None),
    ("Shoebacca.com", "shoebacca", "https://www.shoebacca.com", "https://www.shoebacca.com/collections/womens-shoes/products.json", None),
    ("Shoebacca.com", "shoebacca", "https://www.shoebacca.com", "https://www.shoebacca.com/collections/mens-apparel/products.json", None),
    ("Shoebacca.com", "shoebacca", "https://www.shoebacca.com", "https://www.shoebacca.com/collections/womens-apparel/products.json", None),
    ("Shoebacca.com", "shoebacca", "https://www.shoebacca.com", "https://www.shoebacca.com/collections/accessories/products.json", None),
    # Evo.com Outdoor/Streetwear Outlet ($0 US shipping $50+, 0% 403, live sizes!)
    ("Evo • Sale", "evo", "https://www.evo.com", "https://www.evo.com/collections/sale/products.json", None),
    ("Evo • The North Face", "evo", "https://www.evo.com", "https://www.evo.com/collections/the-north-face/products.json", "The North Face"),
    ("Evo • Salomon", "evo", "https://www.evo.com", "https://www.evo.com/collections/salomon/products.json", "Salomon"),
    ("Evo • Patagonia", "evo", "https://www.evo.com", "https://www.evo.com/collections/patagonia/products.json", "Patagonia"),
    ("Evo • Nike", "evo", "https://www.evo.com", "https://www.evo.com/collections/nike/products.json", "Nike"),
    ("Evo • Jackets", "evo", "https://www.evo.com", "https://www.evo.com/collections/jackets/products.json", None),
    # RelayGoods (last-resort ONLY: strict score >= 68, pure running auto-excluded, $7.95 US ship < $75 factored in!)
    ("RelayGoods", "relaygoods", "https://relaygoods.com", "https://relaygoods.com/collections/on-running-shoes/products.json", "On Running"),
    ("RelayGoods", "relaygoods", "https://relaygoods.com", "https://relaygoods.com/collections/mens-running-shoes/products.json", None),
]
# High-velocity $0-shipping core stores scanned every 10 minutes by run_fast_flash_radar()
FAST_SHOPIFY_STORES: list[tuple[str, str, str, str, str | None]] = [
    ("ShopSimon • Calvin Klein", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-calvin-klein/products.json", "Calvin Klein"),
    ("ShopSimon • Nike", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-nike/products.json", "Nike"),
    ("ShopSimon • New Balance", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-new-balance/products.json", "New Balance"),
    ("ShopSimon • Adidas", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-adidas/products.json", "Adidas"),
    ("ShopSimon • Under Armour", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-under-armour/products.json", "Under Armour"),
    ("ShopSimon • On Running", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-on/products.json", "On Running"),
    ("ShopSimon • Hugo Boss", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-hugo-boss/products.json", "Hugo Boss"),
    ("ShopSimon • The North Face", "shopsimon", "https://shop.simon.com", "https://shop.simon.com/collections/store-the-north-face/products.json", "The North Face"),
    ("Shoebacca.com", "shoebacca", "https://www.shoebacca.com", "https://www.shoebacca.com/collections/clearance/products.json", None),
    ("Evo • The North Face", "evo", "https://www.evo.com", "https://www.evo.com/collections/the-north-face/products.json", "The North Face"),
    ("Evo • Sale", "evo", "https://www.evo.com", "https://www.evo.com/collections/sale/products.json", None),
]
SHOPIFY_PAGE_CURSOR: dict[str, int] = {}

SIXPM_BRAND_SEARCHES = [
    "levis", "nike", "calvin klein", "new balance", "jordan", "adidas", "puma",
    "under armour", "asics", "on running", "mizuno", "hoka",
    "salomon", "armani exchange", "emporio armani", "lacoste", "hugo boss",
    "the north face", "ugg", "kate spade", "polo ralph lauren",
    "timberland", "columbia", "crocs",
    "tommy hilfiger", "converse",
]
FAST_SIXPM_BRANDS = [
    "levis", "nike", "calvin klein", "new balance", "adidas", "puma", "under armour",
    "asics", "on running", "mizuno", "lacoste", "hugo boss",
    "armani exchange",
]


async def scan_nike_sale(fast_only: bool = False) -> list[dict]:
    """Scan Nike US sale walls with Wall API pagination (3 pages/wall); fast_only=True checks page 1 newest shoes."""
    deals: list[dict] = []
    seen_urls: set[str] = set()
    now_ts = time.time()
    nike_promo = ACTIVE_STORE_PROMOS.get("nike")
    if nike_promo and (now_ts - float(nike_promo.get("ts") or 0)) >= PROMO_TTL_SECONDS:
        nike_promo = None
    promo_pct = int(nike_promo.get("pct") or 0) if (nike_promo and nike_promo.get("code")) else 0

    def _collect_groupings(groups: list) -> None:
        for g in groups or []:
            for p in g.get("products") or []:
                pr = p.get("prices") or {}
                cur = pr.get("currentPrice")
                init = pr.get("initialPrice")
                if not cur or float(cur) <= 1.0:
                    continue
                cur_val = float(cur)
                init_val = float(init) if init else 0.0
                eff_val = round(cur_val * (1.0 - promo_pct / 100.0), 2) if (5 <= promo_pct <= 70) else cur_val
                if init_val > eff_val:
                    eff_disc = int(round((init_val - eff_val) / init_val * 100))
                else:
                    eff_disc = int(pr.get("discountPercentage") or 0)
                if eff_disc < MIN_DISCOUNT_PCT and eff_val > 18.0:
                    continue
                pdp = (p.get("pdpUrl") or {}).get("url") or ""
                if not pdp or pdp in seen_urls:
                    continue
                seen_urls.add(pdp)
                copy = p.get("copy") or {}
                title = clean_text(f"{copy.get('title') or ''} {copy.get('subTitle') or ''}")
                if not title or STOP_WORDS_REGEX.search(title) or is_youth_or_kids_item(title=title, url=pdp):
                    continue
                if is_basketball_shoe(title=title, url=pdp):
                    continue
                cat_nk = detect_deal_category(title, url=pdp)
                if cat_nk != "footwear" and is_nba_fan_apparel(title=title, url=pdp):
                    continue
                if cat_nk == "footwear" and is_pure_running_shoe(title=title, url=pdp):
                    continue
                brand = "Jordan" if re.search(r"\b(?:jordan|jumpman)\b", title, re.I) else "Nike"
                imgs = p.get("colorwayImages") or p.get("images") or {}
                img_url = imgs.get("squarishURL") or imgs.get("portraitURL")
                deals.append({
                    "deal_id": f"direct:nike:{pdp}",
                    "store": "Nike.com",
                    "brand": brand,
                    "title": title,
                    "price": f"${cur_val:.2f}" if (cur_val % 1) else f"${int(cur_val)}",
                    "orig_price": f"${init_val:.0f}" if init_val > cur_val else None,
                    "discount_pct": eff_disc,
                    "promo": nike_promo if promo_pct else None,
                    "url": pdp,
                    "image_url": img_url,
                    "sizes": [],
                    "is_fresh_drop": fast_only,
                })

    try:
        target_pages = NIKE_FAST_SALE_PAGES if fast_only else NIKE_SALE_PAGES
        async with AsyncSession() as s:
            for page_url in target_pages:
                try:
                    r = await s.get(page_url, impersonate="chrome", timeout=15)
                    if r.status_code != 200:
                        continue
                    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
                    if not m:
                        continue
                    data = json.loads(m.group(1))
                    wall = data.get("props", {}).get("pageProps", {}).get("initialState", {}).get("Wall", {})
                    _collect_groupings(wall.get("productGroupings") or [])

                    # Paginate 2 extra pages via Nike Product Wall API (24 * 3 = 72 products per wall); fast_only checks newest page 1 only
                    next_rel = (wall.get("pageData") or {}).get("next") or ""
                    for _pg in range(0 if fast_only else 2):
                        if not next_rel:
                            break
                        api_url = next_rel if next_rel.startswith("http") else f"https://api.nike.com{next_rel}"
                        try:
                            ar = await s.get(
                                api_url,
                                impersonate="chrome",
                                headers={
                                    "nike-api-caller-id": "nike:dotcom:browse:wall.client:2.0",
                                    "Referer": "https://www.nike.com/",
                                },
                                timeout=12,
                            )
                            if ar.status_code != 200:
                                break
                            adata = ar.json()
                            _collect_groupings(adata.get("productGroupings") or [])
                            next_rel = (adata.get("pages") or {}).get("next") or ""
                        except Exception:
                            break
                        await asyncio.sleep(0.5)
                except Exception as e:
                    logger.debug("Nike sale scan error (%s): %s", page_url, e)
                await asyncio.sleep(0.8)
    except Exception as e:
        logger.warning("⚠️ Ошибка прямого сканера Nike: %s", e)
    return deals


RELAYGOODS_SIZE_SUFFIX_RE = re.compile(
    r",\s*(\d{1,2}(?:\.5)?(?:\s*(?:2E|4E|AA|2A|[DMBEW]))?(?:\s*(?:Medium|Standard|Regular|Extra\s*Wide|Wide|Narrow))?)\s*$",
    re.IGNORECASE,
)


def _shopify_size_and_color(product: dict, avail_vars: list[dict]) -> tuple[list[str], str]:
    """Extract clean Size list and Color text from a Shopify product using its `options` metadata."""
    opts = product.get("options") or []
    size_idx: int | None = None
    color_idx: int | None = None
    for idx, opt in enumerate(opts[:3]):
        oname = str(opt.get("name") or "").strip().lower()
        if any(k in oname for k in ("size", "shoe", "waist", "length", "dimension")):
            if size_idx is None:
                size_idx = idx
        elif any(k in oname for k in ("color", "colour", "style", "finish")):
            if color_idx is None:
                color_idx = idx

    if size_idx is None:
        size_idx = 0
    opt_key = f"option{size_idx + 1}"
    col_key = f"option{color_idx + 1}" if color_idx is not None else None

    sizes: list[str] = []
    colors: list[str] = []
    for v in avail_vars:
        raw_sz = str(v.get(opt_key) or v.get("option1") or v.get("title") or "").strip()
        if raw_sz and raw_sz.lower() not in ("default title", "title"):
            # Skip obvious color strings if size_idx fell back to 0 on a color-only bag
            if not (color_idx == 0 and size_idx == 0):
                sizes.append(raw_sz)
        if col_key:
            c_val = str(v.get(col_key) or "").strip()
            if c_val and c_val.lower() not in ("default title", "title"):
                colors.append(c_val)
    return _dedupe_preserve_order(sizes), " ".join(_dedupe_preserve_order(colors)[:2])


async def scan_shopify_stores_sale(
    stores_subset: list[tuple[str, str, str, str, str | None]] | None = None,
    limit_per_store: int = 250,
    use_cursor: bool = True,
    fresh_tag: bool = False,
) -> list[dict]:
    """Scan $0-shipping ShopSimon Official Brand Outlets & Shoebacca (+ RelayGoods last-resort)."""
    deals: list[dict] = []
    seen_keys: set[str] = set()
    target_stores = stores_subset if stores_subset is not None else SHOPIFY_SALE_STORES
    try:
        async with AsyncSession() as s:
            for store_name, id_prefix, base_url, col_base, default_brand in target_stores:
                page_num = SHOPIFY_PAGE_CURSOR.get(col_base, 1) if use_cursor else 1
                sep = "&" if "?" in col_base else "?"
                col_url = f"{col_base}{sep}limit={limit_per_store}&page={page_num}"
                try:
                    r = await s.get(col_url, impersonate="chrome", timeout=15)
                    if r.status_code != 200:
                        if use_cursor:
                            SHOPIFY_PAGE_CURSOR[col_base] = 1
                        continue
                    prods = r.json().get("products") or []
                    if not prods and use_cursor and page_num > 1:
                        SHOPIFY_PAGE_CURSOR[col_base] = 1
                        r = await s.get(f"{col_base}{sep}limit={limit_per_store}&page=1", impersonate="chrome", timeout=15)
                        if r.status_code == 200:
                            prods = r.json().get("products") or []
                    if use_cursor:
                        if len(prods) >= 240 and page_num < 4:
                            SHOPIFY_PAGE_CURSOR[col_base] = page_num + 1
                        else:
                            SHOPIFY_PAGE_CURSOR[col_base] = 1

                    for p in prods:
                        handle = p.get("handle")
                        dedup_key = f"{id_prefix}:{handle}"
                        if not handle or dedup_key in seen_keys:
                            continue
                        vendor = clean_text(p.get("vendor") or "")
                        raw_title = clean_text(p.get("title") or "")
                        prod_type = clean_text(p.get("product_type") or "")
                        raw_tags = p.get("tags") or []
                        tags_str = clean_text(" ".join(raw_tags) if isinstance(raw_tags, list) else str(raw_tags))
                        prod_url = f"{base_url}/products/{handle}"
                        # Normalize RelayGoods vendor "On" -> "On Running"
                        if vendor.strip().lower() == "on":
                            vendor = "On Running"
                        # Skip numeric/merchant-code vendors (ShopSimon '2000'/'R2808')
                        vendor_is_code = bool(re.fullmatch(r"(?:[A-Z]?\d{3,6}|VPID-\d+)", vendor, re.I))
                        if vendor and not vendor_is_code and vendor.lower() not in raw_title.lower():
                            full_title = f"{vendor} {raw_title}".strip()
                        elif default_brand and default_brand.lower() not in raw_title.lower():
                            full_title = f"{default_brand} {raw_title}".strip()
                        else:
                            full_title = raw_title
                        if not full_title or STOP_WORDS_REGEX.search(f"{full_title} {prod_type}"):
                            continue
                        brand = find_matched_brand(full_title) or default_brand
                        if not brand:
                            continue
                        if RESALE_STRICT_MODE and brand in RESALE_EXCLUDED_BRANDS:
                            continue

                        avail_vars = [v for v in (p.get("variants") or []) if v.get("available")]
                        if not avail_vars:
                            continue

                        # Find lowest-price available discounted variant
                        best_cur = None
                        best_cmp = None
                        best_disc = 0
                        for v in avail_vars:
                            try:
                                v_cur = float(v.get("price") or 0)
                                v_cmp = float(v.get("compare_at_price") or 0)
                            except (ValueError, TypeError):
                                continue
                            if v_cur <= 1.0 or v_cmp <= v_cur:
                                continue
                            v_disc = int(round((v_cmp - v_cur) / v_cmp * 100))
                            if best_cur is None or v_cur < best_cur or (v_cur == best_cur and v_disc > best_disc):
                                best_cur, best_cmp, best_disc = v_cur, v_cmp, v_disc

                        if best_cur is None or best_cmp is None or best_disc < MIN_DISCOUNT_PCT:
                            continue

                        sizes, color_txt = _shopify_size_and_color(p, avail_vars)
                        if id_prefix == "relaygoods" and not sizes:
                            m_rg_sz = RELAYGOODS_SIZE_SUFFIX_RE.search(raw_title)
                            if m_rg_sz:
                                sizes = [m_rg_sz.group(1).strip().upper()]

                        title_with_color = full_title
                        if color_txt and color_txt.lower() not in full_title.lower() and len(full_title) < 105:
                            title_with_color = f"{full_title} ({color_txt})"

                        cat = detect_deal_category(title_with_color, url=prod_url, product_type=prod_type)
                        # Block ALL youth/teen items across title, URL, Shopify tags & variant sizes!
                        if is_youth_or_kids_item(title=title_with_color, url=prod_url, sizes=sizes, extra_text=f"{prod_type} {tags_str}", category=cat):
                            continue
                        # Block basketball shoes/slides, NBA fan merch & pure road/marathon running shoes
                        if is_basketball_shoe(title=title_with_color, url=prod_url, product_type=prod_type):
                            continue
                        if cat != "footwear" and is_nba_fan_apparel(title=title_with_color, url=prod_url):
                            continue
                        if cat == "footwear" and is_pure_running_shoe(title=title_with_color, url=prod_url, product_type=prod_type):
                            continue

                        sz_info = analyze_resale_sizes(sizes, title=title_with_color, category=cat)
                        if sz_info.get("dead_size_only"):
                            continue
                        if len(avail_vars) < 2 and id_prefix != "relaygoods" and cat not in ("bags", "wallets", "caps_hats") and not sz_info.get("no_size_risk"):
                            if not (sz_info.get("big_sizes") or best_disc >= 55):
                                continue

                        # Filter fashion dress shoes on ShopSimon just like on Zappos/6pm
                        if brand in ZAPPOS_NO_DRESS_SHOE_BRANDS and cat == "footwear":
                            if not ATHLETIC_SHOE_HINT_RE.search(f"{title_with_color} {prod_type}"):
                                continue

                        seen_keys.add(dedup_key)
                        imgs = p.get("images") or []
                        img_url = imgs[0].get("src") if imgs and isinstance(imgs[0], dict) else None
                        is_fresh = False
                        pub_raw = (p.get("published_at") or p.get("created_at") or "").strip()
                        if pub_raw:
                            try:
                                pub_dt = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
                                if pub_dt.tzinfo is None:
                                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                                if (datetime.now(timezone.utc) - pub_dt).total_seconds() <= 1800:
                                    is_fresh = True
                            except ValueError:
                                pass
                        deals.append({
                            "deal_id": f"direct:{dedup_key}",
                            "store": store_name,
                            "brand": brand,
                            "title": title_with_color[:140],
                            "price": f"${best_cur:.2f}",
                            "orig_price": f"${best_cmp:.2f}",
                            "discount_pct": best_disc,
                            "url": prod_url,
                            "image_url": img_url,
                            "sizes": sizes,
                            "product_type": prod_type,
                            "verified_live": True,  # Shopify JSON live inventory already verified!
                            "is_fresh_drop": fresh_tag or is_fresh,
                            "last_resort": (id_prefix == "relaygoods"),
                        })
                except Exception as e:
                    logger.debug("Shopify scan error (%s): %s", store_name, e)
                await asyncio.sleep(0.35)
    except Exception as e:
        logger.warning("⚠️ Ошибка прямого сканера Shopify-магазинов: %s", e)
    return deals


RUNNINGWAREHOUSE_CLEARANCE_URLS: list[tuple[str, str]] = [
    ("Men's", "https://www.runningwarehouse.com/catpage-MRSCLEAR.html"),
    ("Women's", "https://www.runningwarehouse.com/catpage-WRSCLEAR.html"),
]
RW_CLEARANCE_CARD_RE = re.compile(
    r'data-code="([A-Z0-9_-]+)".*?class="cattable-wrap-cell-info"\s+href="\s*(https?://[^"\s]+)\s*".*?'
    r'cattable-wrap-cell-info-name">([^<]+)</div>\s*<div class="cattable-wrap-cell-info-sub">([^<]*)</div>.*?'
    r'is-sale">\s*\$\s*<span>(\d+(?:\.\d+)?)</span>.*?is-crossout">\s*\$(\d+(?:\.\d+)?)\s*</span>',
    re.S | re.I,
)


def parse_runningwarehouse_clearance_html(page_html: str, gender_prefix: str = "Men's") -> list[dict]:
    """Parse RunningWarehouse open clearance HTML (775+ men's & 775+ women's ASICS/Mizuno/On/NB/Hoka/Nike/Adidas)."""
    deals: list[dict] = []
    seen_codes: set[str] = set()
    if not page_html:
        return deals
    for m in RW_CLEARANCE_CARD_RE.finditer(page_html):
        code, href, raw_name, raw_sub, sale_s, orig_s = m.groups()
        code = code.strip()
        if not code or code in seen_codes:
            continue
        name = clean_text(html.unescape(raw_name))
        sub = clean_text(html.unescape(raw_sub))
        if not name:
            continue
        full_title = f"{name} {sub}".strip() if sub else name
        if gender_prefix and not re.search(r"\b(?:men'?s?|women'?s?|wmns|unisex)\b", full_title, re.I):
            full_title = f"{gender_prefix} {full_title}"
        if STOP_WORDS_REGEX.search(full_title):
            continue
        brand = find_matched_brand(full_title)
        if not brand and re.match(r"^on\s+", name, re.I):
            brand = "On Running"
        if not brand:
            continue
        if RESALE_STRICT_MODE and brand in RESALE_EXCLUDED_BRANDS:
            continue
        try:
            sale_val = float(sale_s)
            orig_val = float(orig_s)
        except ValueError:
            continue
        if sale_val <= 1.0 or orig_val <= sale_val or sale_val > RESALE_CUSTOMS_MAX_USD:
            continue
        disc = int(round((orig_val - sale_val) / orig_val * 100))
        if disc < MIN_DISCOUNT_PCT:
            continue
        seen_codes.add(code)
        deals.append({
            "deal_id": f"direct:runningwarehouse:{code}",
            "store": "RunningWarehouse",
            "brand": brand,
            "title": full_title[:140],
            "price": f"${sale_val:.2f}",
            "orig_price": f"${orig_val:.2f}",
            "discount_pct": disc,
            "url": href.strip(),
            "image_url": f"https://img.runningwarehouse.com/watermark/rs.php?path={code}-1.jpg&nw=678",
            "sizes": [],
            "product_type": "shoes",
        })
    return deals


async def scan_runningwarehouse_clearance() -> list[dict]:
    """Scan RunningWarehouse Men's & Women's Clearance catalogs (0% 403, ASICS/Mizuno/On/NB/Hoka/Nike/Adidas)."""
    deals: list[dict] = []
    seen_ids: set[str] = set()
    try:
        async with AsyncSession() as s:
            for gender_prefix, url in RUNNINGWAREHOUSE_CLEARANCE_URLS:
                try:
                    r = await s.get(url, impersonate="chrome", timeout=20)
                    if r.status_code != 200:
                        continue
                    for d in parse_runningwarehouse_clearance_html(r.text, gender_prefix=gender_prefix):
                        if d["deal_id"] not in seen_ids:
                            seen_ids.add(d["deal_id"])
                            deals.append(d)
                except Exception as e:
                    logger.debug("RunningWarehouse scan error (%s): %s", url, e)
                await asyncio.sleep(0.5)
    except Exception as e:
        logger.warning("⚠️ Ошибка сканера RunningWarehouse: %s", e)
    return deals


ZAPPOS_NO_DRESS_SHOE_BRANDS = {
    "Calvin Klein", "Tommy Hilfiger", "Guess", "Michael Kors", "Coach", "Kate Spade",
    "Marc Jacobs", "Karl Lagerfeld", "DKNY", "Hugo Boss", "Levi's", "Polo Ralph Lauren",
    "Armani Exchange", "Emporio Armani", "Lacoste",
    "Zara", "Mango", "Massimo Dutti", "H&M", "Gap", "Old Navy",
}
ATHLETIC_SHOE_HINT_RE = re.compile(
    r"\b(?:sneaker|sneakers|runner|runners|running|trainer|trainers|athletic|jogger|clog|clogs|boot|boots)\b",
    re.IGNORECASE,
)


async def scan_zappos_family_sale(
    base_host: str,
    store_name: str,
    id_prefix: str,
    sort_mode: str = "percentOff/desc/",
    terms_override: list[str] | None = None,
    fresh_tag: bool = False,
) -> list[dict]:
    """Scan 6pm.com or zappos.com (identical __INITIAL_STATE__.products.list format) by discount or newest arrivals."""
    deals: list[dict] = []
    seen_urls: set[str] = set()
    search_terms = terms_override if terms_override is not None else SIXPM_BRAND_SEARCHES
    try:
        async with AsyncSession() as s:
            for term in search_terms:
                search_url = f"https://{base_host}/search?term={term.replace(' ', '+')}&s={sort_mode}"
                try:
                    r = await s.get(search_url, impersonate="chrome", timeout=15)
                    if r.status_code != 200:
                        continue
                    m = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});?\s*</script>", r.text, re.S)
                    if not m:
                        continue
                    d = json.loads(m.group(1))
                    items = (d.get("products") or {}).get("list") or []
                    # Sort returned items by actual percentOff desc so highest-margin drops surface first
                    def _item_pct(x: dict) -> int:
                        raw = str(x.get("percentOff") or "").replace("%", "").strip()
                        return int(raw) if raw.isdigit() else 0
                    items = sorted(items, key=_item_pct, reverse=True)
                    min_disc_req = MIN_DISCOUNT_PCT if fresh_tag else max(MIN_DISCOUNT_PCT, 40)
                    for it in items:
                        disc = _item_pct(it)
                        if disc < min_disc_req:
                            break
                        b_name = clean_text(it.get("brandName") or "")
                        p_name = clean_text(it.get("productName") or "")
                        full_title = f"{b_name} {p_name}".strip()
                        rel_url = it.get("productUrl") or ""
                        url_slug_text = rel_url.replace("-", " ").replace("/", " ")
                        if STOP_WORDS_REGEX.search(full_title) or STOP_WORDS_REGEX.search(url_slug_text):
                            continue
                        brand = find_matched_brand(full_title)
                        if not brand:
                            continue
                        if RESALE_STRICT_MODE and brand in RESALE_EXCLUDED_BRANDS:
                            continue
                        # Fashion brands on Zappos/6pm list dress shoes/heels/loafers under bare model names (e.g. "Obexx", "Ginelly")
                        prod_type = (it.get("productType") or "").strip().lower()
                        full_url = f"https://{base_host}{rel_url}" if rel_url.startswith("/") else rel_url
                        if is_youth_or_kids_item(title=full_title, url=full_url, extra_text=prod_type):
                            continue
                        if is_basketball_shoe(title=full_title, url=full_url, product_type=prod_type):
                            continue
                        cat_zp = detect_deal_category(full_title, url=full_url, product_type=prod_type)
                        if prod_type != "shoes" and cat_zp != "footwear" and is_nba_fan_apparel(title=full_title, url=full_url):
                            continue
                        if (prod_type == "shoes" or cat_zp == "footwear") and is_pure_running_shoe(
                            title=full_title, url=full_url, product_type=prod_type
                        ):
                            continue
                        if prod_type == "shoes" and brand in ZAPPOS_NO_DRESS_SHOE_BRANDS:
                            if not ATHLETIC_SHOE_HINT_RE.search(f"{full_title} {url_slug_text}"):
                                continue
                        price_str = clean_text(it.get("price") or "")
                        orig_str = clean_text(it.get("originalPrice") or "")
                        if not rel_url or not price_str:
                            continue
                        if full_url in seen_urls:
                            continue
                        seen_urls.add(full_url)
                        img_url = it.get("thumbnailImageUrl")
                        if not img_url and it.get("imageId"):
                            img_url = f"https://m.media-amazon.com/images/I/{it['imageId']}._AC_SR736,920_.jpg"
                        deals.append({
                            "deal_id": f"direct:{id_prefix}:{rel_url}",
                            "store": store_name,
                            "brand": brand,
                            "title": full_title,
                            "price": price_str,
                            "orig_price": orig_str or None,
                            "discount_pct": disc,
                            "url": full_url,
                            "image_url": img_url,
                            "sizes": [],
                            "product_type": prod_type,
                            "is_fresh_drop": fresh_tag,
                        })
                except Exception as e:
                    logger.debug("%s scan error (%s): %s", store_name, term, e)
                await asyncio.sleep(0.5 if fresh_tag else 0.8)
    except Exception as e:
        logger.warning("⚠️ Ошибка прямого сканера %s: %s", store_name, e)
    return deals


async def publish_direct_deal(deal: dict) -> bool:
    brand = deal["brand"]
    title = deal["title"]
    price = deal["price"]
    disc = deal.get("discount_pct") or None
    target_link = deal["url"]
    deal_id = deal["deal_id"]
    flag = f"🇺🇸 [США / US] • {deal['store']}"
    sizes = list(deal.get("sizes") or [])
    prod_type = deal.get("product_type") or ""

    if STOP_WORDS_REGEX.search(title) or is_non_us_deal(title, target_link):
        return False

    # Resolve active store/brand promo BEFORE evaluating Resale Sniper score
    eval_price_str, eval_disc, active_p = _resolve_direct_deal_effective_price(deal, price, disc)
    resale = evaluate_resale_deal(
        title=title,
        brand=brand,
        price_str=eval_price_str,
        orig_price_str=deal.get("orig_price"),
        discount_pct=eval_disc,
        flag=flag,
        sizes=sizes,
        url=target_link,
        store=deal["store"],
        product_type=prod_type,
        last_resort=bool(deal.get("last_resort")),
    )
    if not resale["ok"]:
        return False

    already_posted, prev_price = await is_deal_already_posted(
        deal_id, title, brand=brand, target_link=target_link, new_price=eval_price_str
    )
    if already_posted:
        return False

    image_url = deal.get("image_url")
    if not deal.get("verified_live") and not deal.get("is_search_link"):
        live_status, live_price, page_html = await verify_url_live_http(target_link)
        if live_status == "dead":
            remember_deal(deal_id, title, price=None, is_dead=True)
            try:
                now_iso = datetime.now(timezone.utc).isoformat()
                await db_exec(
                    lambda: supabase.table("posted_deals").upsert({
                        "deal_id": deal_id,
                        "title": f"[DEAD] {title[:120]}",
                        "brand": brand,
                        "created_at": now_iso,
                    }, on_conflict="deal_id").execute()
                )
            except Exception:
                pass
            logger.info("⏭ Пропущен мёртвый/OOS лот [%s]: %s", deal["store"], title[:60])
            return False
        if live_status == "blocked" and deal.get("feed_note") == "rakuten":
            expected_usd = price_to_usd(price) or 99.0
            if (disc or 0) >= 70 or expected_usd <= 10.0 or len(sizes) <= 1:
                logger.info("⏭ Пропущен непроверенный подозрительный Rakuten-лот [%s]: %s (%s, -%s%%)", deal["store"], title[:55], price, disc or "?")
                return False
        if live_status == "blocked" and "nordstromrack.com" in target_link.lower():
            # Nordstrom Rack PDPs serve an F5 Shape JS challenge to HTTP clients; only allow direct scanner items
            # that passed strict SSR uniform-price + Fulfillment Center stock + freshness checks.
            if int(deal.get("nr_ship_qty") or 0) < 5 or int(deal.get("nr_sku_count") or 0) < 2:
                logger.info(
                    "⏭ Пропущен непроверенный Nordstrom Rack лот [%s]: %s (%s)",
                    deal["store"], title[:55], price,
                )
                return False
        if live_status == "live":
            if not image_url and page_html:
                image_url = extract_page_image(page_html, target_link)

            # Extract real in-stock sizes on 6pm / Zappos / RunningWarehouse / Nike from already-fetched PDP HTML!
            tl_low = target_link.lower()
            if page_html and not sizes:
                if "6pm.com" in tl_low or "zappos.com" in tl_low:
                    zp_sizes, zp_live_p = extract_zappos_pdp_sizes(page_html, target_link)
                    if zp_sizes:
                        sizes = zp_sizes
                    if zp_live_p and not live_price:
                        live_price = zp_live_p
                elif "runningwarehouse.com" in tl_low:
                    rw_sizes = extract_runningwarehouse_pdp_sizes(page_html)
                    if rw_sizes:
                        sizes = rw_sizes
                elif "nike.com" in tl_low:
                    try:
                        async with AsyncSession() as _ns:
                            nk_sizes, nk_in_stock = await fetch_nike_sizes(page_html, target_link, _ns)
                            if nk_in_stock is False:
                                remember_deal(deal_id, title, price=None, is_dead=True)
                                logger.info("⏭ Пропущен Nike OOS: %s", title[:60])
                                return False
                            if nk_sizes:
                                sizes = nk_sizes
                    except Exception:
                        pass

            if live_price:
                expected_usd = price_to_usd(price)
                if expected_usd and live_price > expected_usd * 1.10 and (live_price - expected_usd) > 1.0:
                    price = f"${live_price:.2f}"
                    orig_usd = price_to_usd(deal.get("orig_price"))
                    disc = int(round((orig_usd - live_price) / orig_usd * 100)) if (orig_usd and orig_usd > live_price) else 0

            # Re-evaluate Resale Sniper score with real live price & real in-stock sizes!
            eval_price_str, eval_disc, active_p = _resolve_direct_deal_effective_price(deal, price, disc)
            if prev_price and not is_price_drop(prev_price, eval_price_str):
                prev_price = None
            resale = evaluate_resale_deal(
                title=title,
                brand=brand,
                price_str=eval_price_str,
                orig_price_str=deal.get("orig_price"),
                discount_pct=eval_disc,
                flag=flag,
                sizes=sizes,
                url=target_link,
                store=deal["store"],
                product_type=prod_type,
                last_resort=bool(deal.get("last_resort")),
            )
            if not resale["ok"]:
                remember_deal(deal_id, title, price=eval_price_str)
                logger.info(
                    "⏭ Пропущен после live-проверки [%s] (%s, цена %s, размеров %d): %s",
                    deal["store"], resale["reason"], eval_price_str, len(sizes), title[:55],
                )
                return False

    # Automatic UA market price check (Serper gl=ua, cached 24h, daily budget cap) + smart profit gate
    eff_usd = price_to_usd(eval_price_str)
    landed = resale.get("landed") or (estimate_ua_landed_cost(eff_usd, resale["category"], title) if eff_usd else None)
    ua_market = await lookup_ua_market_price(brand, title, target_link, landed_uah=landed["landed_uah"] if landed else None)
    if ua_market and landed and ua_market.get("samples", 0) >= 2:
        prof_usd = float(ua_market.get("profit_usd") or 0)
        mult = float(ua_market.get("mult") or 0)
        # Skip only when Ukraine market clearly shows poor resale profit (< $8 AND < 1.35x landed cost)
        if prof_usd < 8.0 and mult < 1.35:
            remember_deal(deal_id, title, price=eval_price_str)
            logger.info("📉 Пропущен [%s] (слабая маржа в UA: +$%.0f, x%.2f): %s", deal["store"], prof_usd, mult, title[:60])
            return False

    deal_row_id = await save_posted_deal(
        deal_id=deal_id,
        title=title,
        brand=brand,
        url=target_link,
        discount_pct=eval_disc,
        image_url=image_url,
        price=eval_price_str,
        orig_price=deal.get("orig_price"),
    )

    price_with_multi = format_price_multi(price)
    orig_part = f" (было {esc(deal['orig_price'])})" if deal.get("orig_price") else ""
    disc_num = eval_disc or 0
    display_badges = list(resale.get("badges") or [])
    if deal.get("is_price_glitch"):
        if deal.get("flash_drop_from"):
            display_badges.insert(0, f"🚨 РЕЗКИЙ СБРОС -{deal.get('flash_drop_pct')}% (было {deal['flash_drop_from']})")
        else:
            display_badges.insert(0, "🚨 МОЛНИЯ / СУПЕР-СБРОС")
    if deal.get("is_fresh_drop") and "⚡ СВЕЖИЙ ЗАВОЗ" not in display_badges:
        display_badges.insert(0, "⚡ СВЕЖИЙ ЗАВОЗ")
    badges_line = f"{' • '.join(display_badges)}\n" if display_badges else ""
    score_tag = f" | ⭐ {resale['score']}/100" if resale.get("score") else ""
    disc_badge = f"🔥 <b>Скидка -{disc_num}%</b>{score_tag}\n" if disc_num > 0 else f"⚡ <b>Resale Score: {resale['score']}/100</b>\n"
    drop_note = f"📉 <b>ЦЕНА СТАЛА ЕЩЁ НИЖЕ (было {esc(prev_price)})!</b>\n" if prev_price else ""

    promo_lines = format_promo_lines(price, active_p) if active_p else []
    econ_block = format_resale_economics_block(eff_usd, resale["category"], title, resale_eval=resale, ua_market=ua_market)
    sizes_block = f"\n{format_sizes_block(sizes)}" if sizes else ""
    promo_block = ("\n" + "\n".join(promo_lines)) if promo_lines else ""
    feed_block = ""
    if deal.get("feed_note") == "rakuten":
        if disc_num >= 75:
            feed_block = "\n⚠️ <i>Необычно низкая цена по фиду Rakuten — проверьте на сайте перед покупкой!</i>"
        else:
            feed_block = "\nℹ️ <i>Цена по данным фида Rakuten — проверьте на сайте перед покупкой.</i>"
    elif deal.get("feed_note") == "nordstromrack_ctr":
        ctr_p = int(deal.get("nr_ctr_pct") or 25)
        feed_block = f"\n🏷 <i>Nordstrom Rack Clear The Rack (-{ctr_p}% уже в цене, Final Sale) — проверьте наличие нужного размера на сайте.</i>"
    elif deal.get("feed_note") == "nordstromrack":
        feed_block = "\nℹ️ <i>Nordstrom Rack Clearance — наличие быстро меняется, проверьте размер на сайте.</i>"

    post_text = (
        f"{drop_note}"
        f"{badges_line}"
        f"{disc_badge}"
        f"<b>DROP SIGNAL | {brand_to_hashtag(brand)}</b>\n"
        f"{esc(flag)}\n\n"
        f"<b>{esc(title)}</b>\n"
        f"💳 <b>Цена США:</b> {esc(price_with_multi)}{orig_part}"
        f"{promo_block}"
        f"{econ_block}"
        f"{sizes_block}"
        f"{feed_block}"
    )

    btn_text = "🔎 Найти модель на сайте" if deal.get("is_search_link") else "🛒 Купить (1 клик)"
    first_row = [InlineKeyboardButton(text=btn_text, url=target_link)]
    if BOT_USERNAME and deal_row_id and not deal.get("is_search_link"):
        first_row.append(InlineKeyboardButton(text="➕ Отслеживать", url=f"https://t.me/{BOT_USERNAME}?start=track_{deal_row_id}"))
    buttons = [first_row]
    ua_row = build_ua_check_buttons(brand, title, target_link)
    if ua_row:
        buttons.append(ua_row)
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)

    try:
        await send_photo_or_text(
            CHANNEL_ID,
            post_text,
            image_url=image_url,
            reply_markup=kb,
            disable_web_page_preview=False,
            disable_notification=is_quiet_hours(),
        )
        remember_deal(deal_id, title, price=eval_price_str)
        logger.info("🎯 Resale Drop [%s] (score=%d): [%s] %s (%s, -%d%%)", deal["store"], resale["score"], brand, title[:55], eval_price_str, disc_num)
        await notify_matching_user_alerts(title, brand, post_text, image_url, kb)
        await asyncio.sleep(3)
        return True
    except Exception as e:
        logger.error("⚠️ Ошибка публикации direct deal: %s", e)
        return False


async def scan_impact_api() -> list[dict]:
    """Fetch official brand promo codes & discounted catalog items via Impact.com Partner API (free, 0% 403)."""
    if not IMPACT_ACCOUNT_SID or not IMPACT_AUTH_TOKEN:
        return []
    deals: list[dict] = []
    base = f"https://api.impact.com/Mediapartners/{IMPACT_ACCOUNT_SID}"
    auth = aiohttp.BasicAuth(IMPACT_ACCOUNT_SID, IMPACT_AUTH_TOKEN)
    headers = {"Accept": "application/json"}
    try:
        sess = http_session or aiohttp.ClientSession()
        close_after = http_session is None
        try:
            # 1. Official Promo Codes from approved brands
            async with sess.get(f"{base}/PromoCodes?PageSize=100", auth=auth, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as r:
                if r.status == 200:
                    data = await r.json()
                    for p in data.get("PromoCodes") or []:
                        code = (p.get("PromoCode") or p.get("Code") or "").strip().upper()
                        camp = (p.get("CampaignName") or "").strip()
                        desc = f"{p.get('Name') or ''} {p.get('Description') or ''}"
                        brand = find_matched_brand(f"{camp} {desc}")
                        if not code or not brand:
                            continue
                        pct_m = re.search(r"(\d{1,2})%\s*(?:off|discount|savings?)", desc, re.IGNORECASE)
                        pct = int(pct_m.group(1)) if pct_m else None
                        if pct and 5 <= pct <= 75:
                            register_store_promo(brand, code, pct=pct, source="official")

            # 2. Official Brand Catalogs -> discounted items
            async with sess.get(f"{base}/Catalogs?PageSize=50", auth=auth, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as r:
                if r.status != 200:
                    return deals
                catalogs = (await r.json()).get("Catalogs") or []

            for cat in catalogs[:15]:
                cat_id = cat.get("Id")
                camp_name = (cat.get("CampaignName") or cat.get("Name") or "Impact US").strip()
                if not cat_id:
                    continue
                items_url = f"{base}/Catalogs/{cat_id}/Items?PageSize=100"
                async with sess.get(items_url, auth=auth, headers=headers, timeout=aiohttp.ClientTimeout(total=20)) as ir:
                    if ir.status != 200:
                        continue
                    items = (await ir.json()).get("Items") or []

                for it in items:
                    if str(it.get("StockAvailability") or "").lower() in ("outofstock", "out of stock", "false"):
                        continue
                    title = (it.get("Name") or "").strip()
                    if not title or STOP_WORDS_REGEX.search(title):
                        continue
                    cur_s = it.get("CurrentPrice")
                    orig_s = it.get("OriginalPrice")
                    try:
                        cur_val = float(cur_s)
                        orig_val = float(orig_s) if orig_s else 0.0
                    except (TypeError, ValueError):
                        continue
                    if cur_val <= 0:
                        continue
                    disc = int(round((orig_val - cur_val) / orig_val * 100)) if orig_val > cur_val else 0
                    if disc < MIN_DISCOUNT_PCT:
                        continue
                    brand = find_matched_brand(f"{it.get('Manufacturer') or ''} {camp_name} {title}")
                    if not brand:
                        continue
                    item_url = (it.get("Url") or "").strip()
                    if not item_url:
                        continue
                    deals.append({
                        "deal_id": f"impact:{cat_id}:{it.get('CatalogItemId') or normalize_url_for_dedup(item_url)}",
                        "store": f"{camp_name} (Impact)",
                        "brand": brand,
                        "title": title[:140],
                        "price": f"${cur_val:.2f}",
                        "orig_price": f"${orig_val:.2f}" if orig_val > cur_val else None,
                        "discount_pct": disc,
                        "url": item_url,
                        "image_url": (it.get("ImageUrl") or "").strip() or None,
                    })
        finally:
            if close_after:
                await sess.close()
    except Exception as e:
        logger.warning("⚠️ Impact API error: %s", e)
    return deals


LEVIS_AUTO_CART_PATTERNS = (
    re.compile(
        r"(?:extra|additional)\s+(\d{1,2})\s*%\s*off[^<\n\"'%]{0,95}?"
        r"(?:auto(?:matically)?[\s-]+applied|applied\s+(?:at|in|to\s+(?:your\s+)?)\s*(?:checkout|cart|bag)|taken\s+(?:at|in)\s+(?:checkout|cart|bag)|no\s+code\s+(?:needed|required))",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:extra|additional)\s+(\d{1,2})\s*%\s*off"
        r"(?:\s+(?:all\s+)?(?:sale|clearance|markdowns?)(?:\s+(?:styles?|items?|apparel|jeans))?)?"
        r"\s+(?:in\s+(?:your\s+)?(?:cart|bag)|at\s+checkout)",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:auto(?:matically)?[\s-]+applied|applied\s+(?:at|in)\s+(?:checkout|cart|bag)|taken\s+(?:at|in)\s+(?:checkout|cart|bag))[^<\n\"']{0,90}?"
        r"(?:extra|additional)\s+(\d{1,2})\s*%\s*off",
        re.IGNORECASE,
    ),
    re.compile(
        r'"(?:promoBadge|promotionText|bannerText|promoMessage|marketingText|callOutMessage|promoText)"\s*:\s*"[^"]{0,50}?(?:extra|additional)\s+(\d{1,2})\s*%\s*off[^"]{0,90}?(?:checkout|cart|bag|auto|no\s+code)"',
        re.IGNORECASE,
    ),
)


def extract_levis_auto_cart_pct(body: str) -> int | None:
    """Detect Levi's US auto-applied in-cart extra discount (e.g. 'Extra 50% Off Sale Styles. Auto-applied at checkout.')."""
    if not body:
        return None
    chunk = body[:350000]
    visible = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", chunk, flags=re.S | re.I)
    visible = clean_text(re.sub(r"<[^>]+>", " ", visible))[:60000]
    best = 0
    for target in (chunk, visible):
        if not target:
            continue
        for pat in LEVIS_AUTO_CART_PATTERNS:
            for m in pat.finditer(target):
                try:
                    pct = int(m.group(1))
                except (TypeError, ValueError):
                    continue
                if 15 <= pct <= 65 and pct > best:
                    best = pct
    return best or None


async def scan_levis_sale(fast_only: bool = False) -> list[dict]:
    """Scan official Levi's US Sale (incl. Men's/Women's Jeans, Sweaters & Accessories) via GAS_PROXY_URL with auto-cart extra % off & auto-expiry."""
    if not GAS_PROXY_URL:
        return []
    deals: list[dict] = []
    seen_skus: set[str] = set()
    urls = [
        "https://www.levi.com/US/en_US/sale/c/levi_clothing_sale_us?sort=price-asc",
        "https://www.levi.com/US/en_US/sale/mens-sale/jeans/c/levi_clothing_men_sale_jeans_us?sort=price-asc",
        "https://www.levi.com/US/en_US/sale/mens-sale/sweaters-sweatshirts/c/levi_clothing_men_sale_sweaters_sweatshirts_us?sort=price-asc",
        "https://www.levi.com/US/en_US/sale/accessories/c/levi_clothing_sale_accessories_us?sort=price-asc",
    ]
    if not fast_only:
        urls.extend([
            "https://www.levi.com/US/en_US/sale/c/levi_clothing_sale_us",
            "https://www.levi.com/US/en_US/sale/womens-sale/jeans/c/levi_clothing_women_sale_jeans_us?sort=price-asc",
            "https://www.levi.com/US/en_US/sale/mens-sale/c/levi_clothing_men_sale_us?sort=price-asc",
            "https://www.levi.com/US/en_US/sale/womens-sale/c/levi_clothing_women_sale_us?sort=price-asc",
            "https://www.levi.com/US/en_US/sale/womens-sale/sweaters-sweatshirts/c/levi_clothing_women_sale_sweaters_sweatshirts_us?sort=price-asc",
        ])
    pat = re.compile(
        r'"name":"([^"]{4,110})","url":"(/[^"]+/p/([A-Z0-9]+))","price":\{[^}]*?"regularPrice":(\d+(?:\.\d+)?)[^}]*?"value":(\d+(?:\.\d+)?)'
    )
    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    active_levis_promo: dict | None = None
    now_ts = time.time()
    existing_lp = ACTIVE_STORE_PROMOS.get("levi's")
    if existing_lp and (now_ts - float(existing_lp.get("ts") or 0)) < PROMO_TTL_SECONDS:
        active_levis_promo = existing_lp
    valid_pages = 0
    best_auto_pct = 0
    fetched_pages: list[tuple[str, str]] = []
    try:
        # Pass 1: Fetch all pages and resolve the active promo / auto-cart % across the whole scan
        for page_url in urls:
            try:
                proxy_req = f"{GAS_PROXY_URL}?raw=1&url={quote_plus(page_url)}"
                async with sess.get(proxy_req, timeout=aiohttp.ClientTimeout(total=30)) as r:
                    if r.status != 200:
                        continue
                    body = await r.text()
            except Exception as e:
                logger.warning("⚠️ Levi's GAS fetch error (%s): %s", page_url, e)
                continue

            if len(body or "") > 50000:
                valid_pages += 1
            fetched_pages.append((page_url, body))

            # 1. Auto-detect official Levi's extra promo code on the sale page banner
            m_promo = re.search(
                r"(?:extra|additional)\s+(\d{1,2})%\s*(?:off|savings?)[^.|\n%]{0,45}?(?:with\s+)?(?:promo\s+)?code[:\s]+([A-Z0-9]{3,16})\b",
                body[:160000],
                re.IGNORECASE,
            )
            if m_promo:
                pct = int(m_promo.group(1))
                code = m_promo.group(2).upper()
                if 5 <= pct <= 75 and not code.isdigit() and code not in PROMO_STOP_WORDS:
                    is_new = register_store_promo("Levi's", code, pct=pct, source="сайт магазина")
                    active_levis_promo = ACTIVE_STORE_PROMOS.get("levi's")
                    if is_new and pct >= 25:
                        await notify_flash_sale_start(
                            "Levi's",
                            f"Levi.com US: доп. скидка -{pct}% на Sale по коду {code}!",
                            pct=pct,
                            code=code,
                            url="https://www.levi.com/US/en_US/sale/c/levi_clothing_sale_us?sort=price-asc",
                        )

            # 2. Auto-detect Levi's famous in-cart automatic Extra 25%–50%+ Off Sale (no promo code!)
            auto_pct = extract_levis_auto_cart_pct(body)
            if auto_pct and auto_pct > best_auto_pct:
                best_auto_pct = auto_pct

        if best_auto_pct > 0:
            is_new = register_store_promo(
                "Levi's",
                "AUTO_CART",
                pct=best_auto_pct,
                source="авто в корзине",
                force_update=True,
            )
            active_levis_promo = ACTIVE_STORE_PROMOS.get("levi's")
            if is_new and best_auto_pct >= 25:
                await notify_flash_sale_start(
                    "Levi's",
                    f"Levi.com US запустил Extra -{best_auto_pct}% Off Sale (часто стакается с welcome/first-order промокодом, если есть)!",
                    pct=best_auto_pct,
                    code="AUTO_CART",
                    url="https://www.levi.com/US/en_US/sale/mens-sale/jeans/c/levi_clothing_men_sale_jeans_us?sort=price-asc",
                    auto_cart=True,
                )
        elif valid_pages >= 2:
            existing_auto = ACTIVE_STORE_PROMOS.get("levi's")
            if existing_auto and (existing_auto.get("code") or "").upper() == "AUTO_CART":
                ACTIVE_STORE_PROMOS.pop("levi's", None)
                await delete_promo_from_db("levi's")
                active_levis_promo = None
                logger.info("🧹 Авто-промо Levi's (AUTO_CART) удалено — на levi.com акция завершилась.")

        # Pass 2: Parse products across all fetched pages with the unified active promo
        extra_pct = int(active_levis_promo.get("pct") or 0) if active_levis_promo else 0
        for _page_url, body in fetched_pages:
            pending_images: list[tuple[dict, str]] = []
            for m in pat.finditer(body):
                name, rel_url, sku, reg_s, val_s = m.groups()
                if sku in seen_skus:
                    continue
                seen_skus.add(sku)
                if STOP_WORDS_REGEX.search(name):
                    continue
                try:
                    reg_val = float(reg_s)
                    cur_val = float(val_s)
                except ValueError:
                    continue
                if cur_val <= 0 or reg_val <= cur_val:
                    continue
                eff_val = round(cur_val * (1.0 - extra_pct / 100.0), 2) if (5 <= extra_pct <= 70) else cur_val
                eff_disc = int(round((reg_val - eff_val) / reg_val * 100)) if reg_val > eff_val else 0
                if eff_disc < MIN_DISCOUNT_PCT:
                    continue
                full_title = name if "levi" in name.lower() else f"Levi's {name}"
                full_url = f"https://www.levi.com/US/en_US{rel_url}" if not rel_url.startswith("/US/") else f"https://www.levi.com{rel_url}"
                img_url = _extract_levis_image_from_body(body, m.start(), m.end(), sku)
                deal_dict = {
                    "deal_id": f"direct:levis:{sku}",
                    "store": "Levi.com",
                    "brand": "Levi's",
                    "title": full_title[:140],
                    "price": f"${cur_val:.2f}",
                    "orig_price": f"${reg_val:.2f}",
                    "discount_pct": eff_disc,
                    "promo": active_levis_promo if extra_pct else None,
                    "url": full_url,
                    "image_url": img_url,
                }
                deals.append(deal_dict)
                pending_images.append((deal_dict, sku))

            if pending_images:
                sem = asyncio.Semaphore(8)

                async def _fill_img(d: dict, item_sku: str) -> None:
                    async with sem:
                        cur_img = d.get("image_url")
                        if cur_img and await _is_valid_scene7_product_image(cur_img, sess):
                            return
                        d["image_url"] = await resolve_levis_image(item_sku, d["url"], sess=sess)

                await asyncio.gather(*(_fill_img(d, item_sku) for d, item_sku in pending_images))
    finally:
        if close_after:
            await sess.close()
    return deals


CROCS_ALGOLIA_APP_ID = "JRQ5UG04DE"
CROCS_ALGOLIA_API_KEY = "55963cfd7b24e911afb4e047b6552996"
CROCS_ALGOLIA_INDEX = "production_crocs_us__products__default"
CROCS_PAGE_CURSOR = 0
_CROCS_NON_FOOTWEAR_RE = re.compile(
    r"\b(?:jibbitz|charm|charms|sock|socks|bag|tote|backpack|pouch|hat|cap|beanie|lanyard|plush|blind\s*box|collectibles?|headband|stocking|\d+[\s-]*pack)\b",
    re.IGNORECASE,
)
_CROCS_NON_FOOTWEAR_TYPE_RE = re.compile(
    r"jibbitz|charm|bag|tote|backpack|pouch|headband|stocking|sock|hat|cap|beanie|accessor|apparel|plush|collectible",
    re.IGNORECASE,
)
_CROCS_KIDS_SIZE_RE = re.compile(r"^[CJ]\d+", re.IGNORECASE)
_CROCS_ADULT_SIZE_RE = re.compile(r"^[MW]\d+", re.IGNORECASE)


async def scan_crocs_sale() -> list[dict]:
    """Scan official Crocs US outlet & flash sale catalog via Algolia Search API (0% 403, 0 MB proxy)."""
    global CROCS_PAGE_CURSOR
    deals: list[dict] = []
    seen_ids: set[str] = set()
    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    headers = {
        "X-Algolia-Application-Id": CROCS_ALGOLIA_APP_ID,
        "X-Algolia-API-Key": CROCS_ALGOLIA_API_KEY,
        "Content-Type": "application/json",
    }
    try:
        for _ in range(3):
            page = CROCS_PAGE_CURSOR
            payload = {
                "requests": [
                    {
                        "indexName": CROCS_ALGOLIA_INDEX,
                        "params": (
                            f"hitsPerPage=100&page={page}&facetFilters="
                            '[["categoryIDs:outlet > outlet-men","categoryIDs:outlet > outlet-women","categoryIDs:promotions > flash-sale"]]'
                        ),
                    }
                ]
            }
            try:
                async with sess.post(
                    f"https://{CROCS_ALGOLIA_APP_ID}-dsn.algolia.net/1/indexes/*/queries",
                    json=payload,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as r:
                    if r.status != 200:
                        logger.warning("⚠️ Crocs Algolia HTTP %s (page=%d)", r.status, page)
                        break
                    data = await r.json()
            except Exception as e:
                logger.warning("⚠️ Crocs Algolia error (page=%d): %s", page, e)
                break

            res_list = data.get("results") or []
            if not res_list:
                break
            r0 = res_list[0]
            hits = r0.get("hits") or []
            nb_pages = max(1, int(r0.get("nbPages") or 1))
            CROCS_PAGE_CURSOR = (page + 1) % nb_pages

            for h in hits:
                pricing = h.get("pricing") or {}
                if not pricing.get("onSale"):
                    continue
                prim_cat = str(h.get("primary_category_id") or "")
                raw_types = h.get("ai_product_type") or []
                type_blob = " ".join(str(x) for x in raw_types) if isinstance(raw_types, list) else str(raw_types)
                if _CROCS_NON_FOOTWEAR_TYPE_RE.search(prim_cat) or _CROCS_NON_FOOTWEAR_TYPE_RE.search(type_blob):
                    continue
                raw_sale = pricing.get("price")
                try:
                    sale_val = float(raw_sale) if raw_sale is not None else (price_to_usd(str(pricing.get("salePriceLow") or "")) or 0.0)
                except (TypeError, ValueError):
                    sale_val = price_to_usd(str(pricing.get("salePriceLow") or "")) or 0.0

                reg_str = str(pricing.get("regularPrice") or pricing.get("regularPriceHigh") or "")
                reg_val = price_to_usd(reg_str) if reg_str else None
                if not reg_val:
                    raw_usd = (h.get("price") or {}).get("USD") if isinstance(h.get("price"), dict) else None
                    try:
                        reg_val = float(raw_usd) if raw_usd is not None else None
                    except (TypeError, ValueError):
                        reg_val = None
                if sale_val <= 1.0 or not reg_val or reg_val <= sale_val:
                    continue

                disc = int(round((reg_val - sale_val) / reg_val * 100))
                if disc <= 0 and pricing.get("discountPercentage"):
                    try:
                        disc = int(round(float(pricing["discountPercentage"])))
                    except (TypeError, ValueError):
                        disc = 0
                if disc < MIN_DISCOUNT_PCT:
                    continue

                name = clean_text(h.get("name") or "")
                if not name:
                    continue
                full_title = name if "crocs" in name.lower() else f"Crocs {name}"
                rel_url = (h.get("url") or "").strip()
                if not rel_url:
                    continue
                full_url = f"https://www.crocs.com{rel_url}" if rel_url.startswith("/") else rel_url
                if _CROCS_NON_FOOTWEAR_RE.search(f"{full_title} {rel_url}"):
                    continue
                if STOP_WORDS_REGEX.search(full_title):
                    continue

                raw_sizes = h.get("refinementSizes") or []
                adult_sizes = [
                    str(sz).strip()
                    for sz in raw_sizes
                    if str(sz).strip() and _CROCS_ADULT_SIZE_RE.match(str(sz).strip()) and not _CROCS_KIDS_SIZE_RE.match(str(sz).strip())
                ]
                if not adult_sizes:
                    continue
                if is_youth_or_kids_item(
                    title=full_title,
                    url=full_url,
                    sizes=adult_sizes,
                    extra_text=str(h.get("gender") or ""),
                    category="footwear",
                ):
                    continue

                did = f"direct:crocs:{h.get('objectID') or normalize_url_for_dedup(full_url)}"
                if did in seen_ids:
                    continue
                seen_ids.add(did)

                img_url = h.get("image")
                if not img_url and isinstance(h.get("colorVariations"), list) and h["colorVariations"]:
                    img_url = (h["colorVariations"][0] or {}).get("image")
                deals.append({
                    "deal_id": did,
                    "store": "Crocs.com",
                    "brand": "Crocs",
                    "title": full_title[:140],
                    "price": f"${sale_val:.2f}",
                    "orig_price": f"${reg_val:.2f}",
                    "discount_pct": disc,
                    "url": full_url,
                    "image_url": img_url,
                    "sizes": adult_sizes,
                })
    finally:
        if close_after:
            await sess.close()
    return deals


_MIZUNO_NON_LIFESTYLE_RE = re.compile(
    r"\b(?:cleat|cleats|softball|baseball|golf|volleyball|soccer|bat|glove|mitt|helmet|pad|skirt|vis[eo]r)\b",
    re.IGNORECASE,
)


async def scan_mizuno_sale() -> list[dict]:
    """Scan official Mizuno USA sale/lifestyle catalog via Searchspring JSON API (0% 403, 0 MB proxy)."""
    deals: list[dict] = []
    seen_keys: set[str] = set()
    queries = [
        "siteId=hl1z5d&resultsFormat=native&resultsPerPage=100&bgfilter.ss_product_flag=SaleFlag",
        "siteId=hl1z5d&resultsFormat=native&resultsPerPage=100&q=wave",
        "siteId=hl1z5d&resultsFormat=native&resultsPerPage=60&q=sportstyle",
    ]
    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    try:
        for qs in queries:
            try:
                async with sess.get(
                    f"https://hl1z5d.a.searchspring.io/api/search/search.json?{qs}",
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as r:
                    if r.status != 200:
                        continue
                    data = await r.json()
            except Exception as e:
                logger.warning("⚠️ Mizuno Searchspring error (%s): %s", qs[:40], e)
                continue

            for item in data.get("results") or []:
                try:
                    sale_val = float(item.get("price") or 0)
                    msrp_val = float(item.get("msrp") or 0)
                except (TypeError, ValueError):
                    continue
                if sale_val <= 1.0 or msrp_val <= sale_val:
                    continue
                disc = int(round((msrp_val - sale_val) / msrp_val * 100))
                if disc < MIN_DISCOUNT_PCT:
                    continue

                name = clean_text(item.get("name") or "")
                full_url = (item.get("url") or "").strip()
                if not name or not full_url:
                    continue
                full_title = name if "mizuno" in name.lower() else f"Mizuno {name}"
                uid_key = str(item.get("uid") or item.get("sku") or normalize_url_for_dedup(full_url))
                if uid_key in seen_keys or full_url in seen_keys:
                    continue
                if _MIZUNO_NON_LIFESTYLE_RE.search(f"{full_title} {full_url}"):
                    continue
                if STOP_WORDS_REGEX.search(full_title):
                    continue
                if is_youth_or_kids_item(title=full_title, url=full_url):
                    continue
                cat_mz = detect_deal_category(full_title, url=full_url)
                if cat_mz == "footwear" and is_pure_running_shoe(title=full_title, url=full_url):
                    continue

                seen_keys.add(uid_key)
                seen_keys.add(full_url)
                img_url = item.get("imageUrl") or item.get("thumbnailImageUrl")
                deals.append({
                    "deal_id": f"direct:mizuno:{uid_key}",
                    "store": "MizunoUSA.com",
                    "brand": "Mizuno",
                    "title": full_title[:140],
                    "price": f"${sale_val:.2f}",
                    "orig_price": f"${msrp_val:.2f}",
                    "discount_pct": disc,
                    "url": full_url,
                    "image_url": img_url,
                    "sizes": [],
                })
    finally:
        if close_after:
            await sess.close()
    return deals


NORDSTROM_RACK_CLEARANCE_URLS: list[str] = [
    "https://www.nordstromrack.com/clearance?sort=PercentOff&filterByGenderAge=men&filterByGenderAge=women&filterByBrand=hoka&filterByBrand=on&filterByBrand=asics&filterByBrand=salomon&filterByBrand=the-north-face&filterByBrand=timberland&filterByBrand=under-armour",
    "https://www.nordstromrack.com/clearance?sort=PercentOff&filterByGenderAge=men&filterByGenderAge=women&filterByBrand=nike&filterByBrand=new-balance&filterByBrand=adidas&filterByBrand=puma&filterByBrand=converse&filterByBrand=crocs&filterByBrand=columbia",
    "https://www.nordstromrack.com/clearance?sort=PercentOff&filterByGenderAge=men&filterByGenderAge=women&filterByBrand=calvin-klein&filterByBrand=tommy-hilfiger&filterByBrand=lacoste&filterByBrand=armani-exchange&filterByBrand=kate-spade-new-york",
    "https://www.nordstromrack.com/clearance?sort=PercentOff&filterByGenderAge=men&filterByGenderAge=women&filterByBrand=ugg&filterByBrand=boss",
    "https://www.nordstromrack.com/clearance?sort=PercentOff&filterByGenderAge=men&filterByGenderAge=women&filterByProductType=shoes_sneakers&filterByBrand=nike&filterByBrand=adidas&filterByBrand=puma&filterByBrand=new-balance&filterByBrand=asics&filterByBrand=hoka&filterByBrand=on&filterByBrand=salomon&filterByBrand=ugg&filterByBrand=timberland&filterByBrand=converse&filterByBrand=crocs",
    "https://www.nordstromrack.com/clearance?sort=PercentOff&filterByGenderAge=men&filterByGenderAge=women&filterByProductType=clothing_coats&filterByBrand=the-north-face&filterByBrand=columbia&filterByBrand=calvin-klein&filterByBrand=tommy-hilfiger&filterByBrand=nike&filterByBrand=adidas&filterByBrand=boss",
]
NORDSTROM_RACK_FAST_URL = (
    "https://www.nordstromrack.com/clearance?sort=Newest&filterByGenderAge=men&filterByGenderAge=women"
    "&filterByBrand=nike&filterByBrand=adidas&filterByBrand=puma&filterByBrand=new-balance&filterByBrand=the-north-face"
    "&filterByBrand=on&filterByBrand=hoka&filterByBrand=salomon&filterByBrand=calvin-klein"
    "&filterByBrand=tommy-hilfiger&filterByBrand=ugg"
)
_NORDSTROM_RACK_EXCLUDED_BRANDS = {"Polo Ralph Lauren", "Marc Jacobs"}
_FASHION_DRESS_SHOE_RE = re.compile(
    r"\b(?:heel|heels|pump|pumps|stiletto|wedge|wedges|espadrille|espadrilles|mule|mules|loafer|loafers|oxford|oxfords|flat|flats)\b",
    re.IGNORECASE,
)


async def scan_nordstromrack_sale(fast_only: bool = False) -> list[dict]:
    """Scan Nordstrom Rack clearance batches via SSR __INITIAL_CONFIG__ JSON (0% 403, 0 MB proxy)."""
    deals: list[dict] = []
    seen_urls: set[str] = set()
    min_disc_req = MIN_DISCOUNT_PCT if fast_only else max(MIN_DISCOUNT_PCT, 40)
    target_urls = [NORDSTROM_RACK_FAST_URL] if fast_only else NORDSTROM_RACK_CLEARANCE_URLS
    store_label = "NordstromRack.com • NEW" if fast_only else "NordstromRack.com"
    ctr_checked = False
    now_utc = datetime.now(timezone.utc)
    try:
        async with AsyncSession() as s:
            for batch_url in target_urls:
                try:
                    r = await s.get(batch_url, impersonate="chrome", timeout=18)
                    if r.status_code != 200:
                        logger.warning("⚠️ NordstromRack HTTP %s (%s)", r.status_code, batch_url[:70])
                        continue
                    if not ctr_checked:
                        ctr_checked = True
                        m_ctr = re.search(r"EXTRA\s+(\d{1,2})%\s+OFF\s+CLEARANCE", r.text, re.IGNORECASE)
                        if m_ctr:
                            ctr_pct = int(m_ctr.group(1))
                            if 10 <= ctr_pct <= 60:
                                is_new = register_store_promo("Nordstrom Rack", "CLEAR_THE_RACK", pct=ctr_pct, source="авто в цене")
                                if is_new and ctr_pct >= 20:
                                    await notify_flash_sale_start(
                                        "Nordstrom Rack",
                                        f"Nordstrom Rack Clear The Rack: Extra -{ctr_pct}% на весь клиранс (уже учтено в цене)!",
                                        pct=ctr_pct,
                                        code="CLEAR_THE_RACK",
                                        url="https://www.nordstromrack.com/clearance",
                                        auto_cart=True,
                                    )
                        elif len(r.text or "") > 50000:
                            existing_nr = ACTIVE_STORE_PROMOS.get("nordstrom rack")
                            if existing_nr and (existing_nr.get("code") or "").upper() == "CLEAR_THE_RACK":
                                ACTIVE_STORE_PROMOS.pop("nordstrom rack", None)
                                await delete_promo_from_db("nordstrom rack")
                                logger.info("🧹 Промокод Nordstrom Rack (CLEAR_THE_RACK) удалён — акция завершилась.")
                    m = re.search(r"window\.__INITIAL_CONFIG__\s*=\s*(\{.*?\});?\s*</script>", r.text, re.S)
                    if not m:
                        continue
                    cfg = json.loads(m.group(1))
                    prods = (cfg.get("productResults") or {}).get("productsById") or {}
                    for pid, pr in prods.items():
                        if not isinstance(pr, dict):
                            continue
                        props = pr.get("propositions") or []
                        p0 = props[0] if props and isinstance(props[0], dict) else {}
                        if (p0.get("salability") or {}).get("status") != "SELLABLE":
                            continue
                        if (pr.get("inventoryWarning") or "").strip().lower() == "low-inventory":
                            continue
                        avail = p0.get("availability") or {}
                        if avail.get("isPickAndNotShip"):
                            continue
                        ship_qty = int(avail.get("shipQuantity") or 0)
                        pick_qty = int(avail.get("pickQuantity") or 0)
                        if ship_qty < 5:
                            continue
                        if pick_qty > ship_qty * 30 and ship_qty < 10:
                            continue
                        chans = avail.get("fulfillmentChannels") or []
                        if not any(
                            isinstance(c, dict) and c.get("type") == "FULFILLMENT_CENTER" and c.get("isShipAvailable")
                            for c in chans
                        ):
                            continue

                        avail_choices = [
                            c for c in (p0.get("coreChoiceSelections") or [])
                            if isinstance(c, dict) and c.get("isAvailable")
                        ]
                        sku_count = sum(len(c.get("sellableSkus") or []) for c in avail_choices)
                        if sku_count < 2:
                            continue

                        as_of_raw = p0.get("asOf")
                        if isinstance(as_of_raw, str) and as_of_raw:
                            try:
                                as_of_dt = datetime.fromisoformat(as_of_raw.replace("Z", "+00:00"))
                                age_h = (now_utc - as_of_dt).total_seconds() / 3600.0
                                if age_h > 72.0:
                                    continue
                            except ValueError:
                                pass

                        sell_rng = p0.get("sellingRetailPriceRange") or {}
                        sale_min_raw = sell_rng.get("min")
                        sale_max_raw = sell_rng.get("max")
                        orig_raw = (
                            (p0.get("compareAtRetailPriceRange") or {}).get("max")
                            or (p0.get("baseRetailPriceRange") or {}).get("max")
                        )
                        try:
                            sale_min = float(sale_min_raw) if sale_min_raw is not None else 0.0
                        except (TypeError, ValueError):
                            sale_min = 0.0
                        try:
                            sale_max = float(sale_max_raw) if sale_max_raw is not None else sale_min
                        except (TypeError, ValueError):
                            sale_max = sale_min
                        try:
                            orig_val = float(orig_raw) if orig_raw is not None else 0.0
                        except (TypeError, ValueError):
                            orig_val = 0.0
                        if sale_min <= 1.0:
                            continue
                        # Reject multi-price "select items" bait where only 1 odd color/size is cheap and default color is full price
                        if sale_max > sale_min * 1.20 and (sale_max - sale_min) > 5.0:
                            continue
                        # Use conservative upper bound (equal to min for uniform-price items, at most +20%/$5 otherwise)
                        sale_val = max(sale_min, sale_max)

                        promo_clr = p0.get("promotionPercentageOffClearanceRange") or {}
                        ctr_extra_pct = int(promo_clr.get("min") or 0) if isinstance(promo_clr, dict) else 0

                        if orig_val > sale_val:
                            disc = int(round((orig_val - sale_val) / orig_val * 100))
                        else:
                            try:
                                disc = int((p0.get("sellingRetailPercentageOffRange") or {}).get("max") or 0)
                            except (TypeError, ValueError):
                                disc = 0
                        if disc < min_disc_req:
                            continue

                        alias = (pr.get("webPathAlias") or "").strip()
                        if not alias:
                            continue
                        full_url = f"https://www.nordstromrack.com/s/{alias}/{pid}"
                        if full_url in seen_urls:
                            continue

                        raw_brand = re.sub(r"[®™]+", "", clean_text(pr.get("labelDisplayName") or "")).strip()
                        raw_title = clean_text(pr.get("copyProductTitle") or "")
                        if not raw_title:
                            continue
                        full_title = (
                            raw_title
                            if (raw_brand and raw_brand.lower() in raw_title.lower())
                            else f"{raw_brand} {raw_title}".strip()
                        )
                        if STOP_WORDS_REGEX.search(full_title) or STOP_WORDS_REGEX.search(alias.replace("-", " ")):
                            continue

                        brand = find_matched_brand(full_title)
                        if not brand or brand in _NORDSTROM_RACK_EXCLUDED_BRANDS:
                            continue
                        if RESALE_STRICT_MODE and brand in RESALE_EXCLUDED_BRANDS:
                            continue
                        if is_youth_or_kids_item(title=full_title, url=full_url, extra_text=alias.replace("-", " ")):
                            continue
                        if is_basketball_shoe(title=full_title, url=full_url):
                            continue
                        cat_nr = detect_deal_category(full_title, url=full_url)
                        if cat_nr == "footwear" and sku_count < 3:
                            continue
                        if cat_nr != "footwear" and is_nba_fan_apparel(title=full_title, url=full_url):
                            continue
                        if cat_nr == "footwear" and is_pure_running_shoe(title=full_title, url=full_url):
                            continue
                        if brand in ZAPPOS_NO_DRESS_SHOE_BRANDS and cat_nr == "footwear":
                            if _FASHION_DRESS_SHOE_RE.search(full_title) or not ATHLETIC_SHOE_HINT_RE.search(full_title):
                                continue

                        img_url = None
                        for cp in (pr.get("coreProducts") or []):
                            for ch in (cp.get("coreChoices") or []):
                                for sh in (ch.get("orderedShots") or []):
                                    cand = sh.get("imageUrl")
                                    if cand:
                                        img_url = cand
                                        break
                                if img_url:
                                    break
                            if img_url:
                                break

                        seen_urls.add(full_url)
                        deals.append({
                            "deal_id": f"direct:nordstromrack:{pid}",
                            "store": store_label,
                            "brand": brand,
                            "title": full_title[:140],
                            "price": f"${sale_val:.2f}",
                            "orig_price": f"${orig_val:.2f}" if orig_val > sale_val else None,
                            "discount_pct": disc,
                            "url": full_url,
                            "image_url": img_url,
                            "sizes": [],
                            "nr_ship_qty": ship_qty,
                            "nr_sku_count": sku_count,
                            "nr_ctr_pct": ctr_extra_pct,
                            "feed_note": "nordstromrack_ctr" if ctr_extra_pct > 0 else "nordstromrack",
                        })
                except Exception as e:
                    logger.warning("⚠️ NordstromRack parse error (%s): %s", batch_url[:70], e)
                await asyncio.sleep(0.4)
    except Exception as e:
        logger.warning("⚠️ NordstromRack scanner error: %s", e)
    return deals


RAKUTEN_EXCLUDED_KEYWORD_BRANDS = {"Zara", "H&M", "Massimo Dutti", "Gap", "Old Navy", "Coach", "Michael Kors", "Dr. Martens"}  # не продаются / отключены в Rakuten
RAKUTEN_BRAND_KEYWORDS: list[str] = list(dict.fromkeys(
    canonical.lower().replace("'", "")
    for _alias, canonical in BRAND_ALIASES
    if canonical not in RAKUTEN_EXCLUDED_KEYWORD_BRANDS
))
RAKUTEN_PAGES_PER_CYCLE = 2
RAKUTEN_PAGE_CURSOR: dict[str, int] = {}
RAKUTEN_KW_CURSOR = 0
RAKUTEN_SIZE_RE = re.compile(r"\s*(?:[-,]\s*\bSize:?|\bSize:)\s+([^()]+?)\s*$", re.IGNORECASE)
RAKUTEN_SKU_SIZE_RE = re.compile(r"^(.+?)-\d{1,2}(?:\.\d)?[A-Z0-9]{0,3}$", re.IGNORECASE)


def _rakuten_size_label(raw: str) -> str:
    """'11.0 M' -> '11', '10.5 M' -> '10.5', '6.5 2W' -> '6.5 2W', 'XL' -> 'XL'."""
    m = re.match(r"^(\d{1,2}(?:\.\d)?)\s*([A-Z0-9]{0,3})$", raw.strip(), re.IGNORECASE)
    if not m:
        return raw.strip().upper()
    num = m.group(1)
    if num.endswith(".0"):
        num = num[:-2]
    width = m.group(2).upper()
    return f"{num} {width}" if width and width not in ("M", "B") else num


def sort_rakuten_sizes(sizes: set[str]) -> list[str]:
    def key(s: str):
        m = re.match(r"^(\d{1,2}(?:\.\d)?)", s)
        return (0, float(m.group(1)), s) if m else (1, 0.0, s)
    return sorted(sizes, key=key)


def _rakuten_collect_item(it, groups: dict[str, dict]) -> None:
    """Merge one Rakuten product item (one size) into its model group."""
    raw_title = (it.findtext("productname") or "").strip()
    merchant = (it.findtext("merchantname") or "Rakuten US").strip()
    mid = (it.findtext("mid") or "").strip()
    link_url = (it.findtext("linkurl") or "").strip()
    if not raw_title or not link_url:
        return

    primary_cat = (it.findtext("category/primary") or "").strip()
    secondary_cat = (it.findtext("category/secondary") or "").strip()

    price_el = it.find("price")
    sale_el = it.find("saleprice")
    for el in (price_el, sale_el):
        cur_attr = (el.get("currency") or "").strip().upper() if el is not None else ""
        if cur_attr and cur_attr != "USD":
            return

    murl = parse_qs(urlparse(link_url).query).get("murl", [link_url])[0]
    murl_slug = urlparse(murl).path.replace("-", " ").replace("/", " ")
    if is_non_us_deal(raw_title, murl):
        return
    if STOP_WORDS_REGEX.search(f"{raw_title} {primary_cat} {secondary_cat} {murl_slug}"):
        return

    try:
        reg_val = float((it.findtext("price") or "0").strip())
        sale_val = float((it.findtext("saleprice") or "0").strip())
    except ValueError:
        return
    if sale_val <= 0 or reg_val <= sale_val:
        return
    # ignore colorway in parentheses, e.g. "Spring Step ... Sandals (Mango)" must NOT match brand Mango
    title_no_color = re.sub(r"\([^)]*\)", " ", raw_title)
    brand = find_matched_brand(f"{merchant} {title_no_color}")
    if not brand:
        return

    if brand in ZAPPOS_NO_DRESS_SHOE_BRANDS:
        cat_hint = f"{primary_cat} {secondary_cat}".lower()
        if (
            any(w in cat_hint for w in ("shoe", "footwear", "sandal", "boot", "pump", "heel", "loafer", "flat"))
            or "famous footwear" in merchant.lower()
        ) and not ATHLETIC_SHOE_HINT_RE.search(f"{raw_title} {cat_hint} {murl_slug}"):
            return

    size_m = RAKUTEN_SIZE_RE.search(raw_title)
    base_title = RAKUTEN_SIZE_RE.sub("", raw_title).strip() if size_m else raw_title
    size_label = _rakuten_size_label(size_m.group(1)) if size_m else None
    sku = (it.findtext("sku") or "").strip()
    sku_m = RAKUTEN_SKU_SIZE_RE.match(sku) if (sku and size_m) else None
    model_key = sku_m.group(1) if sku_m else (sku if sku and not size_m else re.sub(r"\W+", "-", base_title.lower()).strip("-"))
    gkey = f"{mid}:{model_key}"[:90]
    disc = int(round((reg_val - sale_val) / reg_val * 100))
    g = groups.get(gkey)
    if g is None:
        g = groups[gkey] = {
            "deal_id": f"rakuten:{gkey}",
            "merchant": merchant,
            "brand": brand,
            "title": base_title,
            "sizes": set(),
            "best": None,
        }
    if size_label:
        g["sizes"].add(size_label)
    best = g["best"]
    if best is None or sale_val < best["sale"] or (sale_val == best["sale"] and disc > best["disc"]):
        g["best"] = {
            "sale": sale_val,
            "reg": reg_val,
            "disc": disc,
            "url": link_url,
            "img": (it.findtext("imageurl") or "").strip() or None,
        }


async def _get_rakuten_oauth_token(sess: aiohttp.ClientSession) -> str | None:
    if not (RAKUTEN_CLIENT_ID and RAKUTEN_CLIENT_SECRET and RAKUTEN_SID):
        return None
    now = time.time()
    if _RAKUTEN_TOKEN_CACHE.get("token") and now < float(_RAKUTEN_TOKEN_CACHE.get("exp") or 0):
        return _RAKUTEN_TOKEN_CACHE["token"]
    basic = base64.b64encode(f"{RAKUTEN_CLIENT_ID}:{RAKUTEN_CLIENT_SECRET}".encode()).decode()
    try:
        async with sess.post(
            "https://api.linksynergy.com/token",
            data={"scope": RAKUTEN_SID},
            headers={"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
            timeout=aiohttp.ClientTimeout(total=15),
        ) as tr:
            if tr.status != 200:
                logger.warning("⚠️ Rakuten token HTTP %s", tr.status)
                return None
            data = await tr.json()
            token = data.get("access_token")
            ttl = int(data.get("expires_in") or 3600)
            if token:
                _RAKUTEN_TOKEN_CACHE["token"] = token
                _RAKUTEN_TOKEN_CACHE["exp"] = now + max(180, ttl - 120)
            return token
    except Exception as e:
        logger.warning("⚠️ Rakuten OAuth error: %s", e)
        return None


async def scan_rakuten_api(include_products: bool | None = None) -> list[dict]:
    """Fetch official brand coupons & discounted product catalogs via Rakuten Advertising API (disabled by default to keep proxy spend at $0)."""
    global RAKUTEN_KW_CURSOR
    if not RAKUTEN_ENABLED or not (RAKUTEN_CLIENT_ID and RAKUTEN_CLIENT_SECRET and RAKUTEN_SID):
        return []
    if include_products is None:
        include_products = not RAKUTEN_VERIFY_IN_GH
    deals: list[dict] = []
    seen_ids: set[str] = set()
    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    try:
        token = await _get_rakuten_oauth_token(sess)
        if not token:
            return deals

        headers = {"Authorization": f"Bearer {token}"}

        # 1. Official Coupon API -> register active store promo codes
        try:
            async with sess.get(
                "https://api.linksynergy.com/coupon/1.0?resultsperpage=100",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as cr:
                if cr.status == 200:
                    root = ET.fromstring(await cr.text())
                    for link_el in root.findall(".//link"):
                        code = (link_el.findtext("couponcode") or "").strip().upper()
                        adv = (link_el.findtext("advertisername") or "").strip()
                        desc = (link_el.findtext("offerdescription") or "").strip()
                        brand = find_matched_brand(f"{adv} {desc}")
                        if not code or not brand:
                            continue
                        pct_m = re.search(r"(\d{1,2})%\s*(?:off|discount|savings?)", desc, re.IGNORECASE)
                        pct = int(pct_m.group(1)) if pct_m else None
                        if pct and 5 <= pct <= 75:
                            register_store_promo(brand, code, pct=pct, source="official")
        except Exception as e:
            logger.warning("⚠️ Rakuten Coupon API error: %s", e)

        if not include_products:
            return deals

        # 2. Official Product Search API -> search by OUR brands with a rotating page + keyword cursor
        #    so every brand & advertiser (Finish Line, JD Sports, Famous Footwear, Bloomingdale's) gets scanned evenly even under 429s,
        #    then merge all size variants of one model into a single card with a size list.
        groups: dict[str, dict] = {}
        rate_limited = False
        n_kw = len(RAKUTEN_BRAND_KEYWORDS)
        start_kw_idx = (RAKUTEN_KW_CURSOR % n_kw) if n_kw else 0
        for step in range(n_kw):
            if rate_limited:
                break
            kw_idx = (start_kw_idx + step) % n_kw
            kw = RAKUTEN_BRAND_KEYWORDS[kw_idx]
            start_page = RAKUTEN_PAGE_CURSOR.get(kw, 1)
            next_page = start_page
            for page in range(start_page, start_page + RAKUTEN_PAGES_PER_CYCLE):
                try:
                    async with sess.get(
                        f"https://api.linksynergy.com/productsearch/1.0?keyword={quote_plus(kw)}&max=100&pagenumber={page}",
                        headers=headers,
                        timeout=aiohttp.ClientTimeout(total=25),
                    ) as pr:
                        if pr.status == 429:
                            logger.warning("⚠️ Rakuten ProductSearch rate limit (429) на %s — продолжим со следующего бренда в следующем цикле", kw)
                            rate_limited = True
                            break
                        if pr.status != 200:
                            next_page = 1
                            break
                        root = ET.fromstring(await pr.text())
                    try:
                        total_pages = int((root.findtext("TotalPages") or "1").strip())
                    except ValueError:
                        total_pages = 1
                    for it in root.findall(".//item"):
                        _rakuten_collect_item(it, groups)
                    next_page = page + 1
                    if next_page > total_pages:
                        next_page = 1
                        break
                except Exception as e:
                    logger.warning("⚠️ Rakuten ProductSearch (%s p%d) error: %s", kw, page, e)
                    break
                finally:
                    await asyncio.sleep(0.7)
            RAKUTEN_PAGE_CURSOR[kw] = next_page
            RAKUTEN_KW_CURSOR = (kw_idx + 1) % n_kw

        for g in groups.values():
            best = g["best"]
            if best["disc"] < MIN_DISCOUNT_PCT:
                continue
            if best["sale"] <= 2.0 or best["disc"] > 88:
                continue
            sizes_sorted = sort_rakuten_sizes(g["sizes"])
            did = g["deal_id"]
            if did in seen_ids:
                continue
            seen_ids.add(did)
            deals.append({
                "deal_id": did,
                "store": f"{g['merchant']} (Rakuten)",
                "brand": g["brand"],
                "title": g["title"][:140],
                "price": f"${best['sale']:.2f}",
                "orig_price": f"${best['reg']:.2f}",
                "discount_pct": best["disc"],
                "url": best["url"],
                "image_url": best["img"],
                "sizes": sizes_sorted,
                "feed_note": "rakuten",
            })
        if deals:
            merchant_counts = Counter(d["store"] for d in deals)
            logger.info("🎯 Rakuten API: найдено %d скидок по мерчантам: %s", len(deals), dict(merchant_counts))
    except Exception as e:
        logger.warning("⚠️ Rakuten API error: %s", e)
    finally:
        if close_after:
            await sess.close()
    return deals


EBAY_OFFICIAL_SELLERS: list[tuple[str, str, str | None, int]] = [
    ("joesnewbalanceoutlet", "eBay • Joe's NB Outlet", "New Balance", 2),
    ("adidas_official", "eBay • Adidas Official", "Adidas", 2),
    ("asicsamerica", "eBay • ASICS Official", "Asics", 1),
    ("officialcolumbiasportswear", "eBay • Columbia Official", "Columbia", 1),
    ("officialcrocs", "eBay • Crocs Official", "Crocs", 1),
    # Last-resort only (paid ~$7 US ship factored into landed cost & requires score >= 68!)
    ("bhfo", "eBay • BHFO Outlet", None, 1),
]
# High-velocity $0-shipping eBay official outlets polled every 10 min with sort=newlyListed (1-10 min after drop!)
FAST_EBAY_SELLERS: list[tuple[str, str, str | None, int]] = [
    ("joesnewbalanceoutlet", "eBay • Joe's NB Outlet", "New Balance", 1),
    ("adidas_official", "eBay • Adidas Official", "Adidas", 1),
    ("asicsamerica", "eBay • ASICS Official", "Asics", 1),
]
EBAY_PAGE_CURSOR: dict[str, int] = {}
_EBAY_TOKEN_CACHE: dict[str, object] = {"token": None, "exp": 0.0}


async def _get_ebay_oauth_token(sess: aiohttp.ClientSession) -> str | None:
    if not (EBAY_CLIENT_ID and EBAY_CLIENT_SECRET):
        return None
    now = time.time()
    if _EBAY_TOKEN_CACHE.get("token") and now < float(_EBAY_TOKEN_CACHE.get("exp") or 0):
        return _EBAY_TOKEN_CACHE["token"]
    b64 = base64.b64encode(f"{EBAY_CLIENT_ID}:{EBAY_CLIENT_SECRET}".encode()).decode()
    try:
        async with sess.post(
            "https://api.ebay.com/identity/v1/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "scope": "https://api.ebay.com/oauth/api_scope",
            },
            headers={
                "Authorization": f"Basic {b64}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            if resp.status != 200:
                logger.warning("⚠️ eBay OAuth HTTP %s: %s", resp.status, (await resp.text())[:200])
                return None
            data = await resp.json()
            tok = data.get("access_token")
            ttl = int(data.get("expires_in") or 7200)
            if tok:
                _EBAY_TOKEN_CACHE["token"] = tok
                _EBAY_TOKEN_CACHE["exp"] = now + max(300, ttl - 120)
            return tok
    except Exception as e:
        logger.warning("⚠️ eBay OAuth error: %s", e)
        return None


async def scan_ebay_browse_api(
    newly_listed: bool = False,
    sellers_override: list[tuple[str, str, str | None, int]] | None = None,
) -> list[dict]:
    """Fetch discounted official US outlet listings via eBay Browse API ($0, 5k calls/day, 0% 403)."""
    if not (EBAY_CLIENT_ID and EBAY_CLIENT_SECRET):
        return []
    deals: list[dict] = []
    seen_ids: set[str] = set()
    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    sellers_list = sellers_override if sellers_override is not None else EBAY_OFFICIAL_SELLERS
    try:
        token = await _get_ebay_oauth_token(sess)
        if not token:
            return []
        headers = {
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
            "X-EBAY-C-ENDUSERCTX": "contextualLocation=country=US,zip=19720",
        }
        page_size = 60 if newly_listed else 100
        for seller, store_label, default_brand, pages_per_run in sellers_list:
            cur_offset = 0 if newly_listed else EBAY_PAGE_CURSOR.get(seller, 0)
            run_pages = 1 if newly_listed else pages_per_run
            total_avail = 0
            for _ in range(run_pages):
                cond_part = ",conditions:{NEW}"
                price_part = f",price:[3..{int(RESALE_CUSTOMS_MAX_USD)}],priceCurrency:USD"
                params = {
                    "category_ids": "11450",
                    "filter": f"sellers:{{{seller}}},buyingOptions:{{FIXED_PRICE}}{cond_part}{price_part}",
                    "limit": str(page_size),
                    "offset": str(cur_offset),
                }
                if newly_listed:
                    params["sort"] = "newlyListed"
                try:
                    async with sess.get(
                        "https://api.ebay.com/buy/browse/v1/item_summary/search",
                        params=params,
                        headers=headers,
                        timeout=aiohttp.ClientTimeout(total=20),
                    ) as resp:
                        if resp.status != 200:
                            logger.warning("⚠️ eBay Browse [%s] HTTP %s", seller, resp.status)
                            break
                        data = await resp.json()
                except Exception as e:
                    logger.warning("⚠️ eBay Browse [%s] error: %s", seller, e)
                    break

                total_avail = int(data.get("total") or 0)
                items = data.get("itemSummaries") or []
                if not items:
                    cur_offset = 0
                    break

                for it in items:
                    got_seller = ((it.get("seller") or {}).get("username") or "").strip().lower()
                    if got_seller != seller.lower():
                        continue
                    title = (it.get("title") or "").strip()
                    if not title or STOP_WORDS_REGEX.search(title):
                        continue

                    brand = default_brand or find_matched_brand(title)
                    if not brand:
                        continue
                    if RESALE_STRICT_MODE and brand in RESALE_EXCLUDED_BRANDS:
                        continue

                    price_obj = it.get("price") or {}
                    if (price_obj.get("currency") or "USD").upper() != "USD":
                        continue
                    try:
                        sale_val = float(price_obj.get("value") or 0)
                    except (TypeError, ValueError):
                        continue
                    if sale_val <= 1.0 or sale_val > RESALE_CUSTOMS_MAX_USD:
                        continue

                    mp = it.get("marketingPrice") or {}
                    orig_val = None
                    disc = None
                    try:
                        if (mp.get("originalPrice") or {}).get("value"):
                            orig_val = float(mp["originalPrice"]["value"])
                    except (TypeError, ValueError):
                        orig_val = None
                    try:
                        if mp.get("discountPercentage"):
                            disc = int(round(float(mp["discountPercentage"])))
                    except (TypeError, ValueError):
                        disc = None
                    if disc is None and orig_val and orig_val > sale_val:
                        disc = int(round((orig_val - sale_val) / orig_val * 100))

                    # Joe's NB Outlet / BHFO / ASICS often list deep outlet prices without eBay marketingPrice strikethrough!
                    is_hype = bool(HYPE_MODEL_RE.search(title))
                    allow_no_msrp = (
                        disc is None
                        and seller in ("joesnewbalanceoutlet", "bhfo", "asicsamerica", "officialcrocs", "officialcolumbiasportswear")
                        and ((is_hype and sale_val <= 82.0) or sale_val <= 28.0)
                    )
                    if not allow_no_msrp:
                        if not disc or disc < MIN_DISCOUNT_PCT or disc > 92:
                            continue

                    # Early filter on youth/teen, basketball/NBA, pure running shoes & dead micro single-size titles (KEEP US 13-15!)
                    cat = detect_deal_category(title)
                    if is_youth_or_kids_item(title=title, category=cat):
                        continue
                    if is_basketball_shoe(title=title):
                        continue
                    if cat != "footwear" and is_nba_fan_apparel(title=title):
                        continue
                    if cat == "footwear" and is_pure_running_shoe(title=title):
                        continue
                    sz_info = analyze_resale_sizes(None, title=title, category=cat)
                    if sz_info.get("dead_size_only"):
                        continue

                    # Filter dress shoes from fashion liquidator BHFO
                    if seller == "bhfo" and brand in ZAPPOS_NO_DRESS_SHOE_BRANDS and cat == "footwear":
                        if not ATHLETIC_SHOE_HINT_RE.search(title):
                            continue

                    raw_url = (it.get("itemWebUrl") or "").strip()
                    if not raw_url:
                        continue
                    clean_url = raw_url.split("?", 1)[0]
                    item_id = str(it.get("legacyItemId") or it.get("itemId") or clean_url).strip()
                    deal_id = f"ebay:{seller}:{item_id}"
                    if deal_id in seen_ids:
                        continue
                    seen_ids.add(deal_id)

                    img = ((it.get("image") or {}).get("imageUrl") or "").strip()
                    if img:
                        img = re.sub(r"/s-l\d+\.(jpg|jpeg|png|webp)$", r"/s-l1600.\1", img, flags=re.I)

                    deals.append({
                        "deal_id": deal_id,
                        "store": store_label,
                        "brand": brand,
                        "title": title,
                        "price": f"${sale_val:.2f}",
                        "orig_price": f"${orig_val:.2f}" if (orig_val and orig_val > sale_val) else None,
                        "discount_pct": disc,
                        "url": clean_url,
                        "image_url": img or None,
                        "is_fresh_drop": newly_listed,
                        "last_resort": (seller == "bhfo"),
                    })

                cur_offset += page_size
                if cur_offset >= min(total_avail, 1000):
                    cur_offset = 0
                    break
                await asyncio.sleep(0.3)

            if not newly_listed:
                EBAY_PAGE_CURSOR[seller] = cur_offset
    finally:
        if close_after:
            await sess.close()
    return deals


ACCESSORY_PRIORITY_RE = re.compile(
    r"\b(?:socks?|cap|caps|hat|hats|beanie|belt|gloves?|scarf|headband|wristband|lanyard)\b",
    re.IGNORECASE,
)

_IN_FLIGHT_DEAL_IDS: set[str] = set()
_BRAND_RESCAN_TS: dict[str, float] = {}


def _root_store_key(store: str, url: str = "") -> str:
    """Group multi-collection storefronts (16 ShopSimon collections, Shoebacca) under one root store key for fair slot caps."""
    s = (store or "").strip().lower()
    u = (url or "").strip().lower()
    if s.startswith("shopsimon") or "shop.simon.com" in u:
        return "shopsimon"
    if "shoebacca" in s or "shoebacca.com" in u:
        return "shoebacca"
    if "nordstromrack" in s or "nordstromrack.com" in u:
        return "nordstromrack"
    return s


_PRICE_SNAPSHOT_CACHE: dict[str, tuple[float, float]] = {}


def _resolve_active_promo_for_direct_deal(deal: dict) -> dict | None:
    """Resolve active promo dict for a direct deal from deal['promo'] or ACTIVE_STORE_PROMOS."""
    now_ts = time.time()
    title = deal.get("title") or ""
    target_link = deal.get("url") or ""
    item_gender = _detect_item_gender(title, target_link)

    def _matches_gender(p: dict) -> bool:
        p_gender = p.get("gender_scope") or _detect_promo_gender_scope(p.get("code"))
        if not p_gender:
            return True
        return item_gender == p_gender

    active_p = deal.get("promo")
    if isinstance(active_p, dict):
        p_ts = active_p.get("ts")
        if (p_ts is None or (now_ts - float(p_ts or 0)) < PROMO_TTL_SECONDS) and _matches_gender(active_p):
            if active_p.get("pct") or (active_p.get("fixed") and (active_p.get("fixed_cur") or "").upper() == "USD"):
                return active_p
    store = deal.get("store") or ""
    store_key = re.sub(r"\.(com|us|net|org)$", "", store.lower()).strip()
    if store_key:
        sp = ACTIVE_STORE_PROMOS.get(store_key)
        if sp and (now_ts - float(sp.get("ts") or 0)) < PROMO_TTL_SECONDS and _matches_gender(sp):
            return sp
    brand = (deal.get("brand") or "").strip()
    if brand and is_official_brand_url(brand, target_link):
        bp = ACTIVE_STORE_PROMOS.get(brand.lower())
        if bp and (now_ts - float(bp.get("ts") or 0)) < PROMO_TTL_SECONDS and _matches_gender(bp):
            return bp
    return active_p if (isinstance(active_p, dict) and _matches_gender(active_p)) else None


def _resolve_direct_deal_effective_price(
    deal: dict,
    base_price_str: str | None = None,
    base_disc: int | None = None,
) -> tuple[str, int | None, dict | None]:
    """Return (eval_price_str, eval_disc, active_p) with active % or USD fixed promo applied."""
    raw_price = base_price_str if base_price_str is not None else (deal.get("price") or "")
    raw_disc = base_disc if base_disc is not None else (deal.get("discount_pct") or None)
    active_p = _resolve_active_promo_for_direct_deal(deal)
    base_usd = price_to_usd(raw_price)
    if not base_usd or base_usd <= 0:
        return raw_price, raw_disc, active_p
    eff_usd = base_usd
    promo_applied = False
    if active_p and (active_p.get("source") or "").strip().lower() != "авто в цене":
        try:
            pct_val = int(active_p.get("pct") or 0)
        except (TypeError, ValueError):
            pct_val = 0
        try:
            fixed_val = float(active_p.get("fixed") or 0)
        except (TypeError, ValueError):
            fixed_val = 0.0
        if 1 <= pct_val <= 80:
            eff_usd = round(base_usd * (1.0 - pct_val / 100.0), 2)
            promo_applied = True
        elif fixed_val > 0 and (active_p.get("fixed_cur") or "").upper() == "USD" and base_usd > fixed_val:
            eff_usd = round(base_usd - fixed_val, 2)
            promo_applied = True
    eff_str = f"${eff_usd:.2f}" if promo_applied else raw_price
    eff_d = raw_disc
    orig_u = price_to_usd(deal.get("orig_price"))
    if orig_u and orig_u > eff_usd:
        eff_d = int(round((orig_u - eff_usd) / orig_u * 100))
    return eff_str, eff_d, active_p


def _annotate_price_drop_or_glitch(
    d: dict,
    eval_price_str: str | None = None,
    eval_disc: int | None = None,
) -> None:
    """Detect sudden >=25% (>= $5) in-memory price drops or extreme >=75% <= $25 steals using post-promo price."""
    did = d.get("deal_id") or ""
    if eval_price_str is None:
        eval_price_str, eval_disc, _ = _resolve_direct_deal_effective_price(d)
    cur_usd = price_to_usd(eval_price_str)
    if not did or cur_usd is None or cur_usd <= 0:
        return
    prev = _PRICE_SNAPSHOT_CACHE.get(did)
    if prev and cur_usd <= prev[0] * 0.75 and (prev[0] - cur_usd) >= 5.0:
        d["is_price_glitch"] = True
        d["flash_drop_from"] = f"${prev[0]:.2f}"
        d["flash_drop_pct"] = int(round((prev[0] - cur_usd) / prev[0] * 100))
    st_root = _root_store_key(d.get("store") or "", d.get("url") or "")
    eff_disc = eval_disc if eval_disc is not None else (d.get("discount_pct") or 0)
    if st_root != "nordstromrack" and eff_disc >= 75 and cur_usd <= 25.0:
        d["is_price_glitch"] = True
    _PRICE_SNAPSHOT_CACHE[did] = (cur_usd, time.time())
    if len(_PRICE_SNAPSHOT_CACHE) > 15000:
        oldest_keys = sorted(_PRICE_SNAPSHOT_CACHE.items(), key=lambda kv: kv[1][1])[:3000]
        for k, _ in oldest_keys:
            _PRICE_SNAPSHOT_CACHE.pop(k, None)


def _rank_direct_deal_for_resale(d: dict) -> tuple[int, int, int, int]:
    """Compute sort key prioritizing price drops/glitches, then highest UA Resale Score using post-promo price."""
    eval_price_str, eval_disc, _ = _resolve_direct_deal_effective_price(d)
    _annotate_price_drop_or_glitch(d, eval_price_str=eval_price_str, eval_disc=eval_disc)
    ev = evaluate_resale_deal(
        title=d.get("title") or "",
        brand=d.get("brand"),
        price_str=eval_price_str,
        orig_price_str=d.get("orig_price"),
        discount_pct=eval_disc,
        flag=f"🇺🇸 [США / US] • {d.get('store') or ''}",
        sizes=d.get("sizes"),
        url=d.get("url") or "",
        store=d.get("store") or "",
        product_type=d.get("product_type") or "",
        last_resort=bool(d.get("last_resort")),
        ranking_mode=True,
    )
    d["_resale_score"] = ev["score"]
    d["_resale_ok"] = ev["ok"]
    return (
        1 if ev["ok"] else 0,
        1 if d.get("is_price_glitch") else 0,
        ev["score"],
        eval_disc or 0,
    )


async def _publish_ranked_direct_batch(
    all_deals: list[dict],
    max_total: int,
    max_per_store: int = MAX_DIRECT_PER_STORE,
    max_per_brand: int = MAX_DIRECT_PER_BRAND,
) -> tuple[int, int]:
    """Notify personal tracker matches, rank batch by price-glitch + UA Resale Score, and publish top non-duplicate steals."""
    for d in all_deals:
        eval_price_str, eval_disc, _ = _resolve_direct_deal_effective_price(d)
        await notify_tracked_item_matches(
            title=d.get("title") or "",
            brand=d.get("brand") or "",
            price=eval_price_str or d.get("price") or "",
            url=d.get("url") or "",
            store=d.get("store") or "US Store",
            image_url=d.get("image_url"),
            orig_price=d.get("orig_price"),
            discount_pct=eval_disc if eval_disc is not None else d.get("discount_pct"),
        )
    all_deals.sort(key=_rank_direct_deal_for_resale, reverse=True)
    qualified = [d for d in all_deals if d.get("_resale_ok")]

    posted = 0
    store_posted: Counter[str] = Counter()
    brand_posted: Counter[str] = Counter()
    for d in qualified:
        is_glitch = bool(d.get("is_price_glitch"))
        effective_max = (max_total + 2) if is_glitch else max_total
        if posted >= effective_max:
            if not is_glitch:
                continue
            break
        did = d.get("deal_id") or ""
        if did in _IN_FLIGHT_DEAL_IDS:
            continue
        st_key = _root_store_key(d.get("store") or "", d.get("url") or "")
        br_key = (d.get("brand") or "").lower()
        store_cap = max_per_store
        if st_key == "shopsimon":
            store_cap = min(max_per_store, 3 if max_total <= 8 else 4)
        elif st_key == "shoebacca":
            store_cap = min(max_per_store, 2 if max_total <= 8 else 3)
        elif st_key == "nordstromrack":
            store_cap = min(max_per_store, 2)
        if not is_glitch and (store_posted[st_key] >= store_cap or brand_posted[br_key] >= max_per_brand):
            continue
        _IN_FLIGHT_DEAL_IDS.add(did)
        try:
            if await publish_direct_deal(d):
                posted += 1
                store_posted[st_key] += 1
                brand_posted[br_key] += 1
        finally:
            _IN_FLIGHT_DEAL_IDS.discard(did)
    return len(qualified), posted


async def _trigger_brand_flash_rescan(brand: str) -> None:
    """Immediately scan relevant $0/$50-shipping US stores when an email promo or flash sale launches for a core brand."""
    b_low = (brand or "").strip().lower()
    if not b_low or not CHANNEL_ID:
        return
    now_ts = time.time()
    if now_ts - _BRAND_RESCAN_TS.get(b_low, 0.0) < 900:
        return
    _BRAND_RESCAN_TS[b_low] = now_ts
    try:
        coros = []
        if b_low == "levi's":
            coros.append(scan_levis_sale(fast_only=False))
            coros.append(scan_zappos_family_sale("www.6pm.com", "6pm.com • NEW", "6pm", sort_mode="isNew/desc/", terms_override=["levis"], fresh_tag=True))
        elif b_low in ("nike", "jordan"):
            coros.append(scan_nike_sale())
            nk_stores = [st for st in FAST_SHOPIFY_STORES if st[4] == "Nike"]
            if nk_stores:
                coros.append(scan_shopify_stores_sale(stores_subset=nk_stores, limit_per_store=80, use_cursor=False, fresh_tag=True))
        elif b_low == "new balance":
            coros.append(scan_ebay_browse_api(newly_listed=True, sellers_override=[("joesnewbalanceoutlet", "eBay • Joe's NB Outlet", "New Balance", 1)]))
            nb_stores = [st for st in FAST_SHOPIFY_STORES if st[4] == "New Balance" or st[1] == "shoebacca"]
            if nb_stores:
                coros.append(scan_shopify_stores_sale(stores_subset=nb_stores, limit_per_store=80, use_cursor=False, fresh_tag=True))
        elif b_low in ("asics", "on running", "mizuno", "hoka", "salomon"):
            term = b_low.replace("'", "")
            coros.append(scan_zappos_family_sale("www.6pm.com", "6pm.com • NEW", "6pm", sort_mode="isNew/desc/", terms_override=[term], fresh_tag=True))
            matching_shop = [st for st in FAST_SHOPIFY_STORES if (st[4] or "").lower() == b_low or st[1] == "shoebacca"]
            if matching_shop:
                coros.append(scan_shopify_stores_sale(stores_subset=matching_shop[:2], limit_per_store=80, use_cursor=False, fresh_tag=True))
            if b_low == "asics":
                coros.append(scan_ebay_browse_api(newly_listed=True, sellers_override=[("asicsamerica", "eBay • ASICS Official", "Asics", 1)]))
        else:
            term = b_low.replace("'", "")
            coros.append(scan_zappos_family_sale("www.6pm.com", "6pm.com • NEW", "6pm", sort_mode="isNew/desc/", terms_override=[term], fresh_tag=True))
            matching_shop = [st for st in SHOPIFY_SALE_STORES if (st[4] or "").lower() == b_low]
            if matching_shop:
                coros.append(scan_shopify_stores_sale(stores_subset=matching_shop[:3], limit_per_store=80, use_cursor=False, fresh_tag=True))

        if not coros:
            return
        batches = await asyncio.gather(*coros, return_exceptions=True)
        merged: list[dict] = []
        for b in batches:
            if isinstance(b, list):
                merged.extend(b)
        if merged:
            q_cnt, p_cnt = await _publish_ranked_direct_batch(merged, max_total=6, max_per_store=4, max_per_brand=6)
            logger.info("⚡ Авто-рескан по промо [%s]: собрано %d -> прошли %d -> опубликовано %d", brand, len(merged), q_cnt, p_cnt)
    except Exception as e:
        logger.warning("⚠️ Ошибка авто-рескана [%s]: %s", brand, e)


async def run_fast_flash_radar():
    """High-speed Fast-Lane radar (3m eBay/Shopify, 6m 6pm/Levi's/Nike newest, 9m Nike promo watch) catching fresh drops before buyers strip sizes."""
    await asyncio.sleep(25)
    cycle = 0
    while True:
        try:
            cycle += 1
            ebay_task = scan_ebay_browse_api(newly_listed=True, sellers_override=FAST_EBAY_SELLERS)
            shop_task = scan_shopify_stores_sale(
                stores_subset=FAST_SHOPIFY_STORES,
                limit_per_store=50,
                use_cursor=False,
                fresh_tag=True,
            )
            # Every 2nd cycle (~6 min) also poll 6pm New Arrivals, Levi's auto-cart, and Nike newest shoes page 1
            if cycle % 2 == 1:
                sixpm_task = scan_zappos_family_sale(
                    "www.6pm.com",
                    "6pm.com • NEW",
                    "6pm",
                    sort_mode="isNew/desc/",
                    terms_override=FAST_SIXPM_BRANDS,
                    fresh_tag=True,
                )
                levis_task = scan_levis_sale(fast_only=True)
                nike_fast_task = scan_nike_sale(fast_only=True)
                nr_fast_task = scan_nordstromrack_sale(fast_only=True)
                ebay_new, shop_new, sixpm_new, levis_new, nike_fast, nr_new = await asyncio.gather(
                    ebay_task, shop_task, sixpm_task, levis_task, nike_fast_task, nr_fast_task
                )
            else:
                ebay_new, shop_new = await asyncio.gather(ebay_task, shop_task)
                sixpm_new, levis_new, nike_fast, nr_new = [], [], [], []

            # Every 3rd fast cycle (~9 min) also check Nike promo banner for instant Flash Sale start detection
            nike_promo_deals: list[dict] = []
            if cycle % 3 == 1:
                old_nk_code = (ACTIVE_STORE_PROMOS.get("nike") or {}).get("code")
                nk_p = await fetch_nike_active_promo()
                if nk_p and nk_p.get("code") and nk_p.get("code") != old_nk_code:
                    nike_promo_deals = await scan_nike_sale(fast_only=False)

            nike_fresh_deals = nike_fast + nike_promo_deals
            all_fast = ebay_new + sixpm_new + shop_new + levis_new + nike_fresh_deals + nr_new
            q_cnt, posted = await _publish_ranked_direct_batch(
                all_fast,
                max_total=MAX_FAST_PER_CYCLE,
                max_per_store=3,
                max_per_brand=4,
            )
            logger.info(
                "⚡ Fast-Lane радар (%dм): всего %d -> прошли %d (eBayNew:%d, 6pmNew:%d, CoreShopify:%d, Levi's:%d, Nike:%d, NRNew:%d), опубликовано %d",
                max(1, FAST_FLASH_INTERVAL // 60),
                len(all_fast), q_cnt, len(ebay_new), len(sixpm_new), len(shop_new), len(levis_new), len(nike_fresh_deals), len(nr_new), posted,
            )
        except Exception as e:
            logger.error("⚠️ Ошибка Fast-Lane радара: %s", e)
        await asyncio.sleep(FAST_FLASH_INTERVAL)


async def run_direct_store_radar():
    """Periodically scan official $0/$50-shipping US Sale/Clearance catalogs ranked strictly by UA Resale Score."""
    await asyncio.sleep(90)
    while True:
        try:
            nike_deals, levis_deals, shopify_deals, sixpm_deals, zappos_deals, crocs_deals, mizuno_deals, nr_deals, impact_deals, rakuten_deals, ebay_deals = await asyncio.gather(
                scan_nike_sale(),
                scan_levis_sale(),
                scan_shopify_stores_sale(),
                scan_zappos_family_sale("www.6pm.com", "6pm.com", "6pm"),
                scan_zappos_family_sale("www.zappos.com", "Zappos.com", "zappos"),
                scan_crocs_sale(),
                scan_mizuno_sale(),
                scan_nordstromrack_sale(),
                scan_impact_api(),
                scan_rakuten_api(),
                scan_ebay_browse_api(),
            )
            all_direct = (
                nike_deals + levis_deals + shopify_deals + sixpm_deals + zappos_deals
                + crocs_deals + mizuno_deals + nr_deals + impact_deals + rakuten_deals + ebay_deals
            )
            q_cnt, posted = await _publish_ranked_direct_batch(
                all_direct,
                max_total=MAX_DIRECT_PER_CYCLE,
                max_per_store=MAX_DIRECT_PER_STORE,
                max_per_brand=MAX_DIRECT_PER_BRAND,
            )
            logger.info(
                "🛍 Прямой сканер US-магазинов: всего %d -> прошли Resale-фильтр %d (Nike:%d, Levi's:%d, ShopSimon/Shoebacca:%d, 6pm:%d, Zappos:%d, Crocs:%d, Mizuno:%d, NordstromRack:%d, Impact:%d, eBay:%d), опубликовано %d",
                len(all_direct), q_cnt, len(nike_deals), len(levis_deals), len(shopify_deals), len(sixpm_deals), len(zappos_deals), len(crocs_deals), len(mizuno_deals), len(nr_deals), len(impact_deals), len(ebay_deals), posted,
            )
        except Exception as e:
            logger.error("⚠️ Ошибка прямого сканера US-магазинов: %s", e)
        await asyncio.sleep(DIRECT_RADAR_INTERVAL)


SERPER_SHOPPING_QUERIES: list[tuple[str, str]] = [
    ("Levi's Jeans Sale", "levis 501 OR 505 OR 511 OR 514 jeans clearance sale"),
    ("Nike Lifestyle/GTX", "nike vomero 5 OR p-6000 OR dunk low OR air max gore-tex sale"),
    ("Calvin Klein Sale", "calvin klein t-shirt OR hoodie OR jeans OR jacket OR bag sale"),
    ("Joe's NB Lifestyle/GTX", "new balance 9060 OR 2002r gore-tex OR 1906r cordura OR 574 joes outlet sale"),
    ("ASICS/Mizuno Lifestyle", "asics gel kayano 14 OR gel nyc OR gel 1130 OR mizuno wave mujin gore-tex sale"),
    ("Salomon/On/Hoka Trail", "salomon xt-6 gore-tex OR on cloudtilt OR on cloudvista waterproof OR hoka tor ultra sale"),
    ("Adidas / UA Deals", "adidas samba OR gazelle OR spezial OR terrex gore-tex OR under armour project rock sale"),
    ("Puma Lifestyle/Sale", "puma speedcat OR palermo OR suede OR hoodie OR jacket sale clearance"),
    ("Armani / Lacoste / Boss", "armani exchange OR lacoste polo OR hugo boss t-shirt cap sale"),
    ("TNF / UGG / Timberland", "the north face nuptse OR ugg tasman OR timberland 6 inch gore-tex sale"),
]
_SERPER_QUERY_CURSOR = 0
SERPER_QUERIES_PER_CYCLE = 5

SERPER_ALLOWED_SOURCES: tuple[str, ...] = (
    "levi",
    "nike",
    "calvin klein",
    "lacoste",
    "adidas",
    "puma",
    "joe's new balance",
    "joes new balance",
    "new balance",
    "the north face",
    "under armour",
    "armani",
    "hugo boss",
    "boss",
    "mizuno",
    "on running",
    "shopsimon",
    "shop simon",
    "nordstrom",
    "6pm",
    "zappos",
    "sierra",
    "rei",
    "backcountry",
    "kate spade",
    "polo ralph lauren",
    "ralph lauren",
    "timberland",
    "columbia",
    "ugg",
    "asics",
    "hoka",
    "salomon",
    "shoebacca",
    "dsw",
    "crocs",
    "evo",
    "al's",
    "als sporting",
    "steep & cheap",
    "steepandcheap",
    "shoe carnival",
)

CROSS_SEARCH_ALLOWED_SOURCES: tuple[str, ...] = SERPER_ALLOWED_SOURCES + (
    "gap",
    "old navy",
    "converse",
    "tommy hilfiger",
    "champs",
    "dick's",
    "dicks sporting",
    "famous footwear",
    "bloomingdale",
    "macy",
    "kohl",
    "urban outfitters",
    "j.crew",
    "jcrew",
    "amazon",
)


def resolve_serper_link(source: str, title: str, raw_link: str) -> str:
    """Google Shopping US overlay links (?ibp=oshop) fail from Ukraine IP; map them to direct store search URLs."""
    if raw_link and "google.com/search" not in raw_link.lower():
        return raw_link
    q = quote_plus(title[:90])
    s = (source or "").lower()
    if "nike" in s:
        return f"https://www.nike.com/w?q={q}"
    if "puma" in s:
        return f"https://us.puma.com/us/en/search?q={q}"
    if "levi" in s:
        return f"https://www.levi.com/US/en_US/search/{q}"
    if "adidas" in s:
        return f"https://www.adidas.com/us/search?q={q}"
    if "calvin klein" in s:
        return f"https://www.calvinklein.us/en/search?q={q}"
    if "lacoste" in s:
        return f"https://www.lacoste.com/us/search/?q={q}"
    if "armani exchange" in s:
        return f"https://www.armaniexchange.com/us/search?q={q}"
    if "armani" in s:
        return f"https://www.armani.com/en-us/search?q={q}"
    if "hugo boss" in s or s == "boss":
        return f"https://www.hugoboss.com/us/search?q={q}"
    if "joe's new balance" in s or "joes new balance" in s:
        return f"https://www.joesnewbalanceoutlet.com/search/?q={q}"
    if "new balance" in s:
        return f"https://www.newbalance.com/search/?q={q}"
    if "running warehouse" in s:
        return f"https://www.runningwarehouse.com/searchshoe.html?searchtext={q}"
    if "relaygoods" in s:
        return f"https://relaygoods.com/search?q={q}"
    if "fit2run" in s:
        return f"https://www.fit2run.com/search?q={q}"
    if "shopwss" in s:
        return f"https://www.shopwss.com/search?q={q}"
    if "bluefly" in s:
        return f"https://www.bluefly.com/search?q={q}"
    if "mizuno" in s:
        return f"https://usa.mizuno.com/search?q={q}"
    if "north face" in s:
        return f"https://www.thenorthface.com/en-us/search/product?q={q}"
    if "under armour" in s:
        return f"https://www.underarmour.com/en-us/search/?q={q}"
    if "jd sports" in s:
        return f"https://www.jdsports.com/store/browse/search?q={q}"
    if "simon" in s:
        return f"https://shop.simon.com/search?q={q}"
    if "evo" in s:
        return f"https://www.evo.com/shop?text={q}"
    if "al's" in s or "als sporting" in s:
        return f"https://www.als.com/s?q={q}"
    if "steep" in s:
        return f"https://www.steepandcheap.com/Store/catalog/search.jsp?q={q}"
    if "shoe carnival" in s:
        return f"https://www.shoecarnival.com/search?q={q}"
    if "coach outlet" in s:
        return f"https://www.coachoutlet.com/search?q={q}"
    if "coach" in s:
        return f"https://www.coach.com/search?q={q}"
    if "michael kors" in s:
        return f"https://www.michaelkors.com/search/?q={q}"
    if "kate spade" in s:
        return f"https://www.katespadeoutlet.com/search?q={q}"
    if "ralph lauren" in s:
        return f"https://www.ralphlauren.com/search?q={q}"
    if "carhartt" in s:
        return f"https://www.carhartt.com/search?text={q}"
    if "timberland" in s:
        return f"https://www.timberland.com/en-us/search?q={q}"
    if "columbia" in s:
        return f"https://www.columbia.com/search?q={q}"
    if "nordstrom rack" in s:
        return f"https://www.nordstromrack.com/search?keyword={q}"
    if "nordstrom" in s:
        return f"https://www.nordstrom.com/sr?keyword={q}"
    if "foot locker" in s:
        return f"https://www.footlocker.com/search?query={q}"
    if "champs" in s:
        return f"https://www.champssports.com/search?query={q}"
    if "finish line" in s:
        return f"https://www.finishline.com/store/browse/search?q={q}"
    if "hibbett" in s:
        return f"https://www.hibbett.com/search?q={q}"
    if "dick" in s:
        return f"https://www.dickssportinggoods.com/search/SearchDisplay?searchTerm={q}"
    if "dsw" in s:
        return f"https://www.dsw.com/search?q={q}"
    if "famous footwear" in s:
        return f"https://www.famousfootwear.com/search?q={q}"
    if "shoebacca" in s:
        return f"https://www.shoebacca.com/search?q={q}"
    if "proozy" in s:
        return f"https://www.proozy.com/search?q={q}"
    if "bodega" in s:
        return f"https://bdgastore.com/search?q={q}"
    if "dtlr" in s:
        return f"https://www.dtlr.com/search?q={q}"
    if "sierra" in s:
        return f"https://www.sierra.com/s~{q}/"
    if "rei" in s:
        return f"https://www.rei.com/search?q={q}"
    if "backcountry" in s:
        return f"https://www.backcountry.com/Store/catalog/search.jsp?q={q}"
    if "6pm" in s:
        return f"https://www.6pm.com/search?term={q}"
    if "zappos" in s:
        return f"https://www.zappos.com/search?term={q}"
    if "asics" in s:
        return f"https://www.asics.com/us/en-us/search/?q={q}"
    if "hoka" in s:
        return f"https://www.hoka.com/en/us/search?q={q}"
    if "salomon" in s:
        return f"https://www.salomon.com/en-us/shop/catalogsearch/result/?q={q}"
    if "converse" in s:
        return f"https://www.converse.com/shop/search?q={q}"
    if "ugg" in s:
        return f"https://www.ugg.com/search?q={q}"
    if "gap factory" in s:
        return f"https://www.gapfactory.com/browse/search.do?searchText={q}"
    if "old navy" in s:
        return f"https://oldnavy.gap.com/browse/search.do?searchText={q}"
    if "gap" in s:
        return f"https://www.gap.com/browse/search.do?searchText={q}"
    return f"https://www.google.com/search?q={quote_plus(f'{source} {title[:80]}')}"


async def scan_serper_shopping() -> list[dict]:
    """Query Google Shopping US via Serper.dev (rotating 5 high-margin hype queries per cycle to conserve credits)."""
    global _SERPER_QUERY_CURSOR
    if not SERPER_API_KEY:
        return []
    deals: list[dict] = []
    seen_ids: set[str] = set()
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    n_q = len(SERPER_SHOPPING_QUERIES)
    batch = [SERPER_SHOPPING_QUERIES[(_SERPER_QUERY_CURSOR + i) % n_q] for i in range(min(SERPER_QUERIES_PER_CYCLE, n_q))]
    _SERPER_QUERY_CURSOR = (_SERPER_QUERY_CURSOR + len(batch)) % n_q
    try:
        for label, query in batch:
            try:
                payload = {"q": query, "gl": "us", "hl": "en"}
                async with sess.post(
                    "https://google.serper.dev/shopping",
                    json=payload,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=25),
                ) as r:
                    if r.status != 200:
                        logger.warning("⚠️ Serper Shopping (%s): HTTP %s", label, r.status)
                        continue
                    data = await r.json()
            except Exception as e:
                logger.warning("⚠️ Serper Shopping (%s) error: %s", label, e)
                continue

            for it in data.get("shopping") or []:
                title = (it.get("title") or "").strip()
                price_raw = (it.get("price") or "").strip()
                link = (it.get("link") or "").strip()
                source = (it.get("source") or "Google Shopping US").strip()
                if not title or not price_raw or not link:
                    continue
                src_low = source.lower()
                if "macy" in src_low or not any(ok in src_low for ok in SERPER_ALLOWED_SOURCES):
                    continue
                if STOP_WORDS_REGEX.search(title):
                    continue
                brand = find_matched_brand(title)
                if not brand:
                    continue
                m_p = re.search(r"\$\d+(?:\.\d{2})?", price_raw)
                if not m_p:
                    continue
                cur_str = m_p.group(0)
                cur_val = float(cur_str.replace("$", ""))
                if cur_val <= 3.0:
                    continue
                orig_raw = (it.get("originalPrice") or "").strip()
                orig_str = None
                disc = 0
                if orig_raw:
                    m_o = re.search(r"\$\d+(?:\.\d{2})?", orig_raw)
                    if m_o:
                        orig_val = float(m_o.group(0).replace("$", ""))
                        if orig_val > cur_val:
                            orig_str = m_o.group(0)
                            disc = int(round((orig_val - cur_val) / orig_val * 100))

                flag = f"🇺🇸 [США / US] • {source}"
                ev = evaluate_resale_deal(
                    title=title,
                    brand=brand,
                    price_str=cur_str,
                    orig_price_str=orig_str,
                    discount_pct=disc or None,
                    flag=flag,
                    url=link,
                    store=source,
                )
                if not ev["ok"]:
                    continue

                prod_id = str(it.get("productId") or normalize_url_for_dedup(f"{source}:{title.lower()}"))
                deal_id = f"serper:{prod_id[:80]}"
                if deal_id in seen_ids:
                    continue
                seen_ids.add(deal_id)

                delivery = (it.get("delivery") or "").strip()
                store_label = f"{source} • 🚚 Free US Ship" if "free" in delivery.lower() else source

                deals.append({
                    "deal_id": deal_id,
                    "store": store_label,
                    "brand": brand,
                    "title": title[:140],
                    "price": cur_str,
                    "orig_price": orig_str,
                    "discount_pct": disc,
                    "url": resolve_serper_link(source, title, link),
                    "is_search_link": not (link and "google.com/search" not in link.lower()),
                    "image_url": (it.get("imageUrl") or "").strip() or None,
                    "_resale_score": ev["score"],
                })
            await asyncio.sleep(1)
    finally:
        if close_after:
            await sess.close()
    return deals


async def run_serper_shopping_radar():
    """Run Serper Google Shopping US scan twice a day (every 12h) for rotating high-margin resale hunts."""
    if not SERPER_API_KEY:
        return
    await asyncio.sleep(90)
    while True:
        try:
            deals = await scan_serper_shopping()
            deals.sort(key=lambda d: (d.get("_resale_score") or 0, d.get("discount_pct") or 0), reverse=True)
            for d in deals:
                await notify_tracked_item_matches(
                    title=d.get("title") or "",
                    brand=d.get("brand") or "",
                    price=d.get("price") or "",
                    url=d.get("url") or "",
                    store=d.get("store") or "Google Shopping US",
                    image_url=d.get("image_url"),
                    orig_price=d.get("orig_price"),
                    discount_pct=d.get("discount_pct"),
                )
            posted = 0
            for d in deals:
                if posted >= 12:
                    break
                if await publish_direct_deal(d):
                    posted += 1
            logger.info("🛒 Serper Google Shopping US: найдено %d resale-находок, опубликовано %d", len(deals), posted)
        except Exception as e:
            logger.error("⚠️ Ошибка Serper Shopping радара: %s", e)
        await asyncio.sleep(SERPER_INTERVAL)


# ============================================================
# Personal Tall Athletic Pants Radar (M Tall / L Tall, <= $50)
# ============================================================

TALL_PANTS_INCLUDE_RE = re.compile(
    r"\b(?:sweatpants?|joggers?|track\s*pants?|fleece\s*pants?|training\s*pants?|"
    r"athletic\s*pants?|active(?:wear)?\s*pants?|workout\s*pants?|running\s*pants?|"
    r"sport(?:s|swear)?\s*pants?|gym\s*pants?|stretch\s*tech\s*pants?|"
    r"warm[- ]?up\s*pants?|terry\s*pants?|knit\s*pants?|"
    r"woven\s*pants?|tapered\s*pants?|open[- ]hem\s*pants?|tricot\s*pants?|"
    r"club\s*fleece\s*pants?|tech\s*fleece\s*pants?|cargo\s*joggers?|"
    r"dri[- ]?fit\b.*\bpants?|armour\s*fleece\b.*\bpants?|rival\s*fleece\b.*\bpants?|"
    r"dynamic\s*fleece\b.*\bpants?|baseline\s*fleece\b.*\bpants?|powerblend\b.*\bpants?|"
    r"performance\b.*\bpants?|versatile\s*pants?|tiro\b.*\bpants?|essentials\b.*\bpants?|"
    r"challenger\b.*\bpants?|phenom\b.*\bpants?|unstoppable\b.*\bpants?|"
    r"fleece\b.*\bpants?|tricot\b.*\bpants?)\b",
    re.IGNORECASE,
)

TALL_PANTS_ATHLETIC_STRONG_RE = re.compile(
    r"\b(?:joggers?|sweatpants?|fleece\s*pants?|track\s*pants?|training\s*pants?|"
    r"athletic\s*pants?|active(?:wear)?\s*pants?|workout\s*pants?|running\s*pants?|tricot\s*pants?)\b",
    re.IGNORECASE,
)

TALL_BREADCRUMB_HARD_EXCLUDE_RE = re.compile(
    r"\b(?:pajamas?|pyjamas?|sleepwear|nightwear|jeans?|denim|chinos?|dress\s*pants?|"
    r"khakis?|shorts?|leggings?|tights?|women'?s?|maternity|petite|kids?|boys?|girls?)\b",
    re.IGNORECASE,
)

TALL_PANTS_EXCLUDE_RE = re.compile(
    r"\b(?:jeans?|denim|chino|chinos|khaki|khakis|dress\s*pants?|suit\s*pants?|"
    r"slacks?|trousers?|corduroy|linen|twill|workwear|carpenter|scrubs?|golf|ski|snow\s*pants?|"
    r"herringbone|flight\s*pants?|lived[- ]?in|cargo\s*pants?|utility\s*pants?|fatigue|parachute|"
    r"pleated|tailored|oxford|canvas|duck\s*pants?|chore|overalls?|bib|double[- ]?knee|"
    r"5[- ]?pocket|boot\s*cut|hiking\s*pants?|rain\s*pants?|trekking|convertible\s*pants?|"
    r"adventure\s*pants?|alpinist|keystone\s*pant|fr\s+loose|"
    r"shorts?|leggings?|tights?|capri|cropped|"
    r"pajamas?|pyjamas?|pjs?|p\.j\.s?|sleep|sleepwear|sleeping|lounge|loungewear|lounging|"
    r"nightwear|bedtime|homewear|intimates|jammies|flannel|plaid|tartan|checkered|gingham|"
    r"poplin|satin|silk|long\s*johns?|"
    r"christmas|holiday|festive|santa|grinch|snoopy|peanuts|disney|star\s*wars|marvel|"
    r"matching\s*family|novelty|"
    r"skirt|skort|hoodie|sweatshirt|jacket|vest|parka|coat|tee|t-?shirt|polo|robe|slippers?|"
    r"shoes?|sneakers?|boots?|sandals?|slides?|socks?|boxers?|briefs?|underwear|"
    r"women'?s?|wmns|female|ladies|maternity|petite|bra|bikini|swim|"
    r"501|502|505|510|511|512|514|541|550|559|569)\b",
    re.IGNORECASE,
)

TALL_M_TEXT_RE = re.compile(
    r"(?<![A-Z0-9])(?:"
    r"M\s*[-/]?\s*TALL|MEDIUM\s*[-/]?\s*TALL|MED\s*[-/]?\s*TALL|MD\s*[-/]?\s*TALL|"
    r"M\s*\(TALL\)|TALL\s*[-/]?\s*(?:M|MD|MED|MEDIUM)|"
    r"M/T|M-T|(?<!MOUNT\s)MT(?!\.)|M\s*[-/]?\s*LONG"
    r")(?![A-Z0-9])",
    re.IGNORECASE,
)
TALL_L_TEXT_RE = re.compile(
    r"(?<![A-Z0-9])(?:"
    r"L\s*[-/]?\s*TALL|LARGE\s*[-/]?\s*TALL|LG\s*[-/]?\s*TALL|LRG\s*[-/]?\s*TALL|"
    r"L\s*\(TALL\)|TALL\s*[-/]?\s*(?:L|LG|LRG|LARGE)|"
    r"L/T|L-T|"
    r"(?<!ALPINE\s)(?<!GAMMA\s)(?<!ATOM\s)(?<!CERIUM\s)(?<!BETA\s)(?<!CHOCKSTONE\s)(?<!ULTRA\s)"
    r"LT(?![.\w]|(?:\s+(?:gr[ea]y|blue|green|red|pink|brown|tan|khaki|heather|smoke|bone|crimson|orewood|violet|purple|yellow|orange|silver|gold|ash|slate|olive|weight|wt|pants?|joggers?|jacket|hoodie|fleece)\b))|"
    r"L\s*[-/]?\s*LONG"
    r")(?![A-Z0-9])",
    re.IGNORECASE,
)
TALL_OTHER_ONLY_RE = re.compile(
    r"(?<![A-Z0-9])(?:"
    r"S\s*[-/]?\s*TALL|SM\s*[-/]?\s*TALL|XL\s*[-/]?\s*TALL|XLT|"
    r"2XL\s*[-/]?\s*TALL|2XLT|XXL\s*[-/]?\s*TALL|XXLT|"
    r"3XL\s*[-/]?\s*TALL|3XLT|4XL\s*[-/]?\s*TALL|4XLT|5XL\s*[-/]?\s*TALL|"
    r"TALL\s*[-/]?\s*(?:S|SM|XL|2XL|XXL|3XL|4XL)|2XB|3XB|4XB"
    r")(?![A-Z0-9])",
    re.IGNORECASE,
)

TALL_NIKE_PAGES_BLACK: list[str] = [
    "https://www.nike.com/w/mens-big-tall-black-joggers-sweatpants-90poyzaepf0zau499znik1",
    "https://www.nike.com/w/mens-big-tall-black-pants-and-tights-2kq19z90poyzau499znik1",
]
TALL_NIKE_PAGES_ALL: list[str] = [
    "https://www.nike.com/w/mens-big-tall-joggers-sweatpants-aepf0zau499znik1",
    "https://www.nike.com/w/mens-big-tall-pants-and-tights-2kq19z90poyzau499znik1",
]
TALL_NIKE_PAGES: list[str] = TALL_NIKE_PAGES_BLACK if TALL_ONLY_BLACK else TALL_NIKE_PAGES_ALL

TALL_SERPER_QUERIES_BLACK: list[tuple[str, str]] = [
    ("Under Armour Tall Black", "under armour men tall black sweatpants joggers"),
    ("Adidas Tall Black", "adidas men tall black track pants joggers"),
    ("Puma/NB/TNF Tall Black", "puma new balance north face men tall black joggers sweatpants"),
]
TALL_SERPER_QUERIES_ALL: list[tuple[str, str]] = [
    ("Under Armour Tall", "under armour men tall sweatpants joggers"),
    ("Adidas Tall", "adidas men tall track pants joggers"),
    ("Puma/NB/TNF Tall", "puma new balance north face men tall joggers sweatpants"),
]
TALL_SERPER_QUERIES: list[tuple[str, str]] = TALL_SERPER_QUERIES_BLACK if TALL_ONLY_BLACK else TALL_SERPER_QUERIES_ALL

TALL_BLACK_COLOR_RE = re.compile(
    r"\b(?:black|blk|noir|onyx|jet|caviar|blackout|triple\s*black|true\s*black|pitch\s*black)\b",
    re.IGNORECASE,
)

TALL_SEEN_CACHE: dict[str, float] = {}
_TALL_LAST_SERPER_TS: float = 0.0

TALL_URL_GENDER_EXCLUDE_RE = re.compile(
    r"\b(?:women|womens|wmns|female|ladies|maternity|petite|kids|boys|girls|youth|toddler|baby)\b",
    re.IGNORECASE,
)


def is_tall_black_color(
    title: str = "",
    color_text: str = "",
    url: str = "",
    only_black: bool | None = None,
) -> bool:
    """Return True if Tall color filter is disabled or the item's primary color is Black."""
    enforce_black = TALL_ONLY_BLACK if only_black is None else only_black
    if not enforce_black:
        return True
    if color_text:
        primary = re.split(r"[/,|]", color_text, maxsplit=1)[0].strip()
        return bool(TALL_BLACK_COLOR_RE.search(primary))
    haystack = f"{title} {url.replace('-', ' ').replace('/', ' ')}"
    return bool(TALL_BLACK_COLOR_RE.search(haystack))


def is_tall_athletic_pants(title: str, url: str = "") -> bool:
    """Return True if item looks like men's athletic pants / sweatpants / joggers (excluding jeans, dress pants, pajamas, loungewear, women's, kids)."""
    if not title or STOP_WORDS_REGEX.search(title):
        return False
    if TALL_PANTS_EXCLUDE_RE.search(title):
        return False
    if url:
        url_clean = url.replace("-", " ").replace("/", " ").replace("_", " ")
        if TALL_URL_GENDER_EXCLUDE_RE.search(url_clean) or TALL_PANTS_EXCLUDE_RE.search(url_clean):
            return False
    if not TALL_PANTS_INCLUDE_RE.search(title):
        return False
    # Reject listings that explicitly state only S/XL/2XL/3XL Tall without M Tall or L Tall
    if TALL_OTHER_ONLY_RE.search(title) and not (TALL_M_TEXT_RE.search(title) or TALL_L_TEXT_RE.search(title)):
        return False
    return True


def extract_tall_sizes_from_text(text: str) -> list[str]:
    """Extract canonical M Tall / L Tall mentions from a title or size string."""
    if not text:
        return []
    found: list[str] = []
    if TALL_M_TEXT_RE.search(text):
        found.append("M Tall")
    if TALL_L_TEXT_RE.search(text):
        found.append("L Tall")
    return found


def find_active_promo_for_tall(brand: str, store: str = "", promo_override: dict | None = None) -> dict | None:
    """Find best active promo code/discount for a Tall deal from override or ACTIVE_STORE_PROMOS."""
    if promo_override and (promo_override.get("pct") or promo_override.get("fixed")):
        return promo_override
    now_ts = time.time()
    candidates: list[str] = []
    if store:
        st_slug = re.sub(r"[^a-z0-9]+", "", store.lower().split("•")[0].split("(")[0].replace(".com", ""))
        if st_slug:
            candidates.append(st_slug)
        candidates.append(store.lower().strip())
    if brand:
        candidates.append(brand.lower().strip())
        br_slug = brand_to_slug(brand)
        if br_slug:
            candidates.append(br_slug)
    best: dict | None = None
    best_pct = 0
    for key in candidates:
        p = ACTIVE_STORE_PROMOS.get(key)
        if not p:
            continue
        if (now_ts - float(p.get("ts") or 0)) >= PROMO_TTL_SECONDS:
            continue
        pct = int(p.get("pct") or 0)
        if pct > best_pct or (best is None and p.get("fixed")):
            best = p
            best_pct = pct
    return best


def compute_tall_effective_price(
    base_usd: float,
    brand: str,
    store: str = "",
    promo_override: dict | None = None,
) -> tuple[float, dict | None]:
    """Apply active store/brand promo to base USD price and return (effective_usd, applied_promo)."""
    promo = find_active_promo_for_tall(brand, store, promo_override)
    if not promo:
        return round(base_usd, 2), None
    eff = base_usd
    if promo.get("pct"):
        pct = int(promo["pct"])
        if 5 <= pct <= 75:
            eff = round(base_usd * (1.0 - pct / 100.0), 2)
            return eff, promo
    if promo.get("fixed") and (promo.get("fixed_cur") or "USD").upper() == "USD":
        fixed = float(promo["fixed"])
        if 0 < fixed < base_usd:
            eff = round(base_usd - fixed, 2)
            return eff, promo
    return round(base_usd, 2), None


async def is_tall_deal_seen(deal_key: str, eff_price: float) -> bool:
    """Check in-memory + optional Supabase personal_tall_deals dedup (re-notify if price dropped >=10% or >=$3)."""
    prev_mem = TALL_SEEN_CACHE.get(deal_key)
    if prev_mem is not None:
        if eff_price <= prev_mem - 3.0 or (prev_mem > 0 and eff_price <= prev_mem * 0.90):
            return False
        return True
    try:
        since_iso = (datetime.now(timezone.utc) - timedelta(days=14)).isoformat()
        res = await db_exec(
            lambda: supabase.table("personal_tall_deals")
            .select("price_usd")
            .eq("deal_key", deal_key)
            .gte("created_at", since_iso)
            .limit(1)
            .execute()
        )
        if res.data:
            prev_db = float(res.data[0].get("price_usd") or 0)
            TALL_SEEN_CACHE[deal_key] = prev_db
            if prev_db > 0 and (eff_price <= prev_db - 3.0 or eff_price <= prev_db * 0.90):
                return False
            return True
    except Exception:
        pass
    return False


async def mark_tall_deal_seen(deal_key: str, brand: str, title: str, url: str, eff_price: float) -> None:
    TALL_SEEN_CACHE[deal_key] = eff_price
    try:
        await db_exec(
            lambda: supabase.table("personal_tall_deals")
            .upsert(
                {
                    "deal_key": deal_key,
                    "brand": brand,
                    "title": title[:160],
                    "url": url,
                    "price_usd": eff_price,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
                on_conflict="deal_key",
            )
            .execute()
        )
    except Exception:
        pass


async def scan_tall_nike_pants(
    only_black: bool | None = None,
    max_price_usd: float | None = None,
) -> list[dict]:
    """Scan Nike US Men's Big & Tall pants walls, apply PDP/site promos (e.g. FINISH), and verify real in-stock M Tall / L Tall."""
    enforce_black = TALL_ONLY_BLACK if only_black is None else only_black
    price_cap = TALL_MAX_PRICE_USD if max_price_usd is None else float(max_price_usd)
    nike_pages = TALL_NIKE_PAGES_BLACK if enforce_black else TALL_NIKE_PAGES_ALL
    candidates: list[dict] = []
    seen_urls: set[str] = set()
    pre_promo_cap = round(price_cap / 0.70, 2)  # allow extra room before PDP 20-30% promo
    try:
        async with AsyncSession() as s:
            for page_url in nike_pages:
                try:
                    r = await s.get(page_url, impersonate="chrome", timeout=15)
                    if r.status_code != 200:
                        continue
                    page_promo = extract_page_promo(r.text)
                    if page_promo and page_promo.get("code"):
                        register_store_promo("Nike", page_promo["code"], pct=page_promo.get("pct"), source="nike.com")
                    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
                    if not m:
                        continue
                    data = json.loads(m.group(1))
                    groups = (
                        data.get("props", {})
                        .get("pageProps", {})
                        .get("initialState", {})
                        .get("Wall", {})
                        .get("productGroupings", [])
                    )
                    for g in groups:
                        for p in g.get("products") or []:
                            pr = p.get("prices") or {}
                            cur = pr.get("currentPrice")
                            init = pr.get("initialPrice")
                            disc = int(pr.get("discountPercentage") or 0)
                            if not cur:
                                continue
                            cur_f = float(cur)
                            pdp = (p.get("pdpUrl") or {}).get("url") or ""
                            if not pdp:
                                continue
                            if pdp.startswith("{countryLang}/"):
                                pdp = "https://www.nike.com/" + pdp[len("{countryLang}/"):].lstrip("/")
                            elif pdp.startswith("/"):
                                pdp = "https://www.nike.com" + pdp
                            if pdp in seen_urls:
                                continue
                            copy = p.get("copy") or {}
                            title = clean_text(f"{copy.get('title') or ''} {copy.get('subTitle') or ''}")
                            if not is_tall_athletic_pants(title, pdp):
                                continue
                            color_desc = clean_text(str(p.get("colorDescription") or p.get("colorway") or ""))
                            if enforce_black and color_desc and not is_tall_black_color(title, color_desc, pdp, only_black=enforce_black):
                                continue
                            brand = "Jordan" if "jordan" in title.lower() else "Nike"
                            eff_usd, promo = compute_tall_effective_price(
                                cur_f, brand, "Nike.com", promo_override=page_promo
                            )
                            if eff_usd > pre_promo_cap:
                                continue
                            seen_urls.add(pdp)
                            imgs = p.get("colorwayImages") or p.get("images") or {}
                            img_url = imgs.get("squarishURL") or imgs.get("portraitURL")
                            candidates.append({
                                "deal_key": f"tall:nike:{normalize_url_for_dedup(pdp)}",
                                "store": "Nike.com",
                                "brand": brand,
                                "title": title,
                                "color_desc": color_desc,
                                "base_usd": cur_f,
                                "eff_usd": eff_usd,
                                "orig_usd": float(init) if init and float(init) > cur_f else None,
                                "discount_pct": disc or None,
                                "promo": promo,
                                "url": pdp,
                                "image_url": img_url,
                                "confirmed_sizes": [],
                            })
                except Exception as e:
                    logger.debug("Tall Nike wall error (%s): %s", page_url, e)
                await asyncio.sleep(0.8)

            # Verify real in-stock M Tall / L Tall + PDP promo + Black color on cheapest candidates first
            candidates.sort(key=lambda x: x["eff_usd"])
            verified: list[dict] = []
            for cand in candidates[:30]:
                try:
                    pdp_resp = await s.get(cand["url"], impersonate="chrome", timeout=12)
                    if pdp_resp.status_code != 200:
                        continue
                    pdp_html = pdp_resp.text
                    pdp_promo = extract_page_promo(pdp_html)
                    if pdp_promo and pdp_promo.get("code"):
                        register_store_promo("Nike", pdp_promo["code"], pct=pdp_promo.get("pct"), source="nike.com")
                    eff_usd, best_promo = compute_tall_effective_price(
                        cand["base_usd"], cand["brand"], "Nike.com", promo_override=pdp_promo or cand.get("promo")
                    )
                    if eff_usd > price_cap:
                        continue
                    if enforce_black:
                        color_str = cand.get("color_desc") or ""
                        if not color_str:
                            m_col = re.search(r"Shown:\s*([^<\n]{2,60})", pdp_html, re.IGNORECASE)
                            if m_col:
                                color_str = clean_text(m_col.group(1))
                        if color_str and not is_tall_black_color(cand["title"], color_str, cand["url"], only_black=enforce_black):
                            continue
                    avail_sizes, _in_stock = await fetch_nike_sizes(pdp_html, cand["url"], s)
                    matched = match_target_sizes(avail_sizes, TALL_TARGET_SIZES)
                    if matched:
                        cand["eff_usd"] = eff_usd
                        cand["promo"] = best_promo
                        if cand.get("orig_usd") and cand["orig_usd"] > eff_usd:
                            cand["discount_pct"] = int(round((cand["orig_usd"] - eff_usd) / cand["orig_usd"] * 100))
                        cand["confirmed_sizes"] = matched
                        verified.append(cand)
                except Exception as e:
                    logger.debug("Tall Nike PDP verify error (%s): %s", cand["url"], e)
                await asyncio.sleep(0.35)
            return verified
    except Exception as e:
        logger.warning("⚠️ Tall Nike scan error: %s", e)
        return []


async def _verify_ebay_tall_group(
    sess: aiohttp.ClientSession,
    headers: dict[str, str],
    group_href: str,
    fallback_title: str,
    enforce_black: bool,
) -> tuple[list[str], float | None, float | None] | None:
    """Verify real in-stock M Tall / L Tall variations via eBay Browse get_items_by_item_group.
    Returns (matched_sizes, min_sale_usd, orig_usd) if verified, None if API failed/empty."""
    if not group_href:
        return None
    try:
        async with sess.get(
            group_href,
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=15),
        ) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
    except Exception as e:
        logger.debug("Tall eBay item group error (%s): %s", group_href[:80], e)
        return None

    items = data.get("items") or []
    if not items:
        return None

    matched_set: set[str] = set()
    min_sale: float | None = None
    best_orig: float | None = None
    for v in items:
        avails = v.get("estimatedAvailabilities") or []
        if avails:
            in_stock = any(
                str(a.get("estimatedAvailabilityStatus") or "").upper() in ("IN_STOCK", "LIMITED_STOCK")
                for a in avails
            )
            if not in_stock:
                continue

        aspects: dict[str, str] = {}
        for asp in (v.get("localizedAspects") or []):
            name = str(asp.get("name") or "").strip().lower()
            val = str(asp.get("value") or "").strip()
            if name and val:
                aspects[name] = val

        size_val = (
            aspects.get("size")
            or aspects.get("bottoms size (men's)")
            or aspects.get("men's size")
            or ""
        )
        size_type = aspects.get("size type") or ""
        color_val = aspects.get("color") or str(v.get("color") or "")

        if size_val:
            sz_label = size_val
            if "tall" in size_type.lower() and not re.search(r"\btall\b|\b[sml]t\b", sz_label, re.I):
                sz_label = f"{sz_label} Tall"
            v_matched = match_target_sizes([sz_label], TALL_TARGET_SIZES)
        else:
            v_matched = extract_tall_sizes_from_text(v.get("title") or "")
        if not v_matched:
            continue

        if enforce_black and not is_tall_black_color(
            title=v.get("title") or fallback_title,
            color_text=color_val,
            only_black=True,
        ):
            continue

        price_obj = v.get("price") or {}
        if (price_obj.get("currency") or "USD").upper() != "USD":
            continue
        try:
            v_sale = float(price_obj.get("value") or 0)
        except (TypeError, ValueError):
            v_sale = 0.0
        if v_sale <= 3.0:
            continue

        for sz in v_matched:
            matched_set.add(sz)
        if min_sale is None or v_sale < min_sale:
            min_sale = v_sale
            mp = v.get("marketingPrice") or {}
            try:
                ov = float((mp.get("originalPrice") or {}).get("value") or 0)
                best_orig = ov if ov > v_sale else None
            except (TypeError, ValueError):
                best_orig = None

    ordered = [s for s in ("M Tall", "L Tall") if s in matched_set]
    return (ordered, min_sale, best_orig)


async def scan_tall_ebay_pants(
    only_black: bool | None = None,
    max_price_usd: float | None = None,
) -> list[dict]:
    """Scan eBay Official US Outlet sellers for Men's Tall athletic pants (M Tall / L Tall) with variation stock check."""
    if not (EBAY_CLIENT_ID and EBAY_CLIENT_SECRET):
        return []
    enforce_black = TALL_ONLY_BLACK if only_black is None else only_black
    price_cap = TALL_MAX_PRICE_USD if max_price_usd is None else float(max_price_usd)
    ebay_price_hi = int(round(max(65.0, price_cap * 1.35)))
    raw_candidates: list[dict] = []
    seen_ids: set[str] = set()
    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    try:
        token = await _get_ebay_oauth_token(sess)
        if not token:
            return []
        headers = {
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
            "X-EBAY-C-ENDUSERCTX": "contextualLocation=country=US,zip=19720",
        }
        sellers_csv = "|".join(s[0] for s in EBAY_OFFICIAL_SELLERS)
        seller_meta = {s[0].lower(): (s[1], s[2]) for s in EBAY_OFFICIAL_SELLERS}
        ebay_terms = (
            ("black tall pants", "black tall joggers", "black tall sweatpants", "black tall fleece pants")
            if enforce_black
            else ("tall pants", "tall joggers", "tall sweatpants", "tall fleece pants")
        )
        for q_term in ebay_terms:
            params = {
                "q": q_term,
                "category_ids": "1059",
                "filter": f"sellers:{{{sellers_csv}}},buyingOptions:{{FIXED_PRICE}},conditions:{{NEW}},price:[..{ebay_price_hi}],priceCurrency:USD",
                "sort": "price",
                "limit": "50",
            }
            try:
                async with sess.get(
                    "https://api.ebay.com/buy/browse/v1/item_summary/search",
                    params=params,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=20),
                ) as resp:
                    if resp.status != 200:
                        continue
                    data = await resp.json()
            except Exception as e:
                logger.debug("Tall eBay query error (%s): %s", q_term, e)
                continue

            for it in data.get("itemSummaries") or []:
                got_seller = ((it.get("seller") or {}).get("username") or "").strip().lower()
                if got_seller not in seller_meta:
                    continue
                store_label, default_brand = seller_meta[got_seller]
                title = (it.get("title") or "").strip()
                if not is_tall_athletic_pants(title):
                    continue
                if not is_tall_black_color(title=title, color_text=str(it.get("color") or ""), only_black=enforce_black):
                    continue
                brand = default_brand or find_matched_brand(title)
                if not brand or brand not in TALL_BRANDS:
                    continue

                price_obj = it.get("price") or {}
                if (price_obj.get("currency") or "USD").upper() != "USD":
                    continue
                try:
                    sale_val = float(price_obj.get("value") or 0)
                except (TypeError, ValueError):
                    continue
                if sale_val <= 3.0:
                    continue

                eff_usd, promo = compute_tall_effective_price(sale_val, brand, store_label)
                if eff_usd > price_cap:
                    continue

                # Must mention tall or M Tall / L Tall in title (unless multi-variation group is available)
                group_href = (it.get("itemGroupHref") or "").strip()
                found_sizes = extract_tall_sizes_from_text(title)
                if not found_sizes and not re.search(r"\btall\b", title, re.IGNORECASE) and not group_href:
                    continue

                raw_url = (it.get("itemWebUrl") or "").strip()
                if not raw_url:
                    continue
                clean_url = raw_url.split("?", 1)[0]
                item_id = str(it.get("legacyItemId") or it.get("itemId") or clean_url).strip()
                dkey = f"tall:ebay:{item_id}"
                if dkey in seen_ids:
                    continue
                seen_ids.add(dkey)

                mp = it.get("marketingPrice") or {}
                orig_val = None
                try:
                    if (mp.get("originalPrice") or {}).get("value"):
                        orig_val = float(mp["originalPrice"]["value"])
                except (TypeError, ValueError):
                    orig_val = None
                disc = int(round((orig_val - eff_usd) / orig_val * 100)) if (orig_val and orig_val > eff_usd) else None

                img = ((it.get("image") or {}).get("imageUrl") or "").strip()
                if img:
                    img = re.sub(r"/s-l\d+\.(jpg|jpeg|png|webp)$", r"/s-l1600.\1", img, flags=re.I)

                raw_candidates.append({
                    "deal_key": dkey,
                    "store": store_label,
                    "brand": brand,
                    "title": title[:140],
                    "base_usd": sale_val,
                    "eff_usd": eff_usd,
                    "orig_usd": orig_val if (orig_val and orig_val > sale_val) else None,
                    "discount_pct": disc,
                    "promo": promo,
                    "url": clean_url,
                    "image_url": img or None,
                    "confirmed_sizes": found_sizes,
                    "_group_href": group_href,
                })
            await asyncio.sleep(0.3)

        # Verify real in-stock M Tall / L Tall variations on top 15 cheapest multi-variation listings
        raw_candidates.sort(key=lambda x: float(x.get("eff_usd") or 999))
        deals: list[dict] = []
        group_checked = 0
        for cand in raw_candidates:
            group_href = cand.pop("_group_href", "")
            if group_href and group_checked < 15:
                group_checked += 1
                vres = await _verify_ebay_tall_group(sess, headers, group_href, cand["title"], enforce_black)
                if vres is not None:
                    v_sizes, v_sale, v_orig = vres
                    if not v_sizes or v_sale is None:
                        continue
                    v_eff, v_promo = compute_tall_effective_price(v_sale, cand["brand"], cand["store"])
                    if v_eff > price_cap:
                        continue
                    cand["confirmed_sizes"] = v_sizes
                    cand["base_usd"] = v_sale
                    cand["eff_usd"] = v_eff
                    cand["promo"] = v_promo
                    if v_orig and v_orig > v_sale:
                        cand["orig_usd"] = v_orig
                    if cand.get("orig_usd") and cand["orig_usd"] > v_eff:
                        cand["discount_pct"] = int(round((cand["orig_usd"] - v_eff) / cand["orig_usd"] * 100))
                await asyncio.sleep(0.15)
            deals.append(cand)
        return deals
    finally:
        if close_after:
            await sess.close()


async def scan_tall_rakuten_pants(
    only_black: bool | None = None,
    max_price_usd: float | None = None,
) -> list[dict]:
    """Scan Rakuten US feed for Men's Tall athletic pants with M Tall / L Tall sizes."""
    if not (RAKUTEN_CLIENT_ID and RAKUTEN_CLIENT_SECRET and RAKUTEN_SID):
        return []
    enforce_black = TALL_ONLY_BLACK if only_black is None else only_black
    price_cap = TALL_MAX_PRICE_USD if max_price_usd is None else float(max_price_usd)
    deals: list[dict] = []
    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    try:
        token = await _get_rakuten_oauth_token(sess)
        if not token:
            return []
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/xml"}
        groups: dict[str, dict] = {}
        rakuten_kws = (
            ("men tall black sweatpants", "men tall black joggers", "men tall black fleece pants", "men tall black track pants")
            if enforce_black
            else ("men tall sweatpants", "men tall joggers", "men tall fleece pants", "men tall track pants")
        )
        for kw in rakuten_kws:
            params = {"keyword": kw, "max": "50", "pagenumber": "1", "sort": "retailprice", "sorttype": "asc"}
            try:
                async with sess.get(
                    "https://api.linksynergy.com/productsearch/1.0",
                    params=params,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=20),
                ) as resp:
                    if resp.status != 200:
                        continue
                    xml_text = await resp.text()
                root = ET.fromstring(xml_text)
                for it in root.findall(".//item"):
                    _rakuten_collect_item(it, groups)
            except Exception as e:
                logger.debug("Tall Rakuten query error (%s): %s", kw, e)
            await asyncio.sleep(0.3)

        for _gkey, g in groups.items():
            brand = g.get("brand")
            if not brand or brand not in TALL_BRANDS:
                continue
            title = g.get("title") or ""
            if not is_tall_athletic_pants(title):
                continue
            if not is_tall_black_color(title=title, url=(g.get("best") or {}).get("url") or "", only_black=enforce_black):
                continue
            sizes_sorted = sort_rakuten_sizes(g.get("sizes") or set())
            matched = match_target_sizes(sizes_sorted, TALL_TARGET_SIZES)
            if not matched:
                matched = extract_tall_sizes_from_text(title)
            if not matched and not re.search(r"\btall\b", title, re.IGNORECASE):
                continue
            best = g["best"]
            sale_val = float(best["sale"])
            store_label = f"{g['merchant']} (Rakuten)"
            eff_usd, promo = compute_tall_effective_price(sale_val, brand, store_label)
            if eff_usd > price_cap:
                continue
            reg_val = float(best["reg"]) if best.get("reg") and float(best["reg"]) > sale_val else None
            disc = int(round((reg_val - eff_usd) / reg_val * 100)) if reg_val else None
            deals.append({
                "deal_key": f"tall:rakuten:{g['mid']}:{normalize_url_for_dedup(best['url'])}",
                "store": store_label,
                "brand": brand,
                "title": title[:140],
                "base_usd": sale_val,
                "eff_usd": eff_usd,
                "orig_usd": reg_val,
                "discount_pct": disc,
                "promo": promo,
                "url": best["url"],
                "image_url": best.get("img") or None,
                "confirmed_sizes": matched,
            })
    finally:
        if close_after:
            await sess.close()
    return deals


async def scan_tall_serper_pants(
    only_black: bool | None = None,
    max_price_usd: float | None = None,
) -> list[dict]:
    """Query Google Shopping US via Serper.dev for M Tall / L Tall athletic pants across our brands."""
    if not SERPER_API_KEY:
        return []
    enforce_black = TALL_ONLY_BLACK if only_black is None else only_black
    price_cap = TALL_MAX_PRICE_USD if max_price_usd is None else float(max_price_usd)
    serper_queries = TALL_SERPER_QUERIES_BLACK if enforce_black else TALL_SERPER_QUERIES_ALL
    deals: list[dict] = []
    seen_keys: set[str] = set()
    headers = {"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"}
    sess = http_session or aiohttp.ClientSession()
    close_after = http_session is None
    try:
        for label, query in serper_queries:
            try:
                payload = {"q": query, "gl": "us", "hl": "en"}
                async with sess.post(
                    "https://google.serper.dev/shopping",
                    json=payload,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=25),
                ) as r:
                    if r.status != 200:
                        logger.warning("⚠️ Tall Serper (%s): HTTP %s", label, r.status)
                        continue
                    data = await r.json()
            except Exception as e:
                logger.warning("⚠️ Tall Serper (%s) error: %s", label, e)
                continue

            tall_allowed = CROSS_SEARCH_ALLOWED_SOURCES + (
                "jcpenney", "j.c. penney", "dxl", "academy", "scheels", "target", "finishline",
            )
            for it in data.get("shopping") or []:
                title = (it.get("title") or "").strip()
                price_raw = (it.get("price") or "").strip()
                link = (it.get("link") or "").strip()
                source = (it.get("source") or "Google Shopping US").strip()
                snippet = (it.get("snippet") or "").strip()
                if not title or not price_raw or not link:
                    continue
                src_low = source.lower()
                if not any(ok in src_low for ok in tall_allowed):
                    continue
                if not is_tall_athletic_pants(title, link):
                    continue
                if not is_tall_black_color(title=f"{title} {snippet}", url=link, only_black=enforce_black):
                    continue
                brand = find_matched_brand(title) or find_matched_brand(source)
                if not brand or brand not in TALL_BRANDS:
                    continue

                tall_haystack = f"{title} {link.replace('-', ' ')} {snippet}"
                found_sizes = extract_tall_sizes_from_text(tall_haystack)
                if not found_sizes and not re.search(r"\btall\b", tall_haystack, re.IGNORECASE):
                    continue

                m_p = re.search(r"\$\d+(?:\.\d{2})?", price_raw)
                if not m_p:
                    continue
                base_usd = float(m_p.group(0).replace("$", ""))
                if base_usd <= 3.0:
                    continue
                eff_usd, promo = compute_tall_effective_price(base_usd, brand, source)
                if eff_usd > price_cap:
                    continue

                orig_usd = None
                orig_raw = (it.get("originalPrice") or "").strip()
                if orig_raw:
                    m_o = re.search(r"\$\d+(?:\.\d{2})?", orig_raw)
                    if m_o:
                        ov = float(m_o.group(0).replace("$", ""))
                        if ov > base_usd:
                            orig_usd = ov
                disc = int(round((orig_usd - eff_usd) / orig_usd * 100)) if (orig_usd and orig_usd > eff_usd) else None

                is_search_link = not (link and "google.com/search" not in link.lower())
                if is_search_link:
                    continue
                resolved_url = link
                dkey = f"tall:serper:{normalize_url_for_dedup(resolved_url)}"
                if dkey in seen_keys:
                    continue
                seen_keys.add(dkey)

                deals.append({
                    "deal_key": dkey,
                    "store": source,
                    "brand": brand,
                    "title": title[:140],
                    "base_usd": base_usd,
                    "eff_usd": eff_usd,
                    "orig_usd": orig_usd,
                    "discount_pct": disc,
                    "promo": promo,
                    "url": resolved_url,
                    "is_search_link": is_search_link,
                    "image_url": (it.get("imageUrl") or "").strip() or None,
                    "confirmed_sizes": found_sizes,
                })
            await asyncio.sleep(0.8)
    finally:
        if close_after:
            await sess.close()
    return deals


async def scan_tall_oldnavy_api_pants(
    only_black: bool | None = None,
    max_price_usd: float | None = None,
) -> list[dict]:
    """Scan Old Navy Men's Tall Activewear/Sweats/Pants via public Gap Inc. JSON API + SSR PDP M/L Tall verification (0 MB proxy, no browser)."""
    enforce_black = TALL_ONLY_BLACK if only_black is None else only_black
    price_cap = TALL_MAX_PRICE_USD if max_price_usd is None else float(max_price_usd)
    api_urls = [
        "https://api.gap.com/commerce/search/products/v2/cc?brand=on&market=us&cid=3056000&style=3056021&pageSize=100&pageNumber=0",
        "https://api.gap.com/commerce/search/products/v2/cc?brand=on&market=us&cid=3056000&style=3056031&pageSize=100&pageNumber=0",
        "https://api.gap.com/commerce/search/products/v2/cc?brand=on&market=us&cid=3056000&style=3056024&pageSize=100&pageNumber=0",
    ]
    by_style: dict[str, dict] = {}
    try:
        async with AsyncSession() as s:
            for api_url in api_urls:
                try:
                    r = await s.get(api_url, impersonate="chrome", timeout=15)
                    if r.status_code != 200:
                        continue
                    data = r.json()
                except Exception as e:
                    logger.debug("Tall Old Navy API error (%s): %s", api_url[:80], e)
                    continue

                for prod in data.get("products") or []:
                    style_name = clean_text(str(prod.get("styleName") or ""))
                    if not style_name or not is_tall_athletic_pants(style_name):
                        continue
                    style_id = str(prod.get("styleId") or "").strip()
                    if not style_id:
                        continue

                    for sc in prod.get("styleColors") or []:
                        cc_id = str(sc.get("ccId") or "").strip()
                        if not cc_id:
                            continue
                        inv_status = str(sc.get("inventoryStatus") or "").upper()
                        if inv_status in ("OUT_OF_STOCK", "OOS", "UNAVAILABLE"):
                            continue
                        cc_name = clean_text(str(sc.get("ccName") or ""))
                        if enforce_black and not is_tall_black_color(color_text=cc_name, only_black=True):
                            continue
                        try:
                            eff_raw = float(sc.get("effectivePrice") or sc.get("regularPrice") or 0)
                        except (TypeError, ValueError):
                            eff_raw = 0.0
                        if eff_raw <= 3.0:
                            continue
                        try:
                            reg_raw = float(sc.get("regularPrice") or 0)
                        except (TypeError, ValueError):
                            reg_raw = 0.0

                        eff_usd, promo = compute_tall_effective_price(eff_raw, "Old Navy", "OldNavy.com")
                        if eff_usd > price_cap:
                            continue

                        prev = by_style.get(style_id)
                        if prev is not None and eff_usd >= prev["eff_usd"]:
                            continue

                        img_url = None
                        for im in sc.get("images") or []:
                            p_rel = str(im.get("path") or "").strip()
                            if p_rel:
                                img_url = p_rel if p_rel.startswith("http") else f"https://oldnavy.gap.com{p_rel}"
                                break

                        pdp_url = f"https://oldnavy.gap.com/browse/product.do?pid={cc_id}&vid=2"
                        disc = int(round((reg_raw - eff_usd) / reg_raw * 100)) if (reg_raw and reg_raw > eff_usd) else None
                        title_full = f"Old Navy {style_name}" + (f" ({cc_name})" if cc_name else "")
                        by_style[style_id] = {
                            "deal_key": f"tall:oldnavy:{normalize_url_for_dedup(pdp_url)}",
                            "store": "OldNavy.com",
                            "brand": "Old Navy",
                            "title": title_full[:140],
                            "base_usd": eff_raw,
                            "eff_usd": eff_usd,
                            "orig_usd": reg_raw if reg_raw > eff_raw else None,
                            "discount_pct": disc,
                            "promo": promo,
                            "url": pdp_url,
                            "image_url": img_url,
                            "confirmed_sizes": [],
                        }
                await asyncio.sleep(0.3)

            # Verify real in-stock M Tall / L Tall via Old Navy SSR PDP (cheapest 18 styles)
            candidates = sorted(by_style.values(), key=lambda x: float(x.get("eff_usd") or 999))
            verified: list[dict] = []
            for cand in candidates[:18]:
                try:
                    pdp_resp = await s.get(cand["url"], impersonate="chrome", timeout=15)
                    if pdp_resp.status_code != 200:
                        continue
                    pdp_html = pdp_resp.text
                    if not re.search(r'<input\b[^>]*id=["\']pdp_variant_TALL["\'][^>]*\bchecked\b', pdp_html, re.IGNORECASE):
                        continue
                    avail_sizes = extract_generic_sizes(pdp_html)
                    matched = match_target_sizes(avail_sizes, TALL_TARGET_SIZES)
                    if not matched:
                        continue
                    cand["confirmed_sizes"] = [sz for sz in ("M Tall", "L Tall") if sz in matched] or matched
                    verified.append(cand)
                except Exception as e:
                    logger.debug("Tall Old Navy SSR PDP error (%s): %s", cand["url"], e)
                await asyncio.sleep(0.25)
            return verified
    except Exception as e:
        logger.warning("⚠️ Tall Old Navy API scan error: %s", e)
        return []


TALL_ZAPPOS_FAMILY_URLS: list[tuple[str, str, str]] = [
    ("6pm.com", "https://www.6pm.com", "https://www.6pm.com/mens/clothing/pants/CKvXARDK1wF6AvAEggED1b4IwAEC4gIEAQIYDw.zso?s=price/asc/"),
    ("6pm.com", "https://www.6pm.com", "https://www.6pm.com/mens/clothing/pants/CKvXARDK1wF6AvAEggED2r4IwAEC4gIEAQIYDw.zso?s=price/asc/"),
    ("Zappos.com", "https://www.zappos.com", "https://www.zappos.com/men-pants/CKvXARDK1wF6AvAEggED1b4IwAEC4gIEAQIYDw.zso?s=price/asc/"),
    ("Zappos.com", "https://www.zappos.com", "https://www.zappos.com/men-pants/CKvXARDK1wF6AvAEggED2r4IwAEC4gIEAQIYDw.zso?s=price/asc/"),
]


async def scan_tall_zappos_family_pants(
    only_black: bool | None = None,
    max_price_usd: float | None = None,
) -> list[dict]:
    """Scan 6pm & Zappos Men's Tall/Long Inseam pants facets and verify real in-stock M Tall / L Tall in PDP __INITIAL_STATE__."""
    enforce_black = TALL_ONLY_BLACK if only_black is None else only_black
    price_cap = TALL_MAX_PRICE_USD if max_price_usd is None else float(max_price_usd)
    candidates: list[dict] = []
    seen_urls: set[str] = set()
    try:
        async with AsyncSession() as s:
            for store_name, host, list_url in TALL_ZAPPOS_FAMILY_URLS:
                try:
                    r = await s.get(list_url, impersonate="chrome", timeout=15)
                    if r.status_code != 200:
                        continue
                    m = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});?\s*</script>", r.text, re.S)
                    if not m:
                        continue
                    state = json.loads(m.group(1))
                    items = (state.get("products") or {}).get("list") or []
                except Exception as e:
                    logger.debug("Tall %s list error (%s): %s", store_name, list_url[:70], e)
                    continue

                for it in items:
                    b_name = clean_text(str(it.get("brandName") or ""))
                    p_name = clean_text(str(it.get("productName") or ""))
                    full_title = f"{b_name} {p_name}".strip()
                    rel_url = str(it.get("productUrl") or "").strip()
                    if not rel_url or not full_title:
                        continue
                    full_url = f"{host}{rel_url}" if rel_url.startswith("/") else rel_url
                    if full_url in seen_urls:
                        continue
                    brand = find_matched_brand(full_title)
                    if not brand or brand not in TALL_BRANDS:
                        continue
                    if not is_tall_athletic_pants(full_title, full_url):
                        continue
                    if not is_tall_black_color(title=full_title, url=full_url, only_black=enforce_black):
                        continue
                    base_usd = price_to_usd(str(it.get("price") or ""))
                    if not base_usd or base_usd <= 3.0 or base_usd > price_cap * 1.15:
                        continue
                    orig_usd = price_to_usd(str(it.get("originalPrice") or ""))
                    img_url = it.get("thumbnailImageUrl")
                    if not img_url and it.get("imageId"):
                        img_url = f"https://m.media-amazon.com/images/I/{it['imageId']}._AC_SR736,920_.jpg"
                    seen_urls.add(full_url)
                    candidates.append({
                        "deal_key": f"tall:zapposfam:{normalize_url_for_dedup(full_url)}",
                        "store": store_name,
                        "brand": brand,
                        "title": full_title[:140],
                        "base_usd": float(base_usd),
                        "eff_usd": float(base_usd),
                        "orig_usd": float(orig_usd) if (orig_usd and orig_usd > base_usd) else None,
                        "discount_pct": None,
                        "promo": None,
                        "url": full_url,
                        "image_url": img_url or None,
                        "confirmed_sizes": [],
                    })
                await asyncio.sleep(0.35)

            candidates.sort(key=lambda x: float(x.get("base_usd") or 999))
            verified: list[dict] = []
            for cand in candidates[:16]:
                try:
                    pdp_resp = await s.get(cand["url"], impersonate="chrome", timeout=15)
                    if pdp_resp.status_code != 200:
                        continue
                    m = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\});?\s*</script>", pdp_resp.text, re.S)
                    if not m:
                        continue
                    state = json.loads(m.group(1))
                    styles = ((state.get("product") or {}).get("detail") or {}).get("styles") or []
                    if not styles:
                        continue
                    m_cid = re.search(r"/color/(\d+)", cand["url"])
                    target_cid = m_cid.group(1) if m_cid else None
                    chosen_styles = [
                        st for st in styles
                        if target_cid and str(st.get("colorId") or "") == target_cid
                    ]
                    if not chosen_styles:
                        if enforce_black:
                            chosen_styles = [
                                st for st in styles
                                if is_tall_black_color(color_text=str(st.get("color") or ""), only_black=True)
                            ]
                        else:
                            chosen_styles = styles

                    matched_set: set[str] = set()
                    min_price: float | None = None
                    best_orig: float | None = None
                    for st in chosen_styles:
                        st_color = str(st.get("color") or "")
                        if enforce_black and not is_tall_black_color(color_text=st_color, only_black=True):
                            continue
                        for sk in st.get("stocks") or []:
                            try:
                                on_hand = int(sk.get("onHand") or 0)
                            except (TypeError, ValueError):
                                on_hand = 0
                            if on_hand <= 0:
                                continue
                            sz_raw = str(sk.get("size") or "").strip()
                            wi_raw = str(sk.get("width") or sk.get("inseam") or "").strip().upper()
                            norm_sz = normalize_tall_size(sz_raw)
                            if norm_sz in ("M TALL", "L TALL"):
                                canon = "M Tall" if norm_sz == "M TALL" else "L Tall"
                            elif wi_raw in ("T", "TALL", "L", "LONG") and sz_raw.upper() in ("M", "MD", "MED", "MEDIUM", "L", "LG", "LRG", "LARGE"):
                                canon = "M Tall" if sz_raw.upper().startswith("M") else "L Tall"
                            else:
                                continue
                            sk_price = price_to_usd(str(sk.get("price") or st.get("price") or ""))
                            if not sk_price or sk_price <= 3.0:
                                continue
                            matched_set.add(canon)
                            if min_price is None or sk_price < min_price:
                                min_price = float(sk_price)
                                sk_orig = price_to_usd(str(sk.get("originalPrice") or st.get("originalPrice") or ""))
                                best_orig = float(sk_orig) if (sk_orig and sk_orig > sk_price) else cand.get("orig_usd")

                    if not matched_set or min_price is None:
                        continue
                    eff_usd, promo = compute_tall_effective_price(min_price, cand["brand"], cand["store"])
                    if eff_usd > price_cap:
                        continue
                    cand["base_usd"] = min_price
                    cand["eff_usd"] = eff_usd
                    cand["promo"] = promo
                    cand["orig_usd"] = best_orig if (best_orig and best_orig > eff_usd) else None
                    if cand["orig_usd"]:
                        cand["discount_pct"] = int(round((cand["orig_usd"] - eff_usd) / cand["orig_usd"] * 100))
                    cand["confirmed_sizes"] = [sz for sz in ("M Tall", "L Tall") if sz in matched_set]
                    verified.append(cand)
                except Exception as e:
                    logger.debug("Tall %s PDP error (%s): %s", cand["store"], cand["url"], e)
                await asyncio.sleep(0.25)
            return verified
    except Exception as e:
        logger.warning("⚠️ Tall 6pm/Zappos scan error: %s", e)
        return []


def build_tall_dm_message(deal: dict) -> tuple[str, InlineKeyboardMarkup]:
    brand = deal.get("brand") or "Sport"
    title = deal.get("title") or "Tall Pants"
    store = deal.get("store") or "US Store"
    base_usd = float(deal.get("base_usd") or 0)
    eff_usd = float(deal.get("eff_usd") or base_usd)
    orig_usd = deal.get("orig_usd")
    disc = deal.get("discount_pct")
    promo = deal.get("promo")
    confirmed = deal.get("confirmed_sizes") or []

    has_m_tall = any(normalize_tall_size(s) == "M TALL" for s in confirmed)
    header = "🔥 <b>M TALL В НАЛИЧИИ — СПОРТИВНЫЕ ШТАНЫ</b>" if has_m_tall else "📏 <b>TALL-ШТАНЫ (M Tall / L Tall)</b>"

    eff_str = f"${eff_usd:.2f}" if (eff_usd % 1) else f"${int(eff_usd)}"
    base_str = f"${base_usd:.2f}" if (base_usd % 1) else f"${int(base_usd)}"
    price_line = f"💵 <b>Цена:</b> {esc(format_price_multi(eff_str))}"
    if promo and eff_usd < base_usd - 0.01:
        code = promo.get("code")
        pct = promo.get("pct")
        if code:
            pct_txt = f" (-{pct}%)" if pct else ""
            price_line = (
                f"💵 <b>На сайте:</b> <s>{esc(base_str)}</s>\n"
                f"🎟 <b>С кодом <code>{esc(code)}</code>{pct_txt}:</b> <b>{esc(format_price_multi(eff_str))}</b>"
            )
        elif pct:
            price_line = (
                f"💵 <b>На сайте:</b> <s>{esc(base_str)}</s>\n"
                f"🏷 <b>В корзине (-{pct}%):</b> <b>{esc(format_price_multi(eff_str))}</b>"
            )
    if orig_usd and orig_usd > eff_usd:
        orig_str = f"${orig_usd:.2f}" if (orig_usd % 1) else f"${int(orig_usd)}"
        disc_calc = disc or int(round((orig_usd - eff_usd) / orig_usd * 100))
        price_line += f" (было <s>{esc(orig_str)}</s>, <b>-{disc_calc}%</b>)"
    elif disc:
        price_line += f" (<b>-{disc}%</b>)"

    size_line = (
        f"✅ <b>Размеры:</b> {', '.join(esc(s) for s in confirmed)}"
        if confirmed
        else "📏 <b>Размер:</b> Tall (проверь M Tall / L Tall на странице)"
    )

    text = (
        f"{header}\n\n"
        f"🏷 <b>{esc(brand)}</b> — {esc(title)}\n"
        f"🏪 <b>Магазин:</b> {esc(store)}\n"
        f"{price_line}\n"
        f"{size_line}"
    )

    url = deal.get("url") or ""
    btn_open_txt = "🔎 Найти модель на сайте" if deal.get("is_search_link") else "🛒 Открыть на сайте"
    buttons = [[InlineKeyboardButton(text=btn_open_txt, url=url)]]
    if not deal.get("is_search_link"):
        buttons.append([InlineKeyboardButton(text="➕ Отслеживать (M Tall, L Tall)", callback_data="tall_track")])
    return text, InlineKeyboardMarkup(inline_keyboard=buttons)


async def run_tall_pants_scan(
    target_user_id: int,
    force_serper: bool = False,
    max_send: int = 12,
    only_black: bool | None = None,
    max_price_usd: float | None = None,
    ignore_seen: bool = False,
) -> tuple[int, int, dict[str, int]]:
    """Run all personal Tall athletic pants scanners, sort cheapest M Tall first, and DM new hits."""
    global _TALL_LAST_SERPER_TS
    eff_only_black = TALL_ONLY_BLACK if only_black is None else only_black
    eff_max_price = TALL_MAX_PRICE_USD if max_price_usd is None else float(max_price_usd)
    now_ts = time.time()
    use_serper = bool(SERPER_API_KEY and (force_serper or (now_ts - _TALL_LAST_SERPER_TS) >= TALL_SERPER_INTERVAL))
    if use_serper:
        _TALL_LAST_SERPER_TS = now_ts

    task_names = ["Nike", "Old Navy", "6pm/Zappos", "eBay", "Rakuten"]
    tasks = [
        scan_tall_nike_pants(only_black=eff_only_black, max_price_usd=eff_max_price),
        scan_tall_oldnavy_api_pants(only_black=eff_only_black, max_price_usd=eff_max_price),
        scan_tall_zappos_family_pants(only_black=eff_only_black, max_price_usd=eff_max_price),
        scan_tall_ebay_pants(only_black=eff_only_black, max_price_usd=eff_max_price),
        scan_tall_rakuten_pants(only_black=eff_only_black, max_price_usd=eff_max_price),
    ]
    if use_serper:
        task_names.append("Serper")
        tasks.append(scan_tall_serper_pants(only_black=eff_only_black, max_price_usd=eff_max_price))
    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_deals: list[dict] = []
    source_stats: dict[str, int] = {}
    for name, res in zip(task_names, results):
        if isinstance(res, list):
            source_stats[name] = len(res)
            all_deals.extend(res)
        else:
            source_stats[name] = 0
            logger.warning("⚠️ Tall scanner [%s] error: %s", name, res)

    # Deduplicate within this run by normalized URL / title
    unique_deals: list[dict] = []
    local_seen: set[str] = set()
    for d in all_deals:
        if float(d.get("eff_usd") or 999) > eff_max_price:
            continue
        u_key = normalize_url_for_dedup(d.get("url") or "") or d.get("deal_key") or ""
        t_key = f"{(d.get('brand') or '').lower()}:{(d.get('title') or '').lower()[:55]}"
        if u_key in local_seen or t_key in local_seen:
            continue
        local_seen.add(u_key)
        local_seen.add(t_key)
        unique_deals.append(d)

    # Rank: 1) Confirmed M Tall, 2) Any confirmed Tall size, 3) Cheapest effective USD price
    def _rank_key(d: dict):
        sizes = d.get("confirmed_sizes") or []
        has_m = 0 if any(normalize_tall_size(s) == "M TALL" for s in sizes) else 1
        has_any = 0 if sizes else 1
        return (has_m, has_any, float(d.get("eff_usd") or 999))

    unique_deals.sort(key=_rank_key)

    sent = 0
    for d in unique_deals:
        if sent >= max_send:
            break
        dkey = d.get("deal_key") or f"tall:{normalize_url_for_dedup(d.get('url') or '')}"
        eff_usd = float(d.get("eff_usd") or 0)
        if not ignore_seen and await is_tall_deal_seen(dkey, eff_usd):
            continue
        text, kb = build_tall_dm_message(d)
        try:
            await send_photo_or_text(
                target_user_id,
                text,
                image_url=d.get("image_url"),
                reply_markup=kb,
                disable_web_page_preview=False,
            )
            await mark_tall_deal_seen(dkey, d.get("brand") or "", d.get("title") or "", d.get("url") or "", eff_usd)
            sent += 1
            await asyncio.sleep(0.5)
        except Exception as e:
            logger.warning("⚠️ Tall DM send error: %s", e)

    return len(unique_deals), sent, source_stats


def parse_tall_cmd_args(text: str) -> dict:
    """Parse optional flags for /tall command: all, black, reset, numeric price cap, help."""
    opts: dict = {
        "help": False,
        "only_black": TALL_ONLY_BLACK,
        "max_price_usd": TALL_MAX_PRICE_USD,
        "ignore_seen": False,
    }
    raw = (text or "").strip()
    parts = raw.split()
    if parts and parts[0].startswith("/"):
        parts = parts[1:]
    for tok in parts:
        t = tok.strip().lower()
        if not t:
            continue
        if t in ("help", "?", "помощь"):
            opts["help"] = True
            return opts
        if t in ("all", "все", "color", "colors"):
            opts["only_black"] = False
            continue
        if t in ("black", "черный", "чёрный"):
            opts["only_black"] = True
            continue
        if t in ("reset", "fresh", "сброс"):
            opts["ignore_seen"] = True
            continue
        num_str = t.lstrip("$").replace(",", ".")
        if re.match(r"^\d+(?:\.\d+)?$", num_str):
            val = float(num_str)
            opts["max_price_usd"] = max(10.0, min(300.0, val))
    return opts


def build_tall_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🖤 Чёрные ≤ $50", callback_data="tall_run:black:50:0"),
                InlineKeyboardButton(text="🎨 Все цвета ≤ $50", callback_data="tall_run:all:50:0"),
            ],
            [
                InlineKeyboardButton(text="🖤 Чёрные ≤ $65", callback_data="tall_run:black:65:0"),
                InlineKeyboardButton(text="🎨 Все цвета ≤ $65", callback_data="tall_run:all:65:0"),
            ],
            [
                InlineKeyboardButton(text="🔄 Чёрные ≤ $50 (сброс)", callback_data="tall_run:black:50:1"),
                InlineKeyboardButton(text="🔄 Все цвета ≤ $50 (сброс)", callback_data="tall_run:all:50:1"),
            ],
        ]
    )


def parse_tall_callback_data(data: str) -> tuple[bool, float, bool] | None:
    """Parse 'tall_run:<black|all>:<price>:<0|1>' into (only_black, max_price_usd, ignore_seen)."""
    if not data or not data.startswith("tall_run:"):
        return None
    parts = data.split(":")
    if len(parts) != 4:
        return None
    _, color_mode, price_raw, reset_flag = parts
    if color_mode == "black":
        only_black = True
    elif color_mode == "all":
        only_black = False
    else:
        return None
    if not re.match(r"^\d+(?:\.\d+)?$", price_raw):
        return None
    max_price = max(10.0, min(300.0, float(price_raw)))
    if reset_flag == "0":
        ignore_seen = False
    elif reset_flag == "1":
        ignore_seen = True
    else:
        return None
    return only_black, max_price, ignore_seen


async def _execute_tall_scan_reply(
    target_msg: types.Message,
    uid: int,
    only_black: bool,
    max_price: float,
    ignore_seen: bool,
) -> None:
    color_label = "только чёрные" if only_black else "все цвета"
    price_label = f"${int(max_price)}" if max_price == int(max_price) else f"${max_price:.2f}"
    reset_label = ", сброс кэша" if ignore_seen else ""

    status = await target_msg.answer(
        f"📏 Ищу спортивные штаны <b>M Tall / L Tall</b> ({color_label}, до <b>{price_label}</b>{reset_label}) "
        "по Nike, Old Navy, 6pm/Zappos, eBay, Columbia, Adidas, UA, Puma, NB, TNF, Gap..."
    )
    found, sent, stats = await run_tall_pants_scan(
        uid,
        force_serper=True,
        max_send=15,
        only_black=only_black,
        max_price_usd=max_price,
        ignore_seen=ignore_seen,
    )
    try:
        await status.delete()
    except Exception:
        pass
    stats_str = " | ".join(f"{k}: {v}" for k, v in stats.items())
    if sent == 0:
        await target_msg.answer(
            f"📏 Проверка завершена ({color_label}, до {price_label}{reset_label}; всего: {found} — {stats_str}). "
            "Новых позиций сейчас нет.",
            reply_markup=build_tall_menu_keyboard(),
        )
    else:
        await target_msg.answer(
            f"✅ Отправил <b>{sent}</b> Tall-находок ({color_label}, до {price_label}{reset_label}; {stats_str}). "
            "Нажимай <b>➕ Отслеживать (M Tall, L Tall)</b> под теми, что понравились!",
            reply_markup=build_tall_menu_keyboard(),
        )


@dp.message(F.text == "📏 Tall штаны")
async def btn_tall_menu(message: types.Message, state: FSMContext):
    await state.clear()
    if ADMIN_USER_ID and message.from_user and message.from_user.id != ADMIN_USER_ID:
        return
    await message.answer(
        "📏 <b>Личный Tall-радар — спортивные штаны и джоггеры (M Tall / L Tall)</b>\n\n"
        "Источники: Nike, Old Navy, 6pm/Zappos, eBay, Columbia, Adidas, UA, Puma, NB, TNF, Gap.\n"
        "Выбери режим поиска кнопкой ниже или введи вручную, например <code>/tall all 80 reset</code>:",
        reply_markup=build_tall_menu_keyboard(),
    )


@dp.callback_query(F.data.startswith("tall_run:"))
async def cb_tall_run(callback: types.CallbackQuery):
    if ADMIN_USER_ID and callback.from_user and callback.from_user.id != ADMIN_USER_ID:
        await callback.answer("⛔ Доступно только владельцу.", show_alert=True)
        return
    parsed = parse_tall_callback_data(callback.data or "")
    if parsed is None:
        await callback.answer("⚠️ Неверные параметры.", show_alert=True)
        return
    uid = callback.from_user.id if callback.from_user else ADMIN_USER_ID
    if not uid or not callback.message:
        await callback.answer("⚠️ Не удалось запустить поиск.", show_alert=True)
        return
    only_black, max_price, ignore_seen = parsed
    await callback.answer("📏 Запускаю поиск Tall-штанов...")
    await _execute_tall_scan_reply(callback.message, uid, only_black, max_price, ignore_seen)


@dp.message(Command("tall"))
async def cmd_tall_scan(message: types.Message):
    if ADMIN_USER_ID and message.from_user and message.from_user.id != ADMIN_USER_ID:
        return
    uid = message.from_user.id if message.from_user else ADMIN_USER_ID
    if not uid:
        return
    opts = parse_tall_cmd_args(message.text or "")
    if opts["help"]:
        await message.answer(
            "📏 <b>Команда /tall — спортивные штаны M Tall / L Tall</b>\n\n"
            "• <code>/tall</code> — дефолт (только чёрные, до $"
            f"{int(TALL_MAX_PRICE_USD)})\n"
            "• <code>/tall all</code> — все цвета\n"
            "• <code>/tall 65</code> — лимит цены до $65\n"
            "• <code>/tall all 65</code> — все цвета до $65\n"
            "• <code>/tall reset</code> — показать актуальные, даже если уже присылал\n"
            "• <code>/tall black 60 reset</code> — комбинация фильтров",
            reply_markup=build_tall_menu_keyboard(),
        )
        return

    await _execute_tall_scan_reply(
        message,
        uid,
        bool(opts["only_black"]),
        float(opts["max_price_usd"]),
        bool(opts["ignore_seen"]),
    )


async def run_personal_tall_radar():
    """Periodically scan for personal M Tall / L Tall athletic pants <= $50 and DM ADMIN_USER_ID."""
    if not (TALL_RADAR_ENABLED and ADMIN_USER_ID):
        return
    await asyncio.sleep(150)
    while True:
        try:
            found, sent, stats = await run_tall_pants_scan(ADMIN_USER_ID, force_serper=False, max_send=10)
            logger.info("📏 Personal Tall Radar: найдено %d (%s) до $%.0f, отправлено в ЛС %d", found, stats, TALL_MAX_PRICE_USD, sent)
        except Exception as e:
            logger.error("⚠️ Ошибка Personal Tall Radar: %s", e)
        await asyncio.sleep(TALL_RADAR_INTERVAL)


async def run_radar_reddit():
    while True:
        try:
            await scan_and_post(REDDIT_RSS_SOURCES)
        except Exception as e:
            logger.error("⚠️ Ошибка Reddit радара: %s", e)
        await asyncio.sleep(RADAR_REDDIT_INTERVAL)


def decode_mime_str(value: str | None) -> str:
    if not value:
        return ""
    parts = []
    for chunk, enc in decode_header(value):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(enc or "utf-8", errors="ignore"))
        else:
            parts.append(str(chunk))
    return clean_text("".join(parts))


def extract_email_body(msg: Message) -> tuple[str, str]:
    """Return (plain_text, raw_html) from an email message."""
    plain_parts, html_parts = [], []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition") or "").lower()
            if "attachment" in disp:
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="ignore")
            if ctype == "text/plain":
                plain_parts.append(decoded)
            elif ctype == "text/html":
                html_parts.append(decoded)
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="ignore")
            if msg.get_content_type() == "text/html":
                html_parts.append(decoded)
            else:
                plain_parts.append(decoded)

    raw_html = "\n".join(html_parts)
    plain = "\n".join(plain_parts)
    html_text = ""
    if raw_html:
        stripped = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
        html_text = clean_text(re.sub(r"<[^>]+>", " ", stripped))
    combined_text = f"{plain}\n{html_text}".strip()
    return combined_text, raw_html


def extract_sender_store_name(sender: str | None) -> str:
    """Extract clean store name from email From header like 'UGG <ugg@emails.ugg.com>' -> 'UGG'."""
    if not sender:
        return "Магазин"
    s = clean_text(sender)
    # 1. Display name before <email>
    m_name = re.match(r'^"?([^"<@]+?)"?\s*<[^>]+>$', s)
    if m_name:
        name = m_name.group(1).strip(" -|:,")
        if name and len(name) >= 2 and name.lower() not in ("info", "no-reply", "noreply", "support", "hello", "news", "newsletter"):
            return name[:35]
    # 2. Domain name from email address (e.g. ugg@emails.ugg.com -> Ugg)
    m_dom = re.search(r"@([A-Za-z0-9.-]+)", s)
    if m_dom:
        parts = [p for p in m_dom.group(1).lower().split(".") if p not in ("com", "net", "org", "co", "uk", "us", "mail", "email", "emails", "em", "send", "updates", "marketing", "official", "bc", "e", "news")]
        if parts:
            return parts[-1].upper() if len(parts[-1]) <= 4 else parts[-1].title()
    return "Магазин"


def extract_email_store_link(raw_html: str) -> str | None:
    if not raw_html:
        return None
    skip_kws = ("unsubscribe", "optout", "privacy", "manage", "preferences", "facebook.com", "instagram.com", "twitter.com", "tiktok.com", "youtube.com", "mailto:", "view-in-browser")
    for url in re.findall(r'href=["\'](https?://[^"\']+)["\']', raw_html, re.IGNORECASE):
        low = url.lower()
        if any(sk in low for sk in skip_kws):
            continue
        if len(url) < 500:
            return html.unescape(url)
    return None


def extract_promo_validity(subject: str, body: str) -> str | None:
    """Extract promo validity dates like '12/2-12/7', 'Ends Nov 30', 'Valid through 12/7', 'Expires 11/29/26'."""
    text = f"{subject} {body[:4000]}"
    months = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    date_tok = rf"(?:\d{{1,2}}[/.]\d{{1,2}}(?:[/.]\d{{2,4}})?|{months}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s*\d{{4}})?)"

    # 1. Explicit date range like "12/2-12/7" or "Nov 25 - Dec 2"
    m_range = re.search(rf"\b({date_tok}\s*[-–—]\s*{date_tok})\b", text, re.IGNORECASE)
    if m_range:
        return clean_text(m_range.group(1))

    # 2. Explicit expiration phrases like "Ends 11/30", "Valid through Dec 7", "Expires 12/7"
    m_end = re.search(
        rf"\b(?:ends?|offer\s+ends?|valid\s+(?:through|thru|until)|expires?(?:\s+on)?|redeem\s+by|действует\s+до|до)\s*[:\-]?\s*({date_tok})\b",
        text,
        re.IGNORECASE,
    )
    if m_end:
        return f"до {clean_text(m_end.group(1))}"

    return None


def fetch_unread_emails_sync(limit: int = 10) -> list[dict]:
    """Connect to IMAP (ukr.net), read up to `limit` UNSEEN messages, mark them Seen, and return parsed dicts."""
    if not EMAIL_USER or not EMAIL_PASS:
        return []
    results = []
    mail = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
    try:
        mail.login(EMAIL_USER, EMAIL_PASS)
        mail.select("INBOX")
        status, data = mail.search(None, "UNSEEN")
        if status != "OK" or not data or not data[0]:
            return []
        msg_ids = data[0].split()[-limit:]
        for mid in msg_ids:
            try:
                st, msg_data = mail.fetch(mid, "(RFC822)")
                if st != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                    continue
                msg = email.message_from_bytes(msg_data[0][1])
                subject = decode_mime_str(msg.get("Subject"))
                sender = decode_mime_str(msg.get("From"))
                plain, raw_html = extract_email_body(msg)
                mail.store(mid, "+FLAGS", "\\Seen")

                combined_check = f"{subject} {plain[:600]}".lower()
                if any(sw in combined_check for sw in EMAIL_SERVICE_STOP_WORDS):
                    continue

                # Strip Fwd:/Re: prefix for cleaner display
                clean_subj = re.sub(r"^(?:(?:fwd?|re)\s*:\s*)+", "", subject, flags=re.IGNORECASE).strip() or "Промо от магазина"
                brand = (
                    find_matched_brand(clean_subj)
                    or find_matched_brand(sender)
                    or find_matched_brand(plain[:1500])
                    or extract_sender_store_name(sender)
                )
                promo_code = extract_promo_code(clean_subj, plain[:8000])
                discount_pct = extract_discount_pct(clean_subj, plain[:8000])
                fixed_disc, fixed_cur = extract_discount_fixed(clean_subj, plain[:8000])
                # Allow emails with a real promo code OR known-brand major sale announcements (>= 30% for core brands, >= 40% others)
                min_em_pct = 30 if (brand in SUPER_CORE_UA_BRANDS or brand in TIER1_RESALE_BRANDS) else 40
                if not promo_code and not (brand != "Магазин" and discount_pct and discount_pct >= min_em_pct):
                    continue
                valid_until = extract_promo_validity(clean_subj, plain[:8000])
                link = extract_email_store_link(raw_html)

                results.append({
                    "subject": clean_subj,
                    "sender": sender,
                    "brand": brand,
                    "promo_code": promo_code,
                    "discount_pct": discount_pct,
                    "fixed_disc": fixed_disc,
                    "fixed_cur": fixed_cur,
                    "valid_until": valid_until,
                    "link": link,
                })
            except Exception as e:
                logger.warning("⚠️ Ошибка разбора письма %s: %s", mid, e)
    finally:
        try:
            mail.logout()
        except Exception:
            pass
    return results


async def resolve_owner_user_id() -> int | None:
    if ADMIN_USER_ID:
        return ADMIN_USER_ID
    try:
        res = await db_exec(lambda: supabase.table("tracked_items").select("user_id").limit(1).execute())
        if res.data:
            return int(res.data[0]["user_id"])
    except Exception:
        pass
    return None


async def process_email_promos(target_user_id: int | None = None) -> int:
    global EMAIL_PROMO_SEQ
    if not EMAIL_USER or not EMAIL_PASS:
        return 0
    owner_id = target_user_id or await resolve_owner_user_id()
    if not owner_id:
        return 0

    emails = await asyncio.to_thread(fetch_unread_emails_sync)
    if not emails:
        return 0

    tracked_res = await db_exec(lambda: supabase.table("tracked_items").select("*").eq("user_id", owner_id).execute())
    tracked_items = tracked_res.data or []

    sent_count = 0
    for em in emails:
        EMAIL_PROMO_SEQ += 1
        key = str(EMAIL_PROMO_SEQ)
        if len(PENDING_EMAIL_PROMOS) > 200:
            oldest_key = next(iter(PENDING_EMAIL_PROMOS))
            PENDING_EMAIL_PROMOS.pop(oldest_key, None)
        PENDING_EMAIL_PROMOS[key] = em

        brand = em["brand"]
        promo_code = em["promo_code"]
        pct = em["discount_pct"]
        fixed = em["fixed_disc"]
        fixed_cur = em["fixed_cur"]

        disc_desc = ""
        if pct:
            disc_desc = f" (-{pct}%)"
        elif fixed and fixed_cur:
            sym = {"USD": "$", "GBP": "£", "EUR": "€"}.get(fixed_cur, "$")
            disc_desc = f" (-{sym}{fixed:.0f})"

        lines = [
            f"📩 <b>ПИСЬМО ОТ МАГАЗИНА | {esc(brand)}</b>",
            f"<b>{esc(em['subject'])}</b>",
        ]
        if promo_code:
            lines.append(f"\n🎟 <b>Промокод:</b> <code>{esc(promo_code)}</code>{disc_desc}")
        elif disc_desc:
            lines.append(f"\n🔥 <b>Скидка в письме:</b> <b>{disc_desc.strip(' ()')}</b>")
        if em.get("valid_until"):
            lines.append(f"⏳ <b>Действует:</b> <code>{esc(em['valid_until'])}</code>")

        # Show discounted prices for matching items in user's tracked list
        promo_obj = {"code": promo_code, "pct": pct, "fixed": fixed, "fixed_cur": fixed_cur} if (promo_code or pct or fixed) else None
        brand_low = brand.lower()
        matching_items = [
            it for it in tracked_items
            if (it.get("brand") or "").strip().lower() == brand_low
            or (find_matched_brand(it.get("url")) or "").strip().lower() == brand_low
        ]
        if matching_items and promo_obj and (pct or fixed):
            lines.append("\n<b>Твои товары из списка с этой скидкой:</b>")
            for it in matching_items[:8]:
                bp = it.get("last_price") or DEFAULT_PRICE_PLACEHOLDER
                dp_str = apply_promo_to_price(bp, promo_obj)
                title_esc = esc(it.get("title") or "Товар")
                url_esc = html.escape(it.get("url") or "")
                if dp_str:
                    lines.append(f"• <a href=\"{url_esc}\">{title_esc}</a>: <code>{esc(bp)}</code> ➡️ <b>{esc(dp_str)}</b>")

        # Auto-register official email promo so all future posts & tracker items apply it immediately
        if promo_code and brand != "Магазин":
            register_store_promo(
                brand,
                promo_code,
                pct=pct,
                fixed=fixed,
                fixed_cur=fixed_cur,
                source="почта",
            )

        # Immediately trigger a targeted fast rescan for priority brands when a promo/sale email hits inbox!
        if brand in SUPER_CORE_UA_BRANDS or brand in TIER1_RESALE_BRANDS:
            try:
                asyncio.create_task(_trigger_brand_flash_rescan(brand))
            except Exception:
                pass

        # Auto-publish email promo or major brand sale straight to the channel
        if CHANNEL_ID:
            header = (
                f"🎟 <b>ПРОМОКОД (ПОЧТА) | {brand_to_hashtag(brand)}</b>"
                if promo_code
                else f"🚨 <b>СТАРТ РАСПРОДАЖИ (ПОЧТА) | {brand_to_hashtag(brand)}</b>"
            )
            ch_lines = [
                header,
                f"<b>{esc(em['subject'])}</b>",
            ]
            if promo_code:
                ch_lines.append(f"\n🎟 <b>Промокод:</b> <code>{esc(promo_code)}</code>{disc_desc}")
            elif disc_desc:
                ch_lines.append(f"\n🔥 <b>Скидка в письме:</b> <b>{disc_desc.strip(' ()')}</b>")
            if em.get("valid_until"):
                ch_lines.append(f"⏳ <b>Действует:</b> <code>{esc(em['valid_until'])}</code>")
            ch_kb = (
                InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🛒 Открыть магазин", url=em["link"])]])
                if em.get("link")
                else None
            )
            try:
                await bot.send_message(
                    CHANNEL_ID,
                    "\n".join(ch_lines),
                    reply_markup=ch_kb,
                    disable_web_page_preview=True,
                    disable_notification=is_quiet_hours(),
                )
                sent_count += 1
            except Exception as e:
                logger.warning("⚠️ Не удалось опубликовать письмо-промо в канал: %s", e)

        # If user has matching items in their personal tracker, also notify in DM with discounted prices
        if matching_items and promo_obj and (pct or fixed):
            dm_kb = (
                InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🛒 Открыть магазин", url=em["link"])]])
                if em.get("link")
                else None
            )
            try:
                await bot.send_message(owner_id, "\n".join(lines), reply_markup=dm_kb, disable_web_page_preview=True)
            except Exception as e:
                logger.warning("⚠️ Не удалось отправить письмо-промо в ЛС: %s", e)

    return sent_count


@dp.callback_query(F.data.startswith("emapply_"))
async def cb_apply_email_promo(callback: types.CallbackQuery):
    key = callback.data.split("_", 1)[1]
    em = PENDING_EMAIL_PROMOS.get(key)
    if not em or not em.get("promo_code"):
        await callback.answer("⚠️ Промокод устарел.", show_alert=True)
        return
    brand = em["brand"]
    register_store_promo(
        brand,
        em["promo_code"],
        pct=em.get("discount_pct"),
        fixed=em.get("fixed_disc"),
        fixed_cur=em.get("fixed_cur"),
        source="почта",
    )
    await callback.answer(f"✅ Код {em['promo_code']} применён для {brand}!", show_alert=True)


@dp.callback_query(F.data.startswith("empub_"))
async def cb_publish_email_promo(callback: types.CallbackQuery):
    key = callback.data.split("_", 1)[1]
    em = PENDING_EMAIL_PROMOS.get(key)
    if not em:
        await callback.answer("⚠️ Данные письма устарели.", show_alert=True)
        return
    if not CHANNEL_ID:
        await callback.answer("⚠️ CHANNEL_ID не задан.", show_alert=True)
        return
    brand = em["brand"]
    lines = [
        f"<b>PROMO SIGNAL | {brand_to_hashtag(brand)}</b>",
        "",
        f"<b>{esc(em['subject'])}</b>",
    ]
    if em.get("promo_code"):
        disc = f" (-{em['discount_pct']}%)" if em.get("discount_pct") else ""
        lines.append(f"🎟 <b>Промокод:</b> <code>{esc(em['promo_code'])}</code>{disc}")
    elif em.get("discount_pct"):
        lines.append(f"🔥 <b>Скидка:</b> <b>-{em['discount_pct']}%</b>")
    if em.get("valid_until"):
        lines.append(f"⏳ <b>Действует:</b> <code>{esc(em['valid_until'])}</code>")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🛒 Перейти в магазин", url=em["link"])]]) if em.get("link") else None
    try:
        await bot.send_message(CHANNEL_ID, "\n".join(lines), reply_markup=kb, disable_web_page_preview=True)
        await callback.answer("📢 Опубликовано в канал!", show_alert=True)
    except Exception as e:
        logger.error("Publish email promo error: %s", e)
        await callback.answer("⚠️ Ошибка публикации.", show_alert=True)


@dp.message(Command("checkmail"))
async def cmd_checkmail(message: types.Message, state: FSMContext):
    await state.clear()
    if not EMAIL_USER or not EMAIL_PASS:
        await message.answer("⚠️ Почта не настроена (нет <code>EMAIL_USER</code> / <code>EMAIL_PASS</code> в <code>.env</code>).")
        return
    status = await message.answer("⏳ Проверяю непрочитанные письма на почте...")
    try:
        count = await process_email_promos(target_user_id=message.from_user.id)
    except Exception as e:
        logger.error("Manual checkmail error: %s", e)
        await status.edit_text(f"⚠️ Ошибка подключения к почте: <code>{esc(str(e))}</code>")
        return
    try:
        await status.delete()
    except Exception:
        pass
    if count == 0:
        await message.answer("📭 Новых непрочитанных писем от магазинов пока нет.", reply_markup=get_main_keyboard())
    else:
        await message.answer(f"✅ Обработано новых писем: <b>{count}</b>", reply_markup=get_main_keyboard())


async def run_email_watcher():
    while True:
        try:
            count = await process_email_promos()
            if count:
                logger.info("📩 Обработано %d писем с почты %s", count, EMAIL_USER)
        except Exception as e:
            logger.warning("⚠️ Ошибка проверки почты (%s): %s", IMAP_HOST, e)
        await asyncio.sleep(EMAIL_CHECK_INTERVAL)


def _source_name_from_deal_id(deal_id: str | None) -> str:
    if not deal_id:
        return "Другие"
    low = deal_id.lower()
    mapping = [
        ("direct:nike:", "Nike.com"),
        ("direct:puma:", "Puma.com US"),
        ("direct:gap:", "Gap.com US"),
        ("direct:gapfactory:", "GapFactory.com"),
        ("direct:oldnavy:", "OldNavy.com"),
        ("direct:saucony:", "Saucony.com US"),
        ("direct:footlocker:", "FootLocker.com"),
        ("direct:joesnb:", "Joe's NB Outlet"),
        ("direct:sierra:", "Sierra.com"),
        ("direct:steepandcheap:", "Steep & Cheap"),
        ("direct:nordstromrack:", "Nordstrom Rack"),
        ("direct:adidas:", "Adidas.com US"),
        ("direct:levis:", "Levi.com US"),
        ("direct:calvinklein:", "CalvinKlein.us"),
        ("direct:tommyhilfiger:", "TommyHilfiger.com"),
        ("direct:onrunning:", "On.com"),
        ("direct:backcountry:", "Backcountry.com"),
        ("direct:als:", "Als.com"),
        ("direct:shoecarnival:", "ShoeCarnival.com"),
        ("direct:crocs:", "Crocs.com"),
        ("direct:mizuno:", "MizunoUSA.com"),
        ("direct:hugoboss:", "HugoBoss.com"),
        ("direct:shopsimon:", "ShopSimon"),
        ("direct:relaygoods:", "RelayGoods"),
        ("direct:runningwarehouse:", "RunningWarehouse"),
        ("direct:fit2run:", "Fit2Run"),
        ("direct:pacers:", "PacersRunning"),
        ("direct:heartbreak:", "Heartbreak"),
        ("direct:shopwss:", "ShopWSS"),
        ("direct:bluefly:", "Bluefly"),
        ("direct:shoebacca:", "Shoebacca"),
        ("direct:dtlr:", "DTLR"),
        ("direct:sneakerpolitics:", "SneakerPolitics"),
        ("direct:bodega:", "Bodega"),
        ("direct:extrabutter:", "ExtraButter"),
        ("direct:packer:", "PackerShoes"),
        ("direct:shopnicekicks:", "ShopNiceKicks"),
        ("direct:shoepalace:", "ShoePalace"),
        ("direct:undefeated:", "Undefeated"),
        ("direct:corporate:", "Corporate"),
        ("direct:crsvr:", "CRSVR"),
        ("direct:6pm:", "6pm.com"),
        ("direct:zappos:", "Zappos.com"),
        ("ebay:", "eBay US Official"),
        ("rakuten:37731:", "Finish Line (Rakuten)"),
        ("rakuten:43953:", "JD Sports (Rakuten)"),
        ("rakuten:38507:", "Famous Footwear (Rakuten)"),
        ("rakuten:", "Rakuten US"),
        ("serper:", "Google Shopping US"),
        ("impact:", "Impact US"),
        ("slickdeals", "Slickdeals"),
        ("thread-", "Slickdeals"),
        ("dealnews", "DealNews"),
        ("sneakersteal", "SneakerSteal"),
        ("reddit", "Reddit US"),
    ]
    for token, label in mapping:
        if token in low:
            return label
    return urlparse(deal_id).netloc or "Другие"


@dp.message(Command("stats"))
async def cmd_stats(message: types.Message, state: FSMContext):
    await state.clear()
    now_utc = datetime.now(timezone.utc)
    since_24h = (now_utc - timedelta(hours=24)).isoformat()
    since_7d = (now_utc - timedelta(days=7)).isoformat()

    try:
        res_7d = await db_exec(
            lambda: supabase.table("posted_deals")
            .select("brand,deal_id,title,url,created_at")
            .gte("created_at", since_7d)
            .limit(1000)
            .execute()
        )
        res_tracked = await db_exec(
            lambda: supabase.table("tracked_items").select("id").eq("user_id", message.from_user.id).execute()
        )
    except Exception as e:
        logger.error("Stats DB error: %s", e)
        await message.answer("⚠️ Ошибка загрузки статистики.", reply_markup=get_main_keyboard())
        return

    rows_7d = [
        r for r in (res_7d.data or [])
        if not str(r.get("title") or "").startswith("[DEAD]")
        and not is_non_us_deal(r.get("title") or "", r.get("url") or "")
    ]
    rows_24h = [r for r in rows_7d if (r.get("created_at") or "") >= since_24h]
    brand_counts = Counter((r.get("brand") or "Другие") for r in rows_7d).most_common(6)
    all_source_counts = Counter(_source_name_from_deal_id(r.get("deal_id")) for r in rows_7d)
    source_counts = all_source_counts.most_common(6)

    monitored_sources = ("Slickdeals", "Nike.com", "Levi.com US", "ShopSimon", "6pm.com", "Zappos.com", "Shoebacca", "eBay US Official")
    silent_sources = [s for s in monitored_sources if all_source_counts.get(s, 0) == 0]

    uptime_sec = int(time.time() - BOT_START_TS)
    up_h, up_m = divmod(uptime_sec // 60, 60)
    now_ts = time.time()
    active_promos_cnt = sum(1 for p in ACTIVE_STORE_PROMOS.values() if (now_ts - p["ts"]) < PROMO_TTL_SECONDS)
    quiet_status = "🌙 Тихий режим (ночь)" if is_quiet_hours() else "🔔 Обычный режим"
    mail_status = f"✅ {EMAIL_USER}" if (EMAIL_USER and EMAIL_PASS) else "выкл"

    lines = [
        "📊 <b>Статистика USA Drop Radar (100% US)</b>\n",
        f"• US-дропов за 24 часа: <b>{len(rows_24h)}</b>",
        f"• US-дропов за 7 дней: <b>{len(rows_7d)}</b>",
        f"• Твоих товаров в трекере: <b>{len(res_tracked.data or [])}</b>",
        f"• Активных промокодов сегодня: <b>{active_promos_cnt}</b>",
        f"• US RSS-источников: <b>{len(STANDARD_RSS_SOURCES) + len(REDDIT_RSS_SOURCES)}</b>",
        f"• Почта: <code>{esc(mail_status)}</code>",
        f"• Канал сейчас: {quiet_status}",
        f"• Аптайм бота: <b>{up_h}ч {up_m}м</b>",
    ]
    if brand_counts:
        lines.append("\n🏷 <b>Топ брендов (7 дней):</b>")
        for b, c in brand_counts:
            lines.append(f"  • {esc(b)} — <b>{c}</b>")
    if source_counts:
        lines.append("\n🌐 <b>Топ US-площадок (7 дней):</b>")
        for s_name, c in source_counts:
            lines.append(f"  • {esc(s_name)} — <b>{c}</b>")
    if silent_sources:
        lines.append(f"\n⚠️ <b>0 дропов за 7д:</b> {esc(', '.join(silent_sources))}")

    await message.answer("\n".join(lines), reply_markup=get_main_keyboard())


async def build_daily_digest_text() -> str | None:
    since_24h = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    try:
        res = await db_exec(
            lambda: supabase.table("posted_deals")
            .select("*")
            .gte("created_at", since_24h)
            .order("created_at", desc=True)
            .limit(120)
            .execute()
        )
    except Exception as e:
        logger.warning("Digest DB error: %s", e)
        return None

    rows = [
        r for r in (res.data or [])
        if not str(r.get("title") or "").startswith("[DEAD]")
        and not is_non_us_deal(r.get("title") or "", r.get("url") or "")
    ]
    if not rows:
        return None

    def _score(row: dict) -> tuple[int, float]:
        pct = row.get("discount_pct")
        if not pct:
            pct = extract_discount_pct(row.get("title") or "", "") or 0
        usd = price_to_usd(format_db_price(row.get("price")))
        price_bonus = -(usd if usd is not None else 999.0)
        return (int(pct), price_bonus)

    ranked = sorted(rows, key=_score, reverse=True)
    picked = []
    seen_brands = Counter()
    for row in ranked:
        b = (row.get("brand") or "").lower()
        if seen_brands[b] >= 2:
            continue
        seen_brands[b] += 1
        picked.append(row)
        if len(picked) >= 5:
            break

    if not picked:
        return None

    today_str = datetime.now(KYIV_TZ).strftime("%d.%m.%Y")
    lines = [f"🔥 <b>ТОП-{len(picked)} US-ДРОПОВ ДНЯ ({today_str})</b>\n"]
    for idx, row in enumerate(picked, 1):
        brand = esc(row.get("brand") or "Drop")
        title = esc(row.get("title") or "Скидка")
        price_str = format_db_price(row.get("price")) or ""
        pct = row.get("discount_pct") or extract_discount_pct(row.get("title") or "", "")
        pct_tag = f" <b>(-{pct}%)</b>" if pct else ""
        price_tag = f" — <code>{esc(format_price_multi(price_str))}</code>" if price_str else ""
        url = row.get("url")
        if not url and str(row.get("deal_id") or "").startswith("http"):
            url = row["deal_id"]
        if url:
            lines.append(f"{idx}. <b>[{brand}]</b> <a href=\"{html.escape(url)}\">{title}</a>{pct_tag}{price_tag}")
        else:
            lines.append(f"{idx}. <b>[{brand}]</b> {title}{pct_tag}{price_tag}")

    lines.append("\n<i>Все актуальные US-скидки — выше в ленте ⬆️</i>")
    return "\n".join(lines)


@dp.message(Command("digest"))
async def cmd_digest(message: types.Message, state: FSMContext):
    await state.clear()
    text = await build_daily_digest_text()
    if not text:
        await message.answer("📭 За последние 24 часа пока нет дропов для дайджеста.", reply_markup=get_main_keyboard())
        return
    parts = (message.text or "").split()
    if len(parts) >= 2 and parts[1].lower() == "post" and CHANNEL_ID:
        await bot.send_message(CHANNEL_ID, text, disable_web_page_preview=True, disable_notification=is_quiet_hours())
        await message.answer("📢 Дайджест опубликован в канал!", reply_markup=get_main_keyboard())
    else:
        await message.answer(text + "\n\n<i>Чтобы отправить этот дайджест в канал сейчас, напиши:</i> <code>/digest post</code>", disable_web_page_preview=True, reply_markup=get_main_keyboard())


async def run_daily_digest_loop():
    global LAST_DIGEST_DATE
    while True:
        try:
            now_kyiv = datetime.now(KYIV_TZ)
            today_key = now_kyiv.strftime("%Y-%m-%d")
            if now_kyiv.hour == DIGEST_HOUR and now_kyiv.minute < 15 and LAST_DIGEST_DATE != today_key:
                text = await build_daily_digest_text()
                if text and CHANNEL_ID:
                    await bot.send_message(CHANNEL_ID, text, disable_web_page_preview=True, disable_notification=is_quiet_hours())
                    LAST_DIGEST_DATE = today_key
                    logger.info("📰 Вечерний дайджест дня опубликован в канал!")
        except Exception as e:
            logger.warning("⚠️ Ошибка вечернего дайджеста: %s", e)
        await asyncio.sleep(300)


async def update_rates_loop():
    while True:
        await asyncio.sleep(14400)
        await load_exchange_rates()
        await fetch_nike_active_promo()


async def handle_ping(request: web.Request) -> web.Response:
    return web.Response(text="Live!")


async def start_web_server() -> web.AppRunner:
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logger.info("🌐 Healthcheck-сервер запущен на порту %d", port)
    return runner


async def main():
    global http_session, BOT_USERNAME
    http_session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))
    try:
        me = await bot.get_me()
        BOT_USERNAME = me.username
        logger.info("🤖 Бот авторизован: @%s", BOT_USERNAME)
    except Exception as e:
        logger.warning("⚠️ Не удалось получить username бота: %s", e)

    await load_exchange_rates()
    await load_active_promos_from_db()
    await load_notified_tracked_alts_from_db()
    await fetch_nike_active_promo()
    web_runner = await start_web_server()

    tasks = [
        asyncio.create_task(check_personal_tracker()),
        asyncio.create_task(run_tracked_cross_store_hunt()),
        asyncio.create_task(update_rates_loop()),
    ]
    if CHANNEL_ID:
        tasks.append(asyncio.create_task(run_fast_flash_radar()))
        tasks.append(asyncio.create_task(run_fast_rss_radar()))
        tasks.append(asyncio.create_task(run_radar_standard()))
        tasks.append(asyncio.create_task(run_radar_reddit()))
        tasks.append(asyncio.create_task(run_direct_store_radar()))
        if SERPER_API_KEY:
            tasks.append(asyncio.create_task(run_serper_shopping_radar()))
        tasks.append(asyncio.create_task(run_daily_digest_loop()))
        logger.info("⚡ Fast-Lane флеш-радар запущен (интервал %d сек) | Fast RSS: %d сек", FAST_FLASH_INTERVAL, FAST_RSS_INTERVAL)
    else:
        logger.warning("⚠️ CHANNEL_ID не задан — публикация RSS-дропов в канал отключена.")

    if EMAIL_USER and EMAIL_PASS:
        tasks.append(asyncio.create_task(run_email_watcher()))
        logger.info("📩 Мониторинг почты включён (%s @ %s)", EMAIL_USER, IMAP_HOST)

    if TALL_RADAR_ENABLED and ADMIN_USER_ID:
        tasks.append(asyncio.create_task(run_personal_tall_radar()))
        logger.info("📏 Личный Tall-радар (M Tall / L Tall, <= $%.0f) включён для user_id=%d", TALL_MAX_PRICE_USD, ADMIN_USER_ID)

    logger.info("🚀 Бот запущен!")
    try:
        await dp.start_polling(bot)
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await web_runner.cleanup()
        await bot.session.close()
        if http_session:
            await http_session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Бот остановлен.")
