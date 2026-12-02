"""
Export latest posted_deals from Supabase to docs/deals.json for the public GitHub Pages storefront.
Never writes any secrets or private user data — only public deal title, brand, discount, url, and timestamp.
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from supabase import create_client

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "").strip()

if not SUPABASE_URL or not SUPABASE_KEY:
    print("SUPABASE_URL / SUPABASE_KEY not set, skipping docs/deals.json export.")
    sys.exit(0)

sb = create_client(SUPABASE_URL, SUPABASE_KEY)
try:
    rows = (
        sb.table("posted_deals")
        .select("id,title,brand,url,discount_pct,image_url,price,orig_price,created_at")
        .not_.is_("url", "null")
        .order("id", desc=True)
        .limit(500)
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
        .limit(500)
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
    clean.append({
        "id": r.get("id"),
        "title": title,
        "brand": brand,
        "url": url,
        "discount_pct": r.get("discount_pct"),
        "image_url": img or None,
        "price": (r.get("price") or "").strip() or None,
        "orig_price": (r.get("orig_price") or "").strip() or None,
        "created_at": r.get("created_at"),
    })
    if len(clean) >= 90:
        break

out_path = Path(__file__).resolve().parent.parent / "docs" / "deals.json"
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(
    json.dumps(
        {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "count": len(clean),
            "deals": clean,
        },
        ensure_ascii=False,
        indent=2,
    ),
    encoding="utf-8",
)
print(f"Exported {len(clean)} deals to {out_path}")
