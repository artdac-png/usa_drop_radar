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
rows = (
    sb.table("posted_deals")
    .select("id,title,brand,url,discount_pct,created_at")
    .not_.is_("url", "null")
    .order("id", desc=True)
    .limit(120)
    .execute()
    .data
    or []
)

clean = []
seen = set()
for r in rows:
    title = (r.get("title") or "").strip()
    url = (r.get("url") or "").strip()
    brand = (r.get("brand") or "").strip()
    if not title or not url or not url.startswith("http"):
        continue
    key = (brand.lower(), title.lower()[:60])
    if key in seen:
        continue
    seen.add(key)
    clean.append({
        "id": r.get("id"),
        "title": title,
        "brand": brand or "Fashion",
        "url": url,
        "discount_pct": r.get("discount_pct"),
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
