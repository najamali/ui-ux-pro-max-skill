"""Download candidate product photos of stainless steel impression trays.

Runs on a GitHub Actions runner (full internet). Saves up to N candidates
per tray category plus a sources.json with image/page URLs for rights
clearance. Reviewed and pruned manually afterwards.
"""
import io
import json
import os
import time

import requests
from PIL import Image
from ddgs import DDGS

OUT = "tmp-tray-images"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36")
PER_CAT = 8

QUERIES = {
    "smooth_upper": [
        "moldeira lisa superior inox adulto bio-art",
        "stainless steel impression tray upper solid smooth dental",
    ],
    "smooth_lower": [
        "moldeira lisa inferior inox adulto bio-art",
        "stainless steel impression tray lower solid smooth dental",
    ],
    "perf_upper": [
        "moldeira perfurada superior inox adulto",
        "perforated stainless steel impression tray upper dental",
    ],
    "perf_lower": [
        "moldeira perfurada inferior inox adulto",
        "perforated stainless steel impression tray lower dental",
    ],
    "perf_edent_upper": [
        "moldeira perfurada desdentado superior inox",
        "edentulous perforated impression tray upper stainless steel",
    ],
    "perf_edent_lower": [
        "moldeira perfurada desdentado inferior inox",
        "edentulous perforated impression tray lower stainless steel",
    ],
}

sources = {}

def try_download(url):
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=15)
        r.raise_for_status()
        if not r.headers.get("content-type", "").startswith("image"):
            return None
        img = Image.open(io.BytesIO(r.content))
        img.load()
        if img.width < 250 or img.height < 200:
            return None
        return img
    except Exception:
        return None

with DDGS() as ddgs:
    for cat, queries in QUERIES.items():
        cat_dir = os.path.join(OUT, cat)
        os.makedirs(cat_dir, exist_ok=True)
        saved = 0
        seen = set()
        for q in queries:
            if saved >= PER_CAT:
                break
            try:
                results = list(ddgs.images(q, max_results=20))
            except Exception as e:
                print(f"search failed for {q!r}: {e}")
                continue
            for res in results:
                if saved >= PER_CAT:
                    break
                url = res.get("image")
                if not url or url in seen:
                    continue
                seen.add(url)
                img = try_download(url)
                if img is None:
                    continue
                img = img.convert("RGB")
                if img.width > 1000:
                    img.thumbnail((1000, 1000))
                name = f"{cat}_{saved:02d}.jpg"
                img.save(os.path.join(cat_dir, name), quality=88)
                sources[f"{cat}/{name}"] = {
                    "image_url": url,
                    "page_url": res.get("url", ""),
                    "title": res.get("title", ""),
                    "query": q,
                }
                saved += 1
                print(f"saved {cat}/{name} from {url[:90]}")
            time.sleep(2)
        print(f"{cat}: {saved} images")

os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "sources.json"), "w") as f:
    json.dump(sources, f, indent=2)
print("total:", len(sources))
