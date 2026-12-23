"""Download one free-licence photo per department from Wikimedia Commons (needs internet).

    python3 scripts/fetch_department_photos.py

Writes app/static/img/departments/*.jpg, credits.html (author, licence, source) and
app/static/department-photos.js. Product cards keep line icons, since the data has no
product images. A file name in PICKS replaces a photo. The app works without photos."""
from __future__ import annotations

import html
import json
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "app" / "static"
OUT = STATIC / "img" / "departments"
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "ForagerFYPDemo/1.0 (university final-year project; python urllib)"}
WIDTH = 640

# Search words per department, best first. The first landscape photo with a usable licence wins.
QUERIES = {
    "produce": ["vegetables market stall", "fresh vegetables", "fruit and vegetables"],
    "dairy eggs": ["milk cheese eggs", "dairy products", "eggs in carton"],
    "bakery": ["bread loaves bakery", "assorted bread", "bakery bread"],
    "meat seafood": ["fish market seafood", "butcher meat counter", "raw salmon fillet"],
    "beverages": ["fruit juice bottles", "soft drink bottles", "beverages bottles"],
    "snacks": ["potato chips bowl", "snack food", "crisps"],
    "frozen": ["frozen vegetables", "supermarket freezer", "frozen food"],
    "pantry": ["spices in jars", "pantry jars", "cooking oil bottles"],
    "canned goods": ["canned food tins", "tin cans food", "canned tomatoes"],
    "dry goods pasta": ["dry pasta variety", "dried pasta", "rice and pasta"],
    "breakfast": ["breakfast cereal bowl", "muesli bowl", "granola"],
    "deli": ["delicatessen counter", "sliced ham salami", "deli meats"],
    "alcohol": ["wine bottles shelf", "beer bottles", "wine bottles"],
    "household": ["cleaning products", "cleaning supplies", "laundry detergent"],
    "personal care": ["soap toiletries", "toiletries", "bar soap"],
    "babies": ["baby bottle", "baby food jar", "baby bottles"],
    "pets": ["dog food bowl", "pet food", "cat food bowl"],
    "international": ["asian noodles", "spice market", "international food"],
    "bulk": ["bulk food bins", "bulk bins grocery", "dried beans sacks"],
}
# Department -> exact Commons file name, to override the search (e.g. "File:Bread_assortment.jpg").
PICKS: dict[str, str] = {}

OK_LICENCE = re.compile(r"^(cc0|public domain|pd\b|cc by(-sa)? \d)", re.I)


def ssl_context():
    try:
        import certifi  # present in most venvs; python.org builds on macOS may lack system certs
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


CTX = ssl_context()


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
        return r.read()


def query(params: dict) -> list[dict]:
    params = {"action": "query", "format": "json", "prop": "imageinfo",
              "iiprop": "url|size|extmetadata", "iiurlwidth": WIDTH, **params}
    data = json.loads(get(API + "?" + urllib.parse.urlencode(params)))
    pages = (data.get("query") or {}).get("pages") or {}
    return sorted(pages.values(), key=lambda p: p.get("index", 0))


def plain(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()


def usable(page: dict, strict: bool = True) -> dict | None:
    info = (page.get("imageinfo") or [{}])[0]
    meta = info.get("extmetadata") or {}
    licence = plain((meta.get("LicenseShortName") or {}).get("value", ""))
    w, h = info.get("width", 0), info.get("height", 0)
    if not info.get("thumburl") or not OK_LICENCE.match(licence):
        return None
    if strict and not (w >= 1000 and 1.2 <= w / max(h, 1) <= 1.9):   # landscape, not tiny
        return None
    return {
        "title": page["title"],
        "thumb": info["thumburl"],
        "page": info.get("descriptionurl", ""),
        "author": plain((meta.get("Artist") or {}).get("value", "")) or "Unknown author",
        "licence": licence,
        "licence_url": plain((meta.get("LicenseUrl") or {}).get("value", "")),
    }


def find(dept: str) -> dict | None:
    if dept in PICKS:
        pages = query({"titles": PICKS[dept]})
        return usable(pages[0], strict=False) if pages else None
    for scope in ('incategory:"Quality images" ', ""):        # prefer Commons "Quality images"
        for words in QUERIES[dept]:
            pages = query({"generator": "search", "gsrnamespace": 6, "gsrlimit": 20,
                           "gsrsearch": f"{scope}{words} filetype:bitmap"})
            for page in pages:
                hit = usable(page)
                if hit:
                    return hit
            time.sleep(0.3)
    return None


def slug(dept: str) -> str:
    return dept.replace(" ", "-")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    photos, missing = {}, []
    for dept in QUERIES:
        try:
            hit = find(dept)
        except Exception as e:  # network or API error: skip this one, the icon stays
            print(f"  {dept:16} error: {e}")
            hit = None
        if not hit:
            missing.append(dept)
            continue
        file = OUT / f"{slug(dept)}.jpg"
        file.write_bytes(get(hit["thumb"]))
        hit["src"] = f"/static/img/departments/{file.name}"
        photos[dept] = hit
        print(f"  {dept:16} {hit['title']}  ({hit['licence']}, {file.stat().st_size // 1024} KB)")
        time.sleep(0.3)

    credit = lambda p: f'"{p["title"].removeprefix("File:")}" by {p["author"]}, {p["licence"]}, via Wikimedia Commons'
    js = {d: {"src": p["src"], "credit": credit(p)} for d, p in photos.items()}
    (STATIC / "department-photos.js").write_text(
        "'use strict';\n// Written by scripts/fetch_department_photos.py. Department photos from Wikimedia Commons;\n"
        "// authors and licences are listed in /static/img/departments/credits.html.\n"
        f"const DEPARTMENT_PHOTOS = {json.dumps(js, indent=2, ensure_ascii=False)};\n", encoding="utf-8")

    rows = "\n".join(
        f'<tr><td>{html.escape(d.title())}</td><td><img src="{html.escape(p["src"])}" alt="" width="120"></td>'
        f'<td><a href="{html.escape(p["page"])}">{html.escape(p["title"].removeprefix("File:"))}</a></td>'
        f'<td>{html.escape(p["author"])}</td>'
        f'<td><a href="{html.escape(p["licence_url"])}">{html.escape(p["licence"])}</a></td></tr>'
        for d, p in photos.items())
    (OUT / "credits.html").write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8">
<title>Forager photo credits</title>
<style>body{{font:15px/1.5 system-ui,sans-serif;max-width:960px;margin:40px auto;padding:0 16px;color:#1d2b24}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ddd;padding:8px;text-align:left;vertical-align:middle}}
img{{border-radius:6px}}</style>
<h1>Photo credits</h1>
<p>The department photos in this demo come from Wikimedia Commons and are used under the licences below.
Photos were resized to {WIDTH} px wide; no other changes were made. They illustrate a department only;
product cards use icons drawn for this project. <a href="/">Back to the shop</a></p>
<table><tr><th>Department</th><th>Photo</th><th>Source</th><th>Author</th><th>Licence</th></tr>
{rows}
</table></html>
""", encoding="utf-8")
    print(f"\n{len(photos)} photos saved, {len(missing)} missing{': ' + ', '.join(missing) if missing else ''}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
